{{ config(severity='warn') }}
-- A seeded season with fewer loaded matches than expected: partial load or partial source.
select competition_id, season_id, matches_loaded, expected_matches
from {{ ref('dim_competition_season') }}
where matches_loaded > 0 and matches_loaded < expected_matches
