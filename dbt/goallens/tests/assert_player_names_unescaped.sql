-- The source escapes apostrophes as '' in some files; staging repairs them.
select player_id, player_name, player_nickname
from {{ ref('dim_player') }}
where player_name like '%''''%' or player_nickname like '%''''%'
