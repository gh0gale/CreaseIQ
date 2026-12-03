# Data Feasibility Report — P2

Status: **approved by ChatGPT and the user on 3 December 2026 (D-024 to D-029)**, with the clarifications in section 12. Prepared 3 December 2026.

Scope: an empirical check of whether Cricsheet historical data can support the approved F1–F6 behaviour and the replay showcase. It covers IPL, men's T20 internationals (T20I) and men's ODIs. It contains no production code, schema or final metric definitions.

Reproduction: the scripts are in `research/p2/scripts/` and the text outputs in `research/p2/outputs/`. Raw and extracted data go in `research/p2/data/`, which Git ignores. Run order: download archives (section 1), `load.py`, `coverage.py`, `analytics.py`, `bumrah_death_defence.py`, `candidates.py rank`, `candidates.py detail <ids>`, `enrichment.py`. The tools were Python 3.14 with pandas, numpy and requests, all already installed; nothing new was added.

Report structure: sections 1–7 hold the **verified empirical findings** (measured from the downloaded files), section 8 the **exploratory assumptions**, section 9 the **limitations**, section 10 the **recommended decisions**, and section 11 the **decisions still pending P3–P6**.

---

## 1. Acquisition

| File | URL | Bytes | SHA-256 (first 16) |
|---|---|---:|---|
| `ipl_json.zip` | https://cricsheet.org/downloads/ipl_json.zip | 5,214,168 | `46ff2f5e41147510` |
| `t20s_male_json.zip` | https://cricsheet.org/downloads/t20s_male_json.zip | 14,682,590 | `623f9a4d8ed5d4b4` |
| `odis_male_json.zip` | https://cricsheet.org/downloads/odis_male_json.zip | 17,869,812 | `417e4d5ffd7702fa` |
| `people.csv` | https://cricsheet.org/register/people.csv | 1,206,713 | `620c328590a7f57d` |
| `names.csv` | https://cricsheet.org/register/names.csv | 162,630 | `a9be57fafd5299f5` |
| `venues.csv` | https://cricsheet.org/register/venues.csv | 49,212 | `4609b4edda7f1670` |
| `venue_names.csv` | https://cricsheet.org/register/venue_names.csv | 12,619 | `8253ac7e743b7d02` |

- **Retrieval:** 3 December 2026, with plain HTTP GET (`curl`). Every request returned HTTP 200 with no authentication, so the retrieval can be automated.
- **Revision markers:** every file is JSON format `data_version` 1.3.0. Each match carries its own `created` date and `revision` number:
  - Latest `created` date: IPL 2026-06-01; T20I and ODI 2026-12-02.
  - Highest `revision`: 6.
  - The IPL zip's `Last-Modified` header is 3 November 2026.
- **Bundled licence:** each archive contains `LICENSE.txt` (ODC-By).

## 2. Coverage (measured)

| | IPL | T20I (men) | ODI (men) |
|---|---:|---:|---:|
| Matches (unique IDs) | 1,243 | 3,660 | 2,627 |
| Earliest match | 2008-04-18 | 2005-02-17 | 2002-06-27 |
| Latest match | 2026-05-31 | 2026-12-02 | 2026-12-01 |
| 2026 matches | 74 | 549 | 120 |
| 2025 matches | 74 | 531 | 108 |
| Teams | 19 (name strings) | 110 | 27 |
| Players (registry IDs) | 809 | 4,839 | 2,026 |
| Venues (raw strings) | 41 | 244 | 192 |
| Deliveries (incl. extras) | 295,732 | 823,290 | 1,393,517 |
| Legal deliveries | 284,630 | 787,574 | 1,356,051 |
| Super-over deliveries | 175 | 401 | 66 |

**IPL per season:** 58–76 matches. The 2023–2026 seasons have 71–74 each.

**T20I growth:** the T20I archive grew sharply after 2018 (2019: 206 matches; 2024: 611; 2026: 549). Only 1,148 of the 3,660 T20Is are between two ICC Full Members. The first-innings median is 166 in Full Member v Full Member matches and 144 in all others.

**Player identity:**
- Every player name in every match resolves to a Cricsheet registry ID, so 0 players are unresolved.
- Team names are plain strings. Franchise renames, such as "Royal Challengers Bangalore" to "Royal Challengers Bengaluru", need a mapping table.

**Venue identity:** each match's own `registry.venues` field gives a stable venue ID (272 IDs in total), and that ID unifies renamed venues:
- `eef26f35` covers both "Feroz Shah Kotla, Delhi" and "Arun Jaitley Stadium".
- `351ac0b1` covers Chinnaswamy under both "Bangalore" and "Bengaluru".

**Duplicates:**
- 0 duplicate match IDs.
- 0 matches appear in more than one archive.
- 186 T20I matches share a date and teams with another match. Their delivery content differs in every case, so they are same-day double-headers between Associate teams, not duplicates.

### 2.1 Archive coverage versus complete history
These counts describe the **downloaded Cricsheet archives**, not every match ever played.
- **ODI:** the archive starts at ICC ODI number 1,847 (2002). Earlier ODIs (from 1971) are absent. Within the numbered range 1,847–5,068 the archive holds 2,627 matches.
- **T20I:** the archive holds 3,660 matches, with ICC numbers between 1 and 4,931.
- **Gaps:** some unused numbers belong to matches abandoned without play. The remaining gaps are matches Cricsheet does not cover. The exact number of covered matches with play has not been measured.
- **Implication:** career totals computed from the archive can be lower than official records. Totals must be labelled "in available ball-by-ball data", never presented as official career figures.
- **IPL:** 58–76 matches per season, consistent with complete seasons. This was not cross-checked externally.

## 3. Data quality and replay feasibility

### 3.1 Field availability
"Every delivery" or "every match" means the field is always present. Event-conditional fields (wickets, extras, replacements, reviews) appear only when that event happens. Situation-conditional fields (target, super over, miscounted overs) appear only where they apply. Their counts are occurrences, not coverage gaps.

| Field | Availability | Notes |
|---|---|---|
| Match date, season, event, stage, match number | Present on every match (`event` on 7,454 of 7,530) | IPL season labels are strings such as "2007/08" and "2020/21" |
| Toss winner and decision | Every match | Not timestamped |
| Players per team | Every match | These are **participants, not confirmed XIs**. IPL lists 12 per team in 551 team-lists, because the Impact Player is included |
| Player registry IDs | Every player and official | Bridges to ESPNcricinfo (18,981), BCCI (1,329), Pulse and others |
| Venue name and registry ID | Every match; city on 7,075 of 7,530 | No coordinates in Cricsheet |
| Batter, non-striker, bowler | Every delivery | |
| Runs (batter, extras, total) and extra types | Every delivery | Wides, no-balls, byes, leg-byes, penalties |
| `actual_delivery` (over.ball, repeats after a wide or no-ball) | Every delivery | Undocumented in our P1 material; documented on the format page |
| Wickets: kind, player out, fielders | Event-conditional: on all 99,984 wicket deliveries | 7 deliveries record 2 wickets |
| Innings target (runs, overs) | Situation-conditional: 7,369 of 7,396 matches with a second innings | Revised targets carry fewer overs (573 matches) |
| Outcome: winner, margin, result, method | Every match | D/L in 375 matches, "Awarded" in 3 |
| Match replacements | Event-conditional: IPL `impact_player` 557; concussion 33; ODI supersub 95 | A delivery-level record: who came in and out, and when |
| Role replacements (bowler change mid-over) | Event-conditional: 400 | Injury, "excluded – high full pitched balls" and others |
| Powerplay definitions | 14,448 innings | IPL and T20I: mandatory only. ODI: mandatory, fielding and batting |
| Reviews (DRS) | 5,391 deliveries | |
| `missing` (data the source knows it lacks) | 562 matches | Mostly umpires, player of the match, powerplays |
| Super overs | 116 innings | Flagged with `super_over` |
| Match start time, day/night flag | **Not present** | |
| Pitch, weather, ball tracking, shot type | **Not present** | |

### 3.2 Integrity checks (`analytics.py` sanity section)
- **Innings length (format-specific):** 0 of 8,866 innings in standard T20 matches exceed 120 legal balls, and 0 of 4,198 innings in standard ODIs exceed 300. Each format is checked against its own limit.
- **Target versus first innings:** the target equals the first-innings total + 1 in 6,974 of 6,994 matches with no recorded method. Of the 20 mismatches, 19 are **no-result matches with reduced target overs**: legitimate rain revisions where no method is recorded because the match was not completed. One (T20I 1457218, target 2 above first innings + 1) is unexplained. None is in the standard replay pool.
- **Bowler quota:** 26 of 58,105 T20 bowler-innings exceed 24 legal balls, and 14 of 31,499 ODI bowler-innings exceed 60. Of the 26 T20 cases, 24 are in matches the source flags with `miscounted_overs`. Those are faithful records of real umpire miscounts, a legitimate cricket exception, not corruption. Only 2 T20 cases fall in standard matches and remain unexplained. The source flags `miscounted_overs` on 170 innings.
- **Wicket attribution:** 0 innings have more than 10 falls of wicket, and 0 run-outs are credited to a bowler.
- **Retirements:** "retired hurt" and "retired not out" occur 147 times. They are not falls of wicket.

### 3.3 Standard replay suitability
I defined a standard match as one that meets all of these conditions:
- the scheduled overs are 20 (T20) or 50 (ODI);
- there are exactly two innings;
- there is no D/L or awarded result, no "no result" and no tie or super over;
- the match was played on a single day;
- the target overs equal the scheduled overs;
- no over was miscounted;
- the first innings is complete (full length or all out).

| | Standard / all | 2025 | 2026 |
|---|---:|---:|---:|
| IPL | 1,177 / 1,243 | 68 / 74 | 70 / 74 |
| T20I | 3,256 / 3,660 | 457 / 531 | 496 / 549 |
| ODI | 2,099 / 2,627 | 91 / 108 | 101 / 120 |

Reasons a match was excluded (a match can have more than one):

| Reason | Matches |
|---|---:|
| Revised target overs | 573 |
| D/L method | 375 |
| No result | 193 |
| Miscounted overs | 164 |
| First innings short | 152 |
| Innings count | 134 |
| Tie or super over | 81 |
| Multi-day | 21 |
| Non-standard scheduled overs | 11 |
| Awarded result | 3 |

**Straightforward to reconstruct:** score, legal balls, wickets, phase, required rate, active batters and bowler, bowler quotas, partnerships, extras and dismissals. All of these come directly from ordered deliveries.

**Need extra handling:**
- Revised (DLS) targets and shortened innings.
- Super overs and ties.
- Miscounted overs.
- Retired batters who return.
- Concussion and Impact Player substitutions, which change who is available to bat or bowl.
- Mid-over bowler replacement.
- The 20 target mismatches.
- Penalty runs (3 innings).

**Starting XI:** the confirmed XI can be derived as the listed participants minus anyone who came in through a `replacements.match` record. That is an inference from the data, not a timestamped team announcement. The five nominated Impact Player substitutes are not recorded, and neither is the time the XI was announced.

## 4. Historical intelligence feasibility

These numbers cover the full archive with **no replay cutoff** unless stated otherwise. They are feasibility checks, not product statistics. Definitions are in section 8.

### 4.1 Bowling — Jasprit Bumrah
| | Matches | Legal balls | Wickets credited | Economy | Dot % | Boundary % |
|---|---:|---:|---:|---:|---:|---:|
| IPL | 158 | 3,631 | 187 | 7.34 | 40.0 | 14.8 |
| T20I | 92 | 2,002 | 119 | 6.58 | 46.2 | 13.6 |
| T20 combined | 250 | 5,633 | 306 | 7.07 | 42.2 | 14.4 |
| ODI (separate) | 88 | 4,574 | 145 | 4.60 | 58.7 | 8.9 |

**By phase (legal balls / wickets):**

| Phase | IPL | T20I |
|---|---|---|
| Powerplay | 1,266 / 40 | 948 / 39 |
| Middle | 942 / 45 | 330 / 23 |
| Death | 1,423 / 102 | 724 / 57 |

**Opening overs (over 1 of an innings):**
- Bumrah: only 8 in the IPL (2 with a credited wicket; 6.4 runs conceded on average) and 10 in T20Is (3 with a wicket). Historically he is not an over-1 bowler; Bhuvneshwar Kumar has 224 such overs and Boult 140.
- A product insight about an "opening over" for Bumrah would therefore have tiny samples. An insight about his powerplay spell, or the first over of his spell, would be much better supported.

**Final over (over 20) while defending:**
- **Definition:**
  - Counting unit: one **over**, the 20th over (0-based index 19) of a second innings.
  - Eligible innings: chases with a 20-over target and no method, in the IPL or T20Is, super overs excluded.
  - Runs required: target minus the score before the first delivery of that over.
  - Band "12–18": inclusive whole runs.
- Bumrah has bowled 13 such overs (6 IPL, 7 T20I). 11 began with 19 or more required and 2 with 7–11 required; **0 began with 12–18 required.** The fictional example "Bumrah defends 15 in the final over" has no real precedent in this dataset.
- This is a player-specific sample gap, not a reason to drop final-over intelligence. The approved approach (D-026) is broader supported comparisons with their scope labelled: his 19th-over defences, his death-over record and league-wide final-over states.
- His real niche is the **19th over**: 9 instances with 12–18 required at its start (IPL and T20I combined, 2016–2026). Wickets in hand ranged from 3 to 7.
- Across all bowlers, there are 122 IPL and 214 T20I final overs that began with 12–18 required. In the IPL, the defending side won 74, lost 40 and tied 8. Wickets in hand at the start were mostly 3–6.

**Filter funnel for this situation** (all IPL):

| Filter step | Sample |
|---|---|
| All formats | 338 innings |
| T20 | 250 |
| IPL | 158 |
| Death overs | 141 |
| Over 20 | 31 |
| Defending | 6 |
| 12–18 required | **0** |
| + venue or + era | 0 |

### 4.2 Batting
| Player | IPL balls (inns) | T20I balls (inns) | Death-over balls (T20) | Most common entry positions | Chase entries with required rate ≥ 10 | High-requirement state innings* |
|---|---|---|---:|---|---:|---:|
| Kohli | 6,926 (275) | 2,915 (112) | 1,348 | 3 (170), 2 (84), 1 (75) | 44 / 177 | 41 |
| Jadeja | 2,699 (205) | 400 (38) | 1,507 | 6 (83), 7 (70), 5 (53) | 58 / 113 | 20 |
| Hardik Pandya | 2,020 (150) | 1,531 (107) | 1,645 | 5 (86), 6 (72) | 41 / 102 | 21 |
| Suryakumar Yadav | 3,083 (164) | 1,978 (105) | 742 | 4 (113), 3 (96) | 34 / 119 | 24 |
| Pollard (2007–2022 only) | 2,316 (168) | 1,120 (80) | 1,625 | 5 (93), 6 (84) | 54 / 110 | 30 |

\* Distinct innings in which the player was at the crease during a T20 chase with 25–36 balls left, 40–60 runs needed and 5 or more wickets in hand.

- **Entry overs:** Jadeja, Hardik and Pollard typically arrive in overs 12–18, and Jadeja has 117 T20 entries in over 15 or later. Kohli arrived in over 1 in 182 of 387 T20 innings.
- **Pollard:** his last match in this data is in 2022, so he is relevant only to replays from 2022 or earlier.
- **Kohli funnel:**

| Filter step | Balls | Innings |
|---|---:|---:|
| All formats | 25,802 | 693 |
| T20 | 9,841 | 387 |
| IPL | 6,926 | 275 |
| IPL chases | 3,194 | 133 |
| IPL chase death overs | 360 | 45 |
| + against MI | 65 | 6 |
| + at Chinnaswamy | 104 | 11 |

### 4.3 Matchups
| Matchup | IPL balls / runs / dismissals | T20I | Combined T20 |
|---|---|---|---|
| Kohli v Bumrah | 108 / 159 / 5 (18 matches) | 0 (same team) | 108 / 159 / 5 |
| Jadeja v Bumrah | 45 / 61 / 1 | 0 | 45 / 61 / 1 |
| Suryakumar v Bumrah | 12 / 27 / 1 | 0 | 12 / 27 / 1 |

**Most-faced T20 pairs:** Kohli v Narine (180 balls: 141 IPL + 40 T20I), Rohit v Narine (172) and Kohli v Jadeja (160, all IPL). Teammates for the same nation never meet in T20Is, so Indian players' matchups come almost entirely from the IPL. Combining the IPL with T20Is mainly adds depth for cross-national pairs, for example Buttler v Hardik (62 T20I + 45 IPL balls).

**Pair sample sizes across all 151,916 T20 batter–bowler pairs:**

| Balls faced | Pairs |
|---|---:|
| 1–5 | 86,334 |
| 6–11 | 41,767 |
| 12–23 | 17,949 |
| 24–47 | 4,928 |
| 48+ | 938 |

Meaningful matchup evidence therefore exists only for a small minority of pairs. A fallback is the normal case, not the exception.

### 4.4 Match intelligence (standard matches only)
| | First-innings median (IQR) | Mean | 200+ share | Run rate, powerplay / middle / death |
|---|---|---:|---:|---|
| IPL ≤ 2022 (898) | 164 (145–183) | 163.5 | 10.5% | 7.64 / 7.65 / 9.82 |
| IPL 2023+ (279) | 192 (166–214) | 190.4 | 42.3% | 9.51 / 8.90 / 10.85 |
| T20I (3,256) | 151 (123–179) | 150.3 | — | 7.33 / 7.11 / 8.76 |
| ODI (2,099) | 255 (209–296.5) | 251.4 | — | 4.75 / 4.90 / 7.21 (overs 1–10 / 11–40 / 41–50) |

**Venue samples (IPL first innings, string venue names):** Wankhede has 130 innings (27 since 2023), Eden Gardens 97, Chepauk 95 and Chinnaswamy 93. The Kotla shows 0 innings since 2023 purely because it was renamed, which is why venue analysis must use registry IDs.

**Chase state after 15 overs (90 legal balls):**

| | Need 40–55 | + 5–7 wickets in hand | + since 2023 | + one venue | + one opposition |
|---|---|---|---|---|---|
| IPL | 289, chasing side won 65% | 182, won 64% | 38 | 20 (Wankhede) | 22 (MI) |
| T20I | 539, won 43% | 331, won 50% | — | — | — |

**IPL death-over chase states (filter funnel):**

| Filter step | Distinct matches |
|---|---:|
| 13–24 balls left | 1,062 |
| + 25–40 needed | 587 |
| + 4–6 wickets in hand | 376 |
| + venue (Wankhede) | 40 |
| + chasing team (MI) | 52 |
| + 2023+ | 77 |

**Opposition:** there are 113 IPL team pairings (as name strings). The median pairing has 7 standard matches and 70 have fewer than 10, so opposition-specific team benchmarks are thin.

**ODI (separate):** 1,436 chases reach 40 overs. 320 of them needed 60–80 at that point (chasing side won 52%), and 171 if 5–7 wickets are also required in hand.

### 4.5 What the samples imply (observations, not thresholds)
- **Well supported:** competition-level and phase-level benchmarks, plus each established player's overall and phase-level records.
- **Moderate:** comparable chase states without venue or opposition filters, and an established player's entry or late-chase situations (tens of innings).
- **Usually thin:** venue + opposition + era combined; player × exact pressure band; and most individual matchups.
- **Effect of the IPL 2023+ era filter:** it cuts team and chase samples by about 75–80%.

## 5. Format compatibility

| Aspect | IPL | T20I | ODI | Assessment |
|---|---|---|---|---|
| JSON structure | Identical schema | Identical | Identical | **Shared** parser and state engine |
| Innings length | 20 overs | 20 (11 matches scheduled otherwise) | 50 | Configuration |
| Bowler quota | 4 overs (top 1% = 24 balls) | 4 | 10 (top 1% = 60) | Configuration |
| Phases | 1–6 / 7–15 / 16–20 (approved) | Same | Powerplays recorded in data (mandatory, fielding, batting); analytical phases not approved | Configuration; ODI phases pending P3 |
| Replacements | Impact Player since 2023 (in 2023–2026 matches); concussion | Concussion; earlier supersubs | Supersubs (2005–06 era); concussion | Format- and era-specific availability logic |
| Scoring level | Rose sharply in 2023+ | Lower; large Full Member v Associate gap | Different scale | Competition- and era-specific benchmarks |
| Pressure situations | Death-over chases | Same, but opponent strength varies widely | Different time scale (e.g. need 60–80 off 60) | Shared concepts, **format-specific** thresholds and comparisons |
| Exceptional structures | Super overs, DLS, no result | Same, plus more short-overs matches | DLS (most common), supersubs, multi-day | Shared handling flags |

**IPL before and after 2023:** scoring rose in every phase. The 200+ first-innings share went from 10.5% to 42.3%. Substitution records went from 0 matches per season (2021–22) to Impact Player records in 73–74 of 74 matches (2023–26). This data cannot separate the Impact Player rule from other changes happening at the same time (batting approach, venues, ball, squad composition). No causal attribution is made.

**Shared:**
- Parsing, identities (registry IDs for players and venues), ball-by-ball state reconstruction.
- Event detection, metric formulas (runs conceded, balls faced, dismissal credit).
- Evidence and provenance structure.

**Configurable:**
- Innings length, quota, phase boundaries.
- Powerplay rules, replacement rules.
- Era boundaries, competition labels.

**Genuinely format-specific:**
- Benchmarks and score distributions.
- Pressure definitions and thresholds.
- Comparable-state ranges.
- The pooling policy (section 10), and ODI phase semantics.

## 6. Player metadata and enrichment

| Source | Finding | Licence |
|---|---|---|
| Cricsheet People register | 19,027 people with ESPNcricinfo IDs for 18,981. Holds **identifiers only**: no handedness, bowling style or role | ODC-By 1.0 |
| Cricsheet Venue register | 597 venues with ESPNcricinfo IDs and name variants. **No coordinates** | ODC-By 1.0 |
| Wikidata (looked up through the ESPNcricinfo ID, property P2697) | 22 of 24 sample players matched. "Rashid Khan" has 5 Cricsheet people, and only 3 of them are in Wikidata. Batting hand (P741) was present for 0 of 22 and bowling style (P2545) for 1 of 22 (Jadeja). Position (P413) was present for 2 | CC0 |
| Derived from deliveries | Typical role (batter, bowler, all-rounder) and typical batting position and phase usage can be computed from prior matches | Derived from Cricsheet (ODC-By) |

**Conclusion:** no tested open source gives reliable batting handedness or bowling style at scale. A small, manually verified attribute table for the featured players is feasible, provided each source is cited. Matchups or benchmarks broken down by handedness or bowling type should be treated as unavailable unless such a table is approved.

**Weather (Open-Meteo Historical Weather API, `archive-api.open-meteo.com`):**
- **Probe:** 3 venue/date requests all returned HTTP 200 without an API key.
- **Fields tested:** temperature, relative humidity, dew point, precipitation, cloud cover and 10 m wind, hourly. Many more are documented.
- **Coverage:** ERA5 reanalysis back to 1940. Values are grid-cell estimates, for example a grid elevation of 929 m for Bengaluru, not stadium observations.
- **Licence:** data CC BY 4.0, with Copernicus/ERA5 attribution.
- **Terms:** the free API is **non-commercial only**, limited to fewer than 10,000 calls a day, 5,000 an hour and 600 a minute. "Non-commercial" is defined as in Creative Commons; their own examples include educational content and non-profit sites.
- **Open question:** whether a Dream11 internship assignment counts as non-commercial needs **your decision**. A commercial plan or another source may be needed.
- **Blocker:** Cricsheet has no start time or day/night flag, so the hour to sample cannot be set reliably without another source. Weather would describe estimated conditions near the venue, never the actual pitch.

**Pitch reports:** there is no open, structured historical pitch-report source. For 1–3 featured matches, a short summary could be written manually from publicly published pre-match pitch reports, with a citation and link, and labelled as reported rather than measured. Nothing should be bulk-scraped and no wording copied verbatim. Feasible but **manual; needs approval**.

## 7. Candidate replay matches — DEVELOPER-ONLY (contains results)

> Spoiler notice: this section names results and outcomes for research purposes only. The evaluator-facing showcase must not reveal them before the replay cursor reaches them.

Shortlisting method (`candidates.py`):
- **Eligible:** standard matches from 2025–26, in the IPL, Full Member v Full Member T20Is and Full Member v Full Member ODIs.
- **Research heuristic:** a weighted sum of these components. It is not a product formula.

| Component | Weight |
|---|---:|
| Recognisable players (100+ prior same-format appearances) | 1 per player |
| Close finish | 3 |
| Fifties | 1 each |
| Three-wicket hauls | 1 each |
| Prior matchups of 30+ balls that occurred in the match | 0.5 each |

- **Prior samples:** all use matches dated strictly before the candidate.
- **Full output:** `research/p2/outputs/candidates_rank.txt` and `candidates_detail.txt`.

### Recommended (research recommendations, not approved)
| Role | Match ID | Date | Competition | Teams | Venue | Why |
|---|---|---|---|---|---|---|
| **Primary guided IPL** | 1473458 | 2025-04-07 | IPL | RCB v MI | Wankhede, Mumbai | Kohli, Bumrah, Hardik, Suryakumar and Rohit all play, so it covers Aarav (Bumrah + Kohli) and Rajesh (MI). Kohli v Bumrah has 95 prior IPL balls (140 runs, 5 dismissals). RCB 221/5; the MI chase is live into the final over (19 needed, 4 wickets in hand). Bumrah bowls overs 4, 11, 18 and 20. KH Pandya takes 4 wickets in the chase. |
| Alternative IPL (Neha / Jadeja) | 1473489 | 2025-05-03 | IPL | RCB v CSK | Chinnaswamy, Bengaluru | Jadeja scores 77 while chasing, and Kohli 62. Kohli v Jadeja has 148 prior balls. CSK need 15 off the final over with 6 wickets in hand, and the margin is 2 runs. No Bumrah or MI. |
| Alternative IPL | 1527693 | 2026-04-12 | IPL | RCB v MI | Wankhede | Same personas as the primary. Kohli v Bumrah has 101 prior balls. Bumrah bowls overs 17 and 19 in a 240/4 innings. The chase falls further short. |
| Alternative IPL | 1527687 | 2026-04-08 | IPL | GT v DC | Arun Jaitley Stadium | Won by 1 run, with 13 needed off the final over. Strong matchups (Buttler v Axar 95 balls). Few of the persona players. |
| **Primary T20I** | 1512772 | 2026-03-05 | ICC Men's T20 World Cup semi-final | India v England | Wankhede | India 253/7 v 246/7. Bumrah bowls overs 5, 11, 16 and 18, with 45 needed off 18 balls at the start of over 18. Buttler v Hardik has 104 prior balls (62 T20I + 45 IPL). This is the natural demo for **combined T20** matchups. |
| Alternative T20I | 1496575 | 2026-07-04 | India v England | Old Trafford | | 10 needed off 12 balls. Strong combined IPL+T20I matchups. No Bumrah or Kohli. |
| **Primary ODI** | 1466426 | 2025-03-04 | ICC Champions Trophy semi-final | Australia v India | Dubai | Kohli 84 in the chase; Kohli v Zampa has 245 prior ODI balls. Jadeja bowls 8 overs between overs 15 and 29; Smith v Jadeja has 188 balls. A close chase (4 needed off 12). |
| Alternative ODI | 1466428 | 2025-03-09 | Champions Trophy final | NZ v India | Dubai | Kohli, Rohit and Jadeja play; Kohli v Santner has 259 prior balls. 7 needed off 12. |

**Demo positions for the primary IPL match (1473458):**
- **First innings:**
  - Kohli scores 67 off 42 (Kohli v Bumrah insight, phase scoring).
  - Bumrah's spells: overs 4, 11, 18, 20.
  - A late surge from 151/4 after 15 overs to 221/5.
- **Chase:**
  - MI 99/4 after 12 overs; Tilak and Hardik accelerate to 157/4 after 15 (chase-state insight with resources).
  - 19 needed off the final over (critical-situation alert, and the moment for Same Match, Different Fans).
  - An absence from over 8 to over 16 is a strong catch-up interval with several events.
- **Matchup-rich moments:** Kohli v Boult (70 prior balls), Kohli v Santner (58), Rohit v Bhuvneshwar (64).

**Data considerations for all candidates:**
- **Participants:** every IPL candidate lists 12 per side, so the Impact Player substitution must be handled.
- **Venue labels:** they vary ("Arun Jaitley Stadium" with no city; "MA Chidambaram Stadium"). Use registry IDs.
- **Pre-match facts:** XI announcement and toss times are untimed, so the replay must label them as pre-match facts.
- **Persona coverage:** no 2025–26 IPL match found contains both Bumrah and Jadeja (Neha). The custom-persona flow must explain this and offer the closest match, as `showcase_requirements.md` already specifies.

## 8. Exploratory analytical assumptions (not final; P3 decides)

| Metric | Exploratory definition |
|---|---|
| Legal delivery | No wide and no no-ball |
| Balls faced | Every delivery except wides; no-balls count as faced |
| Runs conceded | Runs off the bat + wides + no-ball extras; byes, leg-byes and penalties not charged |
| Bowler-credited wicket | Bowled, caught, caught and bowled, lbw, stumped, hit wicket |
| Fall of wicket | Any dismissal except retired hurt or retired not out |

- **Matchup dismissal:** the batter in question is dismissed on a delivery from that bowler, by a bowler-credited kind.
- **Phases (0-based over index):**
  - T20 (approved): overs 1–6, 7–15, 16–20.
  - ODI (exploratory only): overs 1–10, 11–40, 41–50.
- **Super overs:** excluded from every statistic.
- **Required runs:** target minus the score before the delivery or over.
- **Balls left:** innings length × 6 minus legal balls bowled so far. This is only valid in standard, non-revised innings, so the situational analyses exclude D/L and revised-target matches.
- **Defended:** the bowling team won. Ties are counted separately.
- **Boundaries:** runs off the bat equal to 4 or 6. An all-run four would be miscounted; Cricsheet's `non_boundary` flag is not yet used.
- **Historical cutoff:** only in section 7 and candidate detail (reference match date strictly before the replay match date). Section 4 uses the whole archive to measure feasibility. A same-day double-header cutoff needs match ordering, because no start times are available.
- **Venue analysis:** section 4.4 used name strings. P3 should use registry venue IDs.
- **"Opposition":** a team name string, so franchise renames are not unified.

## 9. Data limitations
1. **No start times or day/night flag.** This blocks reliable weather sampling and ordering within a single day.
2. **No pre-match XI announcement time** and no list of nominated Impact Player substitutes. The XI is derived as participants minus incoming replacements.
3. **No handedness, bowling style or role** in Cricsheet, and very sparse coverage in Wikidata.
4. **No pitch, weather, ball-tracking or shot data.**
5. **Recorded exceptions and residual anomalies:**
   - **Legitimate exceptions:** 19 no-result target revisions, 24 of the 26 T20 quota excesses (miscounted overs) and 170 innings with miscounted overs. These are real events, faithfully recorded, and need explicit handling, not removal as corrupt.
   - **Unexplained:** 1 target mismatch (T20I 1457218), 2 T20 quota excesses in standard matches, and the ODI quota excesses (not individually examined).
6. **T20I composition:** about 69% of T20Is involve at least one Associate team, so unfiltered T20I benchmarks drift away from Full Member cricket.
7. **Team identity is a string;** franchise renames need mapping.
8. **IPL archive:** last updated in November 2026 and ends at the 2026 final (31 May). Seasons are complete for 2023–2026.
9. **Exact matchups and venue × opposition × era filters** are usually too sparse to support player-specific claims.

## 10. Recommended decisions (for P3–P6 review; not approved)
1. **Adopt Cricsheet JSON (IPL, T20I, ODI) and the People and Venue registers** as the historical source. Coverage, quality and licensing are adequate. Download the zip archives directly, with checksums and the per-match `revision` and `created` values for incremental refresh.
2. **Use registry IDs for players and venues,** and a maintained team-alias table.
3. **Initial replay pool:** standard matches only. Exceptional match structures are flagged and explicitly unsupported in the first milestone.
4. **Pooling policy:**
   - Team, venue, scoring and outcome benchmarks: by competition (IPL separate from T20I), with era splits for the IPL (2023+), and T20I optionally restricted to Full Member opponents.
   - Individual player and matchup metrics: may combine IPL and T20I, with the combination disclosed.
   - ODI: never pooled with T20.
5. **Fallback is the normal path.** Phase-level and player-level evidence is plentiful; exact situation, venue and opposition combinations are not. P3 should set broadening orders from the distributions measured here.
6. **Reframe insights the data cannot support:**
   - "Bumrah opening over" becomes a powerplay or spell-start insight.
   - "Final over defending 15" becomes a death-over or 19th-over defence insight, or a league-wide comparable-state outcome clearly labelled as not player-specific.
7. **Player attributes:** a small, manually verified table for featured players only, or omit them.
8. **Weather:** optional and labelled as an estimate. It needs a non-commercial-use decision and a manually sourced start time. **Pitch reports:** optional, manual, cited, featured matches only.
9. **Replays:** 1473458 (IPL), 1512772 (T20I) and 1466426 (ODI) as primaries, with the alternatives listed in section 7.
10. **Commercial APIs:** not needed for historical intelligence; they matter only for any future live mode.

## 11. Pending (P3–P6)
- **P3:**
  - Metric definitions: boundary detection, extras policy, denominators.
  - Minimum sample sizes and uncertainty methods.
  - Comparable-state ranges and broadening order.
  - Pooling rules in detail.
  - Era handling.
  - ODI phases and pressure definitions.
  - Insight ranking.
  - AI grounding.
- **P4:** how unavailable or estimated context is shown in the UI; replay labelling.
- **P5:**
  - Storage and engine.
  - Ingestion automation and refresh cadence.
  - API framework.
  - Persistence and replay branch/reset behaviour.
- **P6:**
  - ODI implementation depth.
  - Final replay catalogue.
  - Whether weather, pitch notes and the attribute table are included.
  - Secondary feature priority.
- **User decisions:**
  - Whether the Open-Meteo free tier suits this assignment.
  - Whether the manual pitch-report and attribute curation is acceptable.
  - The submission deadline.

## Attribution (required for any public use)
- Cricket data: **Cricsheet** (https://cricsheet.org), licensed under the Open Data Commons Attribution License (ODC-By 1.0). Public use must attribute Cricsheet, state the licence and keep the original notices.
- Weather (if used): **Open-Meteo** (https://open-meteo.com), CC BY 4.0. It contains Copernicus Climate Change Service (ERA5) information. Free API: non-commercial use only.
- Wikidata (if used): CC0. No attribution is required, though it is good practice.

## 12. Approval and clarifications (3 December 2026)
- **Approved:** the data foundation and the decisions recorded as D-024 to D-029 in `.claude/context/decisions.md`.
- **Clarifications made after review:**
  1. The innings-length check is format-specific: T20 at most 120 legal balls; ODI at most 300 (section 3.2).
  2. Always-present fields are now distinguished from event- and situation-conditional fields (section 3.1).
  3. The definition and counting unit for Bumrah's zero final-over sample are stated (section 4.1).
  4. Archive coverage is distinguished from complete international history (section 2.1).
  5. Most target mismatches and quota excesses are legitimate recorded exceptions; residual unexplained cases are listed (sections 3.2 and 9).
- **No material calculation error was found.** The reported numbers are unchanged; only their interpretation is refined.
- **Weather and pitch enrichment are optional,** not implementation blockers.

