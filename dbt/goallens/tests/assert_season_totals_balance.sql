-- SPEC §8.1 season totals, against core so the marts cannot agree only with themselves.
-- 1) Every club row equals its goals in dim_match, its own goals in fact_own_goals, and its xG and
--    set pieces in fact_shots, for and against, home and away.
-- 2) In a full season, goals for = goals against and xG for = xG against. A single_club season
--    has one club, so only check 1 applies.
-- M4: the xG columns then hold the model's xG; compare them with ml.shot_predictions instead.
{% set columns = ['goals_for', 'goals_against', 'own_goals_for', 'own_goals_against', 'xg_for',
    'xg_against', 'home_xg_for', 'home_xg_against', 'away_xg_for', 'away_xg_against',
    'set_piece_shots_for', 'set_piece_shots_against', 'set_piece_goals_for',
    'set_piece_goals_against', 'set_piece_xg_for', 'set_piece_xg_against'] %}
with sides as (
    select match_id, competition_id, season_id, home_team_id as team_id, true as is_home,
        home_score as goals_for, away_score as goals_against
    from {{ ref('dim_match') }}
    union all
    select match_id, competition_id, season_id, away_team_id, false, away_score, home_score
    from {{ ref('dim_match') }}
),

expected as (
    select
        s.competition_id,
        s.season_id,
        s.team_id,
        sum(s.goals_for) as goals_for,
        sum(s.goals_against) as goals_against,
        sum(g.own_goals_for) as own_goals_for,
        sum(g.own_goals_against) as own_goals_against
        {%- for side in ['for', 'against'] %},
        sum(x.xg_{{ side }}) as xg_{{ side }},
        coalesce(sum(x.xg_{{ side }}) filter (where s.is_home), 0) as home_xg_{{ side }},
        coalesce(sum(x.xg_{{ side }}) filter (where not s.is_home), 0) as away_xg_{{ side }},
        sum(x.set_piece_shots_{{ side }}) as set_piece_shots_{{ side }},
        sum(x.set_piece_goals_{{ side }}) as set_piece_goals_{{ side }},
        sum(x.set_piece_xg_{{ side }}) as set_piece_xg_{{ side }}
        {%- endfor %}
    from sides as s
    cross join lateral (
        select
            {%- for side, team in [('for', '='), ('against', '<>')] %}
            {%- set set_piece = "team_id " ~ team ~ " s.team_id and not is_penalty"
                ~ " and play_pattern in ('From Corner', 'From Free Kick')" %}
            coalesce(sum(statsbomb_xg) filter (where team_id {{ team }} s.team_id), 0)
                as xg_{{ side }},
            count(*) filter (where {{ set_piece }}) as set_piece_shots_{{ side }},
            count(*) filter (where is_goal and {{ set_piece }}) as set_piece_goals_{{ side }},
            coalesce(sum(statsbomb_xg) filter (where {{ set_piece }}), 0)
                as set_piece_xg_{{ side }}{{ ',' if not loop.last }}
            {%- endfor %}
        from {{ ref('fact_shots') }}
        where match_id = s.match_id
    ) as x
    cross join lateral (
        select
            count(*) filter (where benefiting_team_id = s.team_id) as own_goals_for,
            count(*) filter (where benefiting_team_id <> s.team_id) as own_goals_against
        from {{ ref('fact_own_goals') }}
        where match_id = s.match_id
    ) as g
    group by s.competition_id, s.season_id, s.team_id
)

select 'club' as level, c.competition_id, c.season_id, c.team_id,
    c.goals_for, c.goals_against, c.xg_for, c.xg_against
from {{ ref('mart_club_season') }} as c
left join expected as e using (competition_id, season_id, team_id)
where (c.{{ columns | join(', c.') }})
    is distinct from (e.{{ columns | join(', e.') }})
union all
select 'season', c.competition_id, c.season_id, null,
    sum(c.goals_for), sum(c.goals_against), sum(c.xg_for), sum(c.xg_against)
from {{ ref('mart_club_season') }} as c
inner join {{ ref('dim_competition_season') }} as d using (competition_id, season_id)
where d.coverage_class = 'full'
group by c.competition_id, c.season_id
having sum(c.goals_for) <> sum(c.goals_against) or sum(c.xg_for) <> sum(c.xg_against)
