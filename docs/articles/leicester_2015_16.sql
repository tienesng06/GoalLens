-- Every number in leicester_2015_16.md. It creates temporary views only. Run it with:
--   docker compose exec -T db psql -U goallens -d goallens < docs/articles/leicester_2015_16.sql
-- "goallens" xG is that of the active model, logreg-7a06c100e7bb. Without an active model the column
-- xg holds StatsBomb's values, so both sources would show the same numbers: Q0 tells which it is.
\set ON_ERROR_STOP on
\pset footer off
-- One row per club and shot, twice: for the club that shot and for the one that faced it.
create temporary view club_shots as
select team_name as club, true as own, is_goal, is_penalty, xg, statsbomb_xg, match_id
from marts.mart_match_shots where competition_id = 2 and season_id = 27
union all
select opponent_name, false, is_goal, is_penalty, xg, statsbomb_xg, match_id
from marts.mart_match_shots where competition_id = 2 and season_id = 27;

create temporary view club_totals as
select
    club,
    count(*) filter (where own) as shots,
    count(*) filter (where not own) as shots_against,
    count(*) filter (where own and is_goal) as goals,
    count(*) filter (where not own and is_goal) as conceded,
    sum(statsbomb_xg) filter (where own) as sb_for,
    sum(statsbomb_xg) filter (where not own) as sb_against,
    sum(xg) filter (where own) as gl_for,
    sum(xg) filter (where not own) as gl_against
from club_shots
group by club;

create temporary view club_margins as
select
    team_name as club,
    count(*) filter (where goals > goals_against) as wins,
    count(*) filter (where goals - goals_against = 1) as one_goal_wins,
    count(*) filter (where goals = 1 and goals_against = 0) as one_nil_wins,
    count(*) filter (where goals - goals_against >= 3) as wins_by_three,
    count(*) filter (where goals < goals_against) as defeats,
    count(*) filter (where goals_against - goals = 1) as one_goal_defeats
from marts.mart_club_match_trend
where competition_id = 2 and season_id = 27
group by team_name;

set default_transaction_read_only = on;

\echo '[Q0] Source of the xg column'
select distinct xg_source from marts.mart_match_shots where competition_id = 2 and season_id = 27;

\echo '[Q1] Final table, top five'
select rank, team_name, won, drawn, lost, goals_for, goals_against, goal_difference, points
from marts.mart_league_table
where competition_id = 2 and season_id = 27 and rank <= 5
order by rank;

\echo '[Q2] Goals from shots against xG, with ranks among 20 clubs (own goals are not shots)'
select *
from (
    select
        club, shots, goals, conceded, shots_against,
        round(sb_for, 1) as sb_for, rank() over (order by sb_for desc) as sb_for_rank,
        round(gl_for, 1) as gl_for, rank() over (order by gl_for desc) as gl_for_rank,
        round(sb_against, 1) as sb_against, rank() over (order by sb_against) as sb_against_rank,
        round(gl_against, 1) as gl_against, rank() over (order by gl_against) as gl_against_rank,
        round(sb_for - sb_against, 1) as sb_diff,
        rank() over (order by sb_for - sb_against desc) as sb_diff_rank,
        round(gl_for - gl_against, 1) as gl_diff,
        rank() over (order by gl_for - gl_against desc) as gl_diff_rank
    from club_totals
) as ranked
where sb_diff_rank <= 6 or gl_diff_rank <= 6
order by sb_diff_rank;

\echo '[Q3] Goals minus xG, five lowest differences in defence'
select *
from (
    select
        club,
        round(goals - sb_for, 1) as sb_attack,
        rank() over (order by goals - sb_for desc) as sb_attack_rank,
        round(goals - gl_for, 1) as gl_attack,
        rank() over (order by goals - gl_for desc) as gl_attack_rank,
        round(conceded - sb_against, 1) as sb_defence,
        rank() over (order by conceded - sb_against) as sb_defence_rank,
        round(conceded - gl_against, 1) as gl_defence,
        rank() over (order by conceded - gl_against) as gl_defence_rank
    from club_totals
) as ranked
where sb_defence_rank <= 5 or club = 'Leicester City'
order by sb_defence_rank;

\echo '[Q4] Leicester: penalties apart'
select
    case when own then 'for' else 'against' end as side,
    is_penalty,
    count(*) as shots,
    count(*) filter (where is_goal) as goals,
    round(sum(statsbomb_xg), 1) as sb_xg,
    round(sum(xg), 1) as gl_xg
from club_shots
where club = 'Leicester City'
group by own, is_penalty
order by own desc, is_penalty;

\echo '[Q5] Penalties taken, three highest, and the league'
select coalesce(club, 'all clubs') as club, count(*) as taken, count(*) filter (where is_goal) as scored,
    round(avg(is_goal::int), 3) as rate, round(avg(xg), 3) as gl_xg_each,
    round(avg(statsbomb_xg), 3) as sb_xg_each
from club_shots where own and is_penalty
group by rollup (club)
order by taken desc
limit 4;

\echo '[Q6] Leicester: first and second half of the season'
select
    case when t.match_number <= 19 then 'matches 1-19' else 'matches 20-38' end as half,
    count(*) filter (where s.own and s.is_goal) as goals,
    round(sum(s.statsbomb_xg) filter (where s.own), 1) as sb_for,
    round(sum(s.xg) filter (where s.own), 1) as gl_for,
    count(*) filter (where not s.own and s.is_goal) as conceded,
    round(sum(s.statsbomb_xg) filter (where not s.own), 1) as sb_against,
    round(sum(s.xg) filter (where not s.own), 1) as gl_against
from club_shots as s
inner join marts.mart_club_match_trend as t on s.match_id = t.match_id and s.club = t.team_name
where s.club = 'Leicester City'
group by 1
order by 1;

\echo '[Q7] Wins by margin'
select * from club_margins
where club in ('Leicester City', 'Arsenal', 'Tottenham Hotspur', 'Manchester City')
order by wins desc, club;

\echo '[Q8] One-goal wins, five highest'
select club, wins, one_goal_wins, rank() over (order by one_goal_wins desc) as rank
from club_margins
order by one_goal_wins desc, club
limit 5;

\echo '[Q9] Points a straight line through the other 19 clubs gives for a goal difference'
with fit as (
    select
        regr_slope(points, goal_difference) as slope,
        regr_intercept(points, goal_difference) as intercept
    from marts.mart_league_table
    where competition_id = 2 and season_id = 27 and team_name <> 'Leicester City'
)
select t.team_name, t.goal_difference, t.points,
    round((fit.intercept + fit.slope * t.goal_difference)::numeric, 1) as line_points,
    round((t.points - fit.intercept - fit.slope * t.goal_difference)::numeric, 1) as above_line,
    round(fit.slope::numeric, 2) as points_per_goal
from marts.mart_league_table as t cross join fit
where t.competition_id = 2 and t.season_id = 27
order by t.rank
limit 5;

\echo '[Q10] Leicester matches the GoalLens model learned from'
select
    case
        when t.match_date <= (m.split ->> 'train_end')::date then 'train'
        when t.match_date <= (m.split ->> 'validation_end')::date then 'validation'
        else 'test'
    end as part,
    count(*) as matches
from marts.mart_club_match_trend as t
inner join ml.model_registry as m on m.is_active
where t.competition_id = 2 and t.season_id = 27 and t.team_name = 'Leicester City'
group by 1
order by 2 desc;

\echo '[Q11] Without penalties: xG created, xG difference, and goals conceded minus xG faced, with ranks'
with totals as (
    select
        club,
        count(*) filter (where not own and is_goal) as conceded,
        sum(statsbomb_xg) filter (where own) as sb_for,
        sum(statsbomb_xg) filter (where not own) as sb_against,
        sum(xg) filter (where own) as gl_for,
        sum(xg) filter (where not own) as gl_against
    from club_shots
    where not is_penalty
    group by club
)
select *
from (
    select
        club,
        round(sb_for, 1) as sb_for, rank() over (order by sb_for desc) as sb_for_rank,
        round(gl_for, 1) as gl_for, rank() over (order by gl_for desc) as gl_for_rank,
        round(sb_for - sb_against, 1) as sb_diff,
        rank() over (order by sb_for - sb_against desc) as sb_diff_rank,
        round(gl_for - gl_against, 1) as gl_diff,
        rank() over (order by gl_for - gl_against desc) as gl_diff_rank,
        round(conceded - sb_against, 1) as sb_defence,
        rank() over (order by conceded - sb_against) as sb_defence_rank,
        round(conceded - gl_against, 1) as gl_defence,
        rank() over (order by conceded - gl_against) as gl_defence_rank
    from totals
) as ranked
where sb_diff_rank <= 5 or gl_diff_rank <= 5
order by sb_diff_rank;
