{{ config(post_hook='create index on {{ this }} (match_id)') }}
-- In-game shots (periods 1-4); shootout shots are listed in flagged_events. Rows with an
-- out-of-range location are kept with has_valid_location = false; M4 drops them from training.
select
    shot_id,
    match_id,
    team_id,
    player_id,
    event_index,
    period,
    minute,
    second,
    x,
    y,
    coalesce(x between 0 and 120 and y between 0 and 80, false) as has_valid_location,
    body_part,
    shot_type,
    technique,
    play_pattern,
    under_pressure,
    first_time,
    one_on_one,
    aerial_won,
    open_goal,
    follows_dribble,
    redirect,
    deflected,
    saved_off_target,
    saved_to_post,
    key_pass_id,
    shot_type = 'Penalty' as is_penalty,
    outcome_name = 'Goal' as is_goal,
    outcome_name,
    end_x,
    end_y,
    end_z,
    statsbomb_xg
from {{ ref('stg_shots') }}
where period between 1 and 4
