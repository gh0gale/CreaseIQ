-- Derived analytical observations (M2, I1/I2). Built offline from the normalised facts; read-only at runtime.
-- Conventions: docs/metric_catalogue.md. The same definitions are implemented for replay in engine/conventions.py,
-- and engine/consistency.py checks that both agree. Super-over innings are excluded from every derived table.
-- Analytical phases (not fielding restrictions): T20 overs 1-6/7-15/16-20, ODI 1-10/11-40/41-50.

CREATE TABLE delivery_context AS
WITH base AS (
    SELECT d.*, m.format, m.balls_per_over AS bpo,
           i.target_runs,
           coalesce(i.penalty_runs_pre, 0) AS penalty_pre,
           CASE WHEN i.target_overs IS NOT NULL
                THEN CAST(floor(i.target_overs) AS INTEGER) * m.balls_per_over
                     + CAST(round((i.target_overs - floor(i.target_overs)) * 10) AS INTEGER)
                ELSE coalesce(m.scheduled_overs, CASE m.format WHEN 'odi' THEN 50 ELSE 20 END) * m.balls_per_over
           END AS max_legal_balls,
           CASE WHEN m.format = 'odi' THEN
                CASE WHEN d.over_index < 10 THEN 'early' WHEN d.over_index < 40 THEN 'middle'
                     WHEN d.over_index < 50 THEN 'death' END
           ELSE CASE WHEN d.over_index < 6 THEN 'early' WHEN d.over_index < 15 THEN 'middle'
                     WHEN d.over_index < 20 THEN 'death' END
           END AS phase,
           d.wides = 0 AS is_ball_faced,
           d.runs_batter + d.wides + d.noballs AS bowler_runs,
           CASE WHEN d.runs_batter IN (4, 6) AND NOT d.non_boundary THEN d.runs_batter END AS boundary,
           coalesce(w.falls, 0) AS falls,
           coalesce(w.credited, 0) AS credited_wickets
    FROM deliveries d
    JOIN innings i USING (match_id, innings_number)
    JOIN matches m USING (match_id)
    LEFT JOIN (SELECT match_id, innings_number, delivery_seq,
                      count(*) FILTER (WHERE is_batter_dismissal) AS falls,
                      count(*) FILTER (WHERE bowler_credited) AS credited
               FROM dismissals GROUP BY ALL) w USING (match_id, innings_number, delivery_seq)
    WHERE NOT i.is_super_over
), cum AS (
    SELECT *,
        penalty_pre + sum(runs_total) OVER inn - runs_total AS team_runs_before,
        sum(falls) OVER inn - falls AS team_wickets_before,
        legal_ball_in_innings - is_legal::INTEGER AS legal_balls_before,
        sum(runs_batter) OVER bat - runs_batter AS batter_runs_before,
        sum(is_ball_faced::INTEGER) OVER bat - is_ball_faced::INTEGER AS batter_balls_before,
        sum(is_legal::INTEGER) OVER bowl - is_legal::INTEGER AS bowler_legal_balls_before,
        sum(bowler_runs) OVER bowl - bowler_runs AS bowler_runs_before,
        sum(credited_wickets) OVER bowl - credited_wickets AS bowler_wickets_before
    FROM base
    WINDOW inn AS (PARTITION BY match_id, innings_number ORDER BY delivery_seq),
           bat AS (PARTITION BY match_id, innings_number, batter_id ORDER BY delivery_seq),
           bowl AS (PARTITION BY match_id, innings_number, bowler_id ORDER BY delivery_seq)
)
SELECT match_id, innings_number, delivery_seq, over_index, phase,
       batter_id, non_striker_id, bowler_id,
       is_legal, is_ball_faced, runs_batter, runs_total, bowler_runs, boundary,
       is_ball_faced AND runs_batter = 0 AS batter_dot,
       is_legal AND bowler_runs = 0 AS bowler_dot,
       is_legal AND runs_total = 0 AS team_dot,
       falls, credited_wickets,
       -- before-delivery context (only facts revealed before this delivery)
       team_runs_before, team_wickets_before, legal_balls_before,
       target_runs, max_legal_balls,
       CASE WHEN target_runs IS NOT NULL THEN target_runs - team_runs_before END AS runs_required_before,
       max_legal_balls - legal_balls_before AS balls_remaining_before,
       batter_runs_before, batter_balls_before,
       bowler_legal_balls_before, bowler_runs_before, bowler_wickets_before
FROM cum
ORDER BY match_id, innings_number, delivery_seq;

-- One row per recorded over: over-level observations and end-of-over checkpoints.
CREATE TABLE over_summaries AS
SELECT match_id, innings_number, over_index, any_value(phase) AS phase,
       arg_min(bowler_id, delivery_seq) AS bowler_id,
       count(DISTINCT bowler_id) AS bowlers,
       count(*) AS deliveries,
       sum(is_legal::INTEGER) AS legal_balls,
       sum(runs_total) AS runs,
       sum(bowler_runs) AS bowler_runs,
       sum(falls) AS wickets,
       sum(credited_wickets) AS credited_wickets,
       sum(bowler_dot::INTEGER) AS bowler_dots,
       count(boundary) AS boundaries,
       arg_max(team_runs_before + runs_total, delivery_seq) AS team_runs_end,
       arg_max(team_wickets_before + falls, delivery_seq) AS team_wickets_end,
       max(legal_balls_before + is_legal::INTEGER) AS legal_balls_end
FROM delivery_context
GROUP BY match_id, innings_number, over_index
ORDER BY match_id, innings_number, over_index;

-- One row per batter per innings, with batting-entry context.
CREATE TABLE batting_innings AS
WITH appear AS (
    SELECT match_id, innings_number, delivery_seq, 0 AS slot, batter_id AS player_id FROM delivery_context
    UNION ALL SELECT match_id, innings_number, delivery_seq, 1, non_striker_id FROM delivery_context
    UNION ALL SELECT x.match_id, x.innings_number, x.delivery_seq, 2, x.player_out_id
              FROM dismissals x JOIN delivery_context c USING (match_id, innings_number, delivery_seq)
), entry AS (
    SELECT match_id, innings_number, player_id, min(delivery_seq * 10 + slot) AS entry_key
    FROM appear GROUP BY ALL
), ordered AS (
    SELECT *, entry_key // 10 AS entry_seq,
           row_number() OVER (PARTITION BY match_id, innings_number ORDER BY entry_key) AS batting_position
    FROM entry
), figures AS (
    SELECT match_id, innings_number, batter_id AS player_id,
           sum(runs_batter) AS runs, sum(is_ball_faced::INTEGER) AS balls_faced,
           count(*) FILTER (WHERE boundary = 4) AS fours, count(*) FILTER (WHERE boundary = 6) AS sixes,
           sum(batter_dot::INTEGER) AS dots
    FROM delivery_context GROUP BY ALL
), outs AS (
    SELECT match_id, innings_number, player_out_id AS player_id,
           arg_max(kind, (delivery_seq, wicket_index)) AS last_kind,
           bool_or(is_batter_dismissal) AS is_out
    FROM dismissals x SEMI JOIN delivery_context c USING (match_id, innings_number, delivery_seq)
    GROUP BY ALL
)
SELECT o.match_id, o.innings_number, o.player_id, o.batting_position,
       c.team_runs_before AS entry_team_runs, c.team_wickets_before AS entry_team_wickets,
       c.legal_balls_before AS entry_legal_balls, c.over_index AS entry_over_index, c.phase AS entry_phase,
       coalesce(f.runs, 0) AS runs, coalesce(f.balls_faced, 0) AS balls_faced,
       coalesce(f.fours, 0) AS fours, coalesce(f.sixes, 0) AS sixes, coalesce(f.dots, 0) AS dots,
       coalesce(x.is_out, false) AS is_out, x.last_kind AS dismissal_kind
FROM ordered o
JOIN delivery_context c ON c.match_id = o.match_id AND c.innings_number = o.innings_number AND c.delivery_seq = o.entry_seq
LEFT JOIN figures f ON f.match_id = o.match_id AND f.innings_number = o.innings_number AND f.player_id = o.player_id
LEFT JOIN outs x ON x.match_id = o.match_id AND x.innings_number = o.innings_number AND x.player_id = o.player_id
ORDER BY o.match_id, o.innings_number, o.batting_position;

-- One row per bowler per innings.
CREATE TABLE bowling_innings AS
SELECT match_id, innings_number, bowler_id AS player_id,
       min(over_index) AS first_over_index, count(DISTINCT over_index) AS overs_involved,
       sum(is_legal::INTEGER) AS legal_balls, sum(bowler_runs) AS runs_conceded,
       sum(credited_wickets) AS wickets, sum(bowler_dot::INTEGER) AS dots,
       count(*) FILTER (WHERE boundary = 4) AS fours_conceded, count(*) FILTER (WHERE boundary = 6) AS sixes_conceded
FROM delivery_context
GROUP BY ALL
ORDER BY match_id, innings_number, first_over_index, player_id;

-- Phase-level team aggregates per innings (deliveries beyond the configured overs have no phase and are excluded).
CREATE TABLE phase_aggregates AS
SELECT match_id, innings_number, phase,
       sum(runs_total) AS runs, sum(is_legal::INTEGER) AS legal_balls, sum(falls) AS wickets,
       count(boundary) AS boundaries, sum(bowler_dot::INTEGER) AS bowler_dots
FROM delivery_context WHERE phase IS NOT NULL
GROUP BY ALL
ORDER BY match_id, innings_number, phase;

-- Player appearances. Inferred starters = listed participants minus incoming match replacements (KI-013/KI-018).
-- This is an inference from the source participant list, not an official playing-XI announcement.
CREATE TABLE player_appearances AS
SELECT mp.match_id, mp.team_id, mp.player_id,
       r_in.player_id IS NULL AS inferred_starter,
       r_in.reason AS substitute_reason, r_in.innings_number AS substitute_innings, r_in.delivery_seq AS substitute_seq,
       r_out.player_id IS NOT NULL AS replaced_out
FROM match_players mp
LEFT JOIN (SELECT match_id, player_in_id AS player_id, arg_min(reason, (innings_number, delivery_seq)) AS reason,
                  min(innings_number) AS innings_number, arg_min(delivery_seq, (innings_number, delivery_seq)) AS delivery_seq
           FROM replacements WHERE replacement_type = 'match' AND player_in_id IS NOT NULL GROUP BY ALL) r_in
       USING (match_id, player_id)
LEFT JOIN (SELECT DISTINCT match_id, player_out_id AS player_id FROM replacements
           WHERE replacement_type = 'match' AND player_out_id IS NOT NULL) r_out USING (match_id, player_id)
ORDER BY mp.match_id, mp.team_id, mp.list_position;
