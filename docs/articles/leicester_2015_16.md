# Leicester City 2015/16: chance quality or overperformance?

Leicester won the Premier League with 81 points, ten more than Arsenal in second place [Q1]. Did they create
and allow chances like champions, or did results run ahead of the chances? That is two questions, and
they have different answers:

1. **Goals against chances:** did Leicester score and concede what their chances suggest?
2. **Points against goals:** did those goals bring the usual number of points?

Expected goals (xG) is the probability that a shot is scored, summed over shots. Two sources are used here:
StatsBomb's own xG, and the GoalLens model. The GoalLens model learned from 27 of Leicester's 38 matches [Q10],
so it is not an independent witness for this season. A finding counts here only if StatsBomb's xG shows it too.
Codes such as [Q1] point to the queries in [leicester_2015_16.sql](leicester_2015_16.sql).

## 1. Goals against chances

### What the data shows

| Leicester, shots only | Goals | StatsBomb xG | GoalLens xG |
|---|---|---|---|
| Scored | 67 | 66.3 | 65.8 |
| Scored, without penalties | 57 | 56.1 | 54.5 |
| Conceded | 36 | 46.1 | 48.5 |
| Conceded, without penalties | 32 | 43.0 | 45.1 |

Sources: [Q2], [Q4]. The final table shows 68 goals scored, because one was an own goal by an opponent.

- **Attack.** Leicester scored about as many goals as their chances were worth: 0.7 more by StatsBomb's xG and
  1.2 more by GoalLens' [Q3]. Their total xG was the highest in the league by StatsBomb and the second highest by
  GoalLens [Q2]; without penalties it was only fifth (56.1) and fourth (54.5) [Q11].
- **Penalties.** Leicester took 13, more than any other club, and scored 10 [Q5]. They make up 10.2 of the 66.3
  xG [Q4].
- **Defence.** Leicester conceded 10.1 goals fewer than StatsBomb's xG and 12.5 fewer than GoalLens'. Both are the
  largest gaps in the league; the next club by StatsBomb's xG is Crystal Palace, with 5.8 [Q3]. Without penalties the
  gaps are 11.0 and 13.1, still the largest [Q11].
- **When.** In the first 19 matches they conceded 25 goals from 25.9 StatsBomb xG. In the last 19 they conceded
  11 from 20.2 [Q6].
- **Overall.** By xG difference Leicester rank fifth with StatsBomb (+20.1) and fourth with GoalLens (+17.3).
  Arsenal lead with both [Q2]. The two sources disagree on the rank, and agree that it is not first. Without
  penalties the difference shrinks to +13.1 and +9.4, and both put Leicester fifth [Q11].

![Goals conceded minus xG faced for all 20 clubs; Leicester has the lowest value with both xG sources](../img/leicester_defence.png)

### How I read it

The attack needs no special explanation: its goals match the chances, and the chances were among the best in the league. Part of that
came from an unusual number of penalties, so the figures without them are the fairer comparison. On those Leicester
sit just behind the leading group: a strong attack, not the strongest.

The gap is at the other end, and it opened in the second half of the season. xG cannot say why. Conceding less
than the chances suggest mixes the goalkeeper, defenders who disturb a shot in ways the model does not see, and
opponents who finished badly. It is consistent with good defending, with good fortune, and with both. One season
is too short to separate them.

## 2. Points against goals

### What the data shows

| Club | Points | Goal difference | Wins | Wins by one goal | Defeats |
|---|---|---|---|---|---|
| Leicester City | 81 | +32 | 23 | 14 | 3 |
| Arsenal | 71 | +29 | 20 | 7 | 7 |
| Tottenham Hotspur | 70 | +34 | 19 | 6 | 6 |
| Manchester City | 66 | +30 | 19 | 6 | 10 |

Sources: [Q1], [Q7].

- Four clubs had almost the same goal difference. Tottenham's was better than Leicester's, with 11 points
  fewer [Q1].
- A straight line through the other 19 clubs gives 70.9 points for a goal difference of +32. Leicester took 10.1
  more [Q9].
- Leicester won 14 matches by a single goal, more than any other club [Q8], and seven of them 1–0. They won only
  four by three goals or more; Manchester City won ten that way [Q7].

![Points against goal difference for all 20 clubs; Leicester is about ten points above the line](../img/leicester_points.png)

### How I read it

The defence alone does not explain the title. Conceding so little helped give Leicester a goal difference like
that of their rivals, not a better one. What set them apart is how the goals were spread: few were spent on
big wins, and many decided a match.

That describes what happened and does not explain it. A team that protects a lead well would show this pattern.
So would a team for which close matches happened to fall the right way. The number of narrow wins proves neither
character nor luck.

## So, chance quality or overperformance?

Some of both, in different places. The chances were those of a team near the top of the table, though not of the
best team in it, and an unusual number of penalties lifted their total. Results then ran ahead of the chances
twice: fewer goals conceded than the shots suggest, and more points than the goals suggest. The data shows the
size of each step. It does not show whether either could be repeated.

## Limits

- This is one season of one club. No test of chance was made, and no other season was compared.
- GoalLens learned from about 70% of this season's matches, Leicester's included, so its totals may sit closer to the
  real goals than they would on new matches.
- GoalLens gives every penalty 0.873, the rate in its training matches. The league scored 0.813 over the whole
  season, and StatsBomb uses 0.784 [Q5]. That is one more reason to look at the rows without penalties.
- Neither total says anything about where a shot was going after it was struck, so the goalkeeper's part cannot be
  separated here.
- The line in section 2 describes this one table. It is not a model of how goals become points.

## Data

<img src="../../app/assets/statsbomb_logo.png" alt="StatsBomb" width="200">

Data: [StatsBomb Open Data](https://github.com/statsbomb/open-data), Premier League 2015/16, at the commit pinned
in this repository. The data and this analysis may not be used commercially (StatsBomb Public Data User Agreement,
1.2.2). The figures are drawn by [leicester_figures.py](../../scripts/leicester_figures.py).
