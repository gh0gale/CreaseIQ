-- Canonical normalised schema (SCHEMA_VERSION in pipeline/build.py). Source: Cricsheet JSON v1.3.0 + Register.
-- Normalised source facts only; derived analytical observations are added in later milestones as separate tables.
-- Identifiers: player_id / venue_id = Cricsheet registry identifiers; match_id = Cricsheet file id.

CREATE TABLE dataset_info (
    key VARCHAR PRIMARY KEY,
    value VARCHAR NOT NULL            -- JSON-encoded
);

CREATE TABLE competitions (
    competition_id VARCHAR PRIMARY KEY,   -- ipl | t20i | odi
    name VARCHAR NOT NULL,
    format VARCHAR NOT NULL,              -- t20 | odi (statistics never mixed across formats)
    team_type VARCHAR NOT NULL,           -- club | international
    scheduled_overs INTEGER NOT NULL,
    source_archive VARCHAR NOT NULL
);

CREATE TABLE teams (
    team_id VARCHAR PRIMARY KEY,          -- slug of canonical name (Cricsheet has no team identifiers)
    name VARCHAR NOT NULL,
    team_type VARCHAR NOT NULL
);

CREATE TABLE team_aliases (                -- every source name string -> canonical team; renames only, never merges
    source_name VARCHAR PRIMARY KEY,
    team_id VARCHAR NOT NULL,
    is_rename BOOLEAN NOT NULL
);

CREATE TABLE players (
    player_id VARCHAR PRIMARY KEY,        -- Cricsheet registry identifier
    name VARCHAR NOT NULL,                -- Register name
    unique_name VARCHAR,
    key_cricinfo VARCHAR
);

CREATE TABLE player_names (                -- names as they appear in match files
    player_id VARCHAR NOT NULL,
    source_name VARCHAR NOT NULL,
    PRIMARY KEY (player_id, source_name)
);

CREATE TABLE venues (
    venue_id VARCHAR PRIMARY KEY,         -- Cricsheet registry venue identifier
    name VARCHAR NOT NULL,                -- Register canonical name (falls back to the match-file name)
    city VARCHAR
);

CREATE TABLE venue_names (
    venue_id VARCHAR NOT NULL,
    source_name VARCHAR NOT NULL,
    PRIMARY KEY (venue_id, source_name)
);

-- Pre-match metadata and quality flags. Outcome data lives in match_outcomes (restricted).
CREATE TABLE matches (
    match_id VARCHAR PRIMARY KEY,
    competition_id VARCHAR NOT NULL,
    format VARCHAR NOT NULL,
    match_type VARCHAR NOT NULL,
    match_type_number INTEGER,
    gender VARCHAR NOT NULL,
    team_type VARCHAR NOT NULL,
    season VARCHAR NOT NULL,
    event_name VARCHAR,
    event_match_number INTEGER,
    event_group VARCHAR,
    event_stage VARCHAR,
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    n_dates INTEGER NOT NULL,
    venue_id VARCHAR,
    venue_source_name VARCHAR,
    city VARCHAR,
    team1_id VARCHAR NOT NULL,
    team2_id VARCHAR NOT NULL,
    team1_source_name VARCHAR NOT NULL,
    team2_source_name VARCHAR NOT NULL,
    scheduled_overs INTEGER,
    balls_per_over INTEGER NOT NULL,
    toss_winner_team_id VARCHAR,
    toss_decision VARCHAR,
    -- quality / exceptional-match indicators (not for the public catalogue: some imply the outcome)
    missing_fields VARCHAR[] NOT NULL,
    has_super_over BOOLEAN NOT NULL,
    has_miscounted_overs BOOLEAN NOT NULL,
    has_absent_hurt BOOLEAN NOT NULL,
    has_penalty_runs BOOLEAN NOT NULL,
    has_supersubs BOOLEAN NOT NULL,
    unresolved_people INTEGER NOT NULL,
    replay_eligible BOOLEAN NOT NULL,
    replay_ineligibility_reasons VARCHAR[] NOT NULL,
    -- provenance
    source_archive VARCHAR NOT NULL,
    source_file VARCHAR NOT NULL,
    data_version VARCHAR NOT NULL,
    source_created DATE,
    source_revision INTEGER
);

CREATE TABLE match_outcomes (              -- RESTRICTED: never served before the replay cursor reaches the end
    match_id VARCHAR PRIMARY KEY,
    winner_team_id VARCHAR,
    result VARCHAR,                       -- tie | no result | draw | NULL (decided)
    method VARCHAR,                       -- e.g. D/L, VJD
    by_runs INTEGER,
    by_wickets INTEGER,
    by_innings INTEGER,
    eliminator_team_id VARCHAR,           -- super-over / bowl-out winner
    bowl_out_json VARCHAR,
    player_of_match_ids VARCHAR[]
);

CREATE TABLE match_players (               -- listed participants per team, source order (includes recorded substitutes)
    match_id VARCHAR NOT NULL,
    team_id VARCHAR NOT NULL,
    player_id VARCHAR NOT NULL,
    list_position INTEGER NOT NULL,
    source_name VARCHAR NOT NULL,
    PRIMARY KEY (match_id, team_id, player_id)
);

CREATE TABLE innings (
    match_id VARCHAR NOT NULL,
    innings_number INTEGER NOT NULL,      -- 1-based recorded order, super overs included
    batting_team_id VARCHAR NOT NULL,
    bowling_team_id VARCHAR NOT NULL,
    is_super_over BOOLEAN NOT NULL,
    declared BOOLEAN NOT NULL,
    forfeited BOOLEAN NOT NULL,
    target_runs INTEGER,
    target_overs DOUBLE,
    penalty_runs_pre INTEGER,
    penalty_runs_post INTEGER,
    miscounted_overs_json VARCHAR,
    absent_hurt_ids VARCHAR[] NOT NULL,
    PRIMARY KEY (match_id, innings_number)
);

CREATE TABLE powerplays (                  -- recorded fielding restrictions (distinct from analytical phases)
    match_id VARCHAR NOT NULL,
    innings_number INTEGER NOT NULL,
    seq INTEGER NOT NULL,
    from_over DOUBLE NOT NULL,
    to_over DOUBLE NOT NULL,
    type VARCHAR NOT NULL,
    PRIMARY KEY (match_id, innings_number, seq)
);

CREATE TABLE deliveries (
    match_id VARCHAR NOT NULL,
    innings_number INTEGER NOT NULL,
    delivery_seq INTEGER NOT NULL,        -- 1-based recorded order within the innings
    over_index INTEGER NOT NULL,          -- recorded over (0-based, as Cricsheet)
    ball_in_over INTEGER NOT NULL,        -- 1-based recorded position within the over (includes extras)
    legal_ball_in_innings INTEGER NOT NULL, -- cumulative legal deliveries including this one
    is_legal BOOLEAN NOT NULL,
    batter_id VARCHAR NOT NULL,
    non_striker_id VARCHAR NOT NULL,
    bowler_id VARCHAR NOT NULL,
    runs_batter INTEGER NOT NULL,
    runs_extras INTEGER NOT NULL,
    runs_total INTEGER NOT NULL,
    non_boundary BOOLEAN NOT NULL,
    wides INTEGER NOT NULL,
    noballs INTEGER NOT NULL,
    byes INTEGER NOT NULL,
    legbyes INTEGER NOT NULL,
    penalty INTEGER NOT NULL,
    wicket_count INTEGER NOT NULL,
    has_review BOOLEAN NOT NULL,
    has_replacement BOOLEAN NOT NULL,
    PRIMARY KEY (match_id, innings_number, delivery_seq)
);

CREATE TABLE dismissals (
    match_id VARCHAR NOT NULL,
    innings_number INTEGER NOT NULL,
    delivery_seq INTEGER NOT NULL,
    wicket_index INTEGER NOT NULL,
    player_out_id VARCHAR NOT NULL,
    kind VARCHAR NOT NULL,
    bowler_credited BOOLEAN NOT NULL,     -- metric_catalogue.md (verify in M2)
    is_batter_dismissal BOOLEAN NOT NULL, -- false for retired hurt / retired not out
    fielder_ids VARCHAR[] NOT NULL,
    fielders_json VARCHAR,                -- source fielder records (names, substitute flags)
    PRIMARY KEY (match_id, innings_number, delivery_seq, wicket_index)
);

CREATE TABLE replacements (                -- effective only from the recorded delivery onward
    match_id VARCHAR NOT NULL,
    innings_number INTEGER NOT NULL,
    delivery_seq INTEGER NOT NULL,
    seq INTEGER NOT NULL,
    replacement_type VARCHAR NOT NULL,    -- match | role
    team_id VARCHAR,
    player_in_id VARCHAR,
    player_out_id VARCHAR,
    role VARCHAR,
    reason VARCHAR,
    PRIMARY KEY (match_id, innings_number, delivery_seq, seq)
);
