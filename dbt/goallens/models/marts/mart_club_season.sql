-- One row per club × competition-season, only where the matches support it (SPEC §3.5): every club
-- of a full season, and the one club that is in every match of a single_club season.
{% set sides = ['shots', 'xg', 'npxg'] %}
{% set set_pieces = ['set_piece_shots', 'set_piece_goals', 'set_piece_xg'] %}
with totals as (
    select
        competition_id,
        season_id,
        team_id,
        team_name,
        count(*) as matches,
        count(*) filter (where points = 3) as wins,
        count(*) filter (where points = 1) as draws,
        count(*) filter (where points = 0) as losses,
        sum(points) as points,
        sum(goals) as goals_for,
        sum(goals_against) as goals_against,
        sum(own_goals_for) as own_goals_for,
        sum(own_goals_against) as own_goals_against,
        sum(shot_goals) as shot_goals_for,
        sum(shot_goals_against) as shot_goals_against
        {%- for measure in sides %},
        sum({{ measure }}) as {{ measure }}_for,
        sum({{ measure }}_against) as {{ measure }}_against
        {%- endfor %}
        {%- for measure in set_pieces %},
        sum({{ measure }}) as {{ measure }}_for,
        sum({{ measure }}_against) as {{ measure }}_against
        {%- endfor %}
        {%- for venue, condition in [('home', 'is_home'), ('away', 'not is_home')] %},
        count(*) filter (where {{ condition }}) as {{ venue }}_matches,
        coalesce(sum(points) filter (where {{ condition }}), 0) as {{ venue }}_points,
        coalesce(sum(goals) filter (where {{ condition }}), 0) as {{ venue }}_goals_for,
        coalesce(sum(goals_against) filter (where {{ condition }}), 0) as {{ venue }}_goals_against,
        coalesce(sum(xg) filter (where {{ condition }}), 0) as {{ venue }}_xg_for,
        coalesce(sum(xg_against) filter (where {{ condition }}), 0) as {{ venue }}_xg_against
        {%- endfor %}
    from {{ ref('mart_match_summary') }}
    group by competition_id, season_id, team_id, team_name
)

select
    t.*,
    t.goals_for - t.goals_against as goal_difference,
    t.xg_for - t.xg_against as xg_difference,
    t.shot_goals_for - t.xg_for as goals_minus_xg,
    t.shot_goals_against - t.xg_against as goals_against_minus_xga,
    t.xg_for / nullif(t.shots_for, 0) as xg_per_shot_for,
    t.xg_against / nullif(t.shots_against, 0) as xg_per_shot_against
from totals as t
inner join {{ ref('dim_competition_season') }} as c using (competition_id, season_id)
where c.coverage_class = 'full'
    or (c.coverage_class = 'single_club' and t.matches = c.matches_loaded)
