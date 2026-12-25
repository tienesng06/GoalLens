# M3: Marts và dashboard

## 1. Bài toán

M2 để lại các bảng core đúng nhưng còn chi tiết: mỗi dòng là một cú sút, một lần ra sân. Câu hỏi của
người xem lại ở mức khác: *Leicester có xứng đáng vô địch không? Cầu thủ này sút hay hay chỉ gặp
may?* M3 trả lời: *làm sao gộp core thành các bảng trả lời thẳng câu hỏi, và cho xem mà không gây
hiểu sai?*

Thiếu lớp marts thì mỗi trang tự viết công thức riêng, và hai trang có thể cho hai số khác nhau. M3
đảm bảo:
1. Mỗi chỉ số có đúng một định nghĩa. xG và "tình huống cố định" chỉ được định nghĩa trong
   `mart_match_shots`.
2. Mùa thiếu trận không lọt vào bảng xếp hạng hay phân tích câu lạc bộ.
3. Bảng xếp hạng khớp từng cột với bảng chính thức.
4. Khi dữ liệu cũ, hỏng hoặc chưa có, dashboard nói rõ điều đó.

GoalLens chưa có mô hình xG. Mọi xG ở M3 là của StatsBomb, và dashboard ghi rõ "temporary".

> Phần marts ở đây vẫn đúng. Giao diện đã được làm lại sau M6: tên trang, ô chọn, bảng và bản điện thoại xem ở
> [07_dashboard_ui.md](07_dashboard_ui.md). Tên trang dưới đây là tên mới; số đo và ảnh ở mục 4 là của M3.

## 2. Bản đồ

```text
fact_shots + dim_* ─► mart_match_shots ─┬─► mart_match_summary ─► mart_club_season ─┬─► mart_club_match_trend
                     (định nghĩa xg,    │    (trận × đội)          (chỉ mùa đủ trận) ├─► mart_league_table
                      situation)        │                                            └─► mart_league_season
fact_player_appearances ────────────────┴─► mart_player_season
fact_*, flagged_events, dim_competition_season ─► mart_coverage

marts.* + meta.* ─► repository.py ─► components/common.py (cache, khung, nhãn) ─► views/*.py
```

| File | Vai trò |
|---|---|
| `dbt/goallens/models/marts/*.sql` | 8 mart, dạng table |
| `dbt/goallens/models/marts/_marts.yml` | Mô tả cột, data test và 4 unit test |
| `dbt/goallens/tests/assert_*.sql` | 7 singular test mới cho marts |
| `dbt/goallens/seeds/official_league_tables.csv` | Bảng xếp hạng chính thức PL 2015/16 |
| `scripts/fetch_official_table.py` | Tạo seed trên. Chỉ chạy tay, `make` không bao giờ gọi mạng để lấy nó |
| `migrations/versions/0004_dq_results_unit_test.py` | `dq_results` nhận thêm loại `unit_test` |
| `src/goallens/db/repository.py` | Mọi câu SQL của dashboard |
| `app/streamlit_app.py` | Điểm vào: khai báo các trang, bọc trang trong khung chung |
| `app/components/common.py` | Đọc có cache, khung và thông báo lỗi, nhãn xG, bảng |
| `app/components/pitch.py` | Shot map và bảng cú sút |
| `app/views/*.py` | Mỗi trang một file. M3 có sáu, M4 thêm trang xG model |

## 3. Công nghệ và phương pháp

### Mart là gì, và vì sao xếp tầng
Core giữ sự thật ở mức chi tiết. Mart là bảng đã gộp sẵn cho một câu hỏi. Các mart đọc lẫn nhau theo
tầng, nên công thức điểm chỉ nằm ở `mart_match_summary` và phép cộng theo câu lạc bộ chỉ nằm ở
`mart_club_season`. M4 đổi nguồn xG bằng cách sửa hai cột `xg`, `xg_source` ở một file.

### Các định nghĩa dễ hiểu sai

| Khái niệm | Định nghĩa ở đây | Vì sao |
|---|---|---|
| `goals` của đội | Tỉ số chính thức, gồm phản lưới | Khớp bảng xếp hạng |
| Bàn − xG | `shot_goals − xg`, không gồm phản lưới | Phản lưới không có cú sút nên không có xG |
| `goals_against_minus_xga` | Bàn thủng lưới từ cú sút − xG đối thủ. **Dương là xấu** | Ngược dấu với phía tấn công, nên ghi ở cả YAML và dashboard |
| npxG | xG không tính penalty | Một penalty có xG khoảng 0,78, dễ làm lệch so sánh |
| Tình huống cố định | Pha bóng **bắt đầu** từ phạt góc hoặc đá phạt | Cú sút đến sau vài đường chuyền vẫn được tính. Penalty là nhóm riêng, ném biên thuộc bóng sống |
| per 90 | `chỉ số × 5400 / seconds_played`, từ số giây chưa làm tròn, gồm bù giờ | Thấp hơn khoảng 7% so với các trang dùng mốc 90 phút |
| Mẫu nhỏ | Dưới 450 phút (var `player_min_minutes`) | Khoảng 5 trận |
| Thứ hạng | Điểm, hiệu số, số bàn thắng; bằng cả ba thì cùng hạng (`rank()`) | Luật Premier League. Giải khác có thể dùng đối đầu: phải kiểm tra ở M5 |

### Mùa nào được phân tích gì
`coverage_class` tính ở `dim_competition_season` (M2), các mart chỉ đọc lại:
- `full`: mọi mart;
- `single_club`: `mart_club_season` chỉ giữ câu lạc bộ có mặt trong mọi trận, không có bảng xếp hạng;
- `sparse`: chỉ xem trận và shot map. Trang Players không hiện tổng mùa hay per 90.

### Ba loại kiểm tra bổ sung cho nhau
- **Data test** chạy trên dữ liệu thật mỗi lần build. Nhưng dữ liệu thật chỉ có một mùa `full`, nên
  chúng không thấy được lỗi của `single_club` hay của hai đội bằng điểm.
- **dbt unit test** đưa vào vài dòng giả và so kết quả với số viết tay. dbt chỉ tính những cột có
  trong `expect`: lỗi ở cột không liệt kê sẽ không lộ ra. Chạy *trước* khi build model:
  fail thì bảng cũ còn nguyên. Có 5: độ phủ, single_club, trung bình 5 trận, hạng bằng nhau, và mùa
  không đủ trận.
- **pytest** kiểm tra số tính tay trên fixture, `repository.py` và từng trang.

`assert_season_totals_balance` so mart với **core**, vì marts so với nhau thì có thể cùng sai. Nó
so cả phản lưới, xG sân nhà/sân khách và tình huống cố định, ở cả hai phía. Tổng bàn thắng = tổng bàn
thua chỉ áp dụng cho mùa `full`: ở mùa `single_club` chỉ có một phía.

### Bảng chính thức làm nguồn độc lập
Mọi số khác đều bắt nguồn từ StatsBomb. Seed lấy từ Wikipedia, ghim ở một phiên bản (`oldid`), rồi
commit CSV. Seed rỗng thì phép so sánh không có gì để so và vẫn pass, nên
`assert_official_table_is_complete` đòi đủ 20 dòng. Vì vậy `make test` và `make transform` không cần mạng cho bước này, và kết quả không đổi.

### Streamlit, và một khung chung cho mọi trang
Streamlit chạy lại cả file mỗi lần người dùng thao tác. Hai hệ quả:
- **Cache.** `read()` giữ kết quả theo khóa `data_version`: id lớn nhất trong `dq_results` cộng lần
  load mới nhất. Load hoặc transform xong thì khóa đổi, trang tự lấy số mới. Transform không tạo
  run, nên chỉ dùng `run_id` là chưa đủ.
- **Kết nối ngắn.** Mỗi lần đọc mở rồi đóng ngay. Một transaction để treo sẽ chặn dbt đổi bảng.

**Vì sao thư mục trang tên `views/`.** Streamlit coi thư mục `pages/` cạnh entrypoint là multipage kiểu
cũ, cho tới khi `st.navigation` được gọi lần đầu. Trên server vừa khởi động, mở thẳng `/club_analysis`
sẽ chạy riêng file trang: không attribution, không banner, mất DB thì văng exception. Vào trang chủ một
lần thì lỗi biến mất, nên rất dễ bỏ sót. Tên khác `pages/` thì không còn chế độ cũ.

`page_frame` in attribution, cảnh báo, rồi chạy trang. Nó phân biệt các tình huống:

| Tình huống | Người xem thấy |
|---|---|
| Mất kết nối DB | "Run `make up`" |
| Chưa có mart | "Run `make transform score marts`" |
| Test fail sau khi bảng đã thay | Tên bảng **đã bị thay** bằng dữ liệu không qua test |
| Model lỗi hoặc bị SKIP | Tên bảng **vẫn là bản cũ** |
| dbt dừng, không ghi kết quả | Không biết bảng nào đã đổi |
| Transform chạy sau lần dựng marts cuối | Số có thể cũ hơn core, nhắc dựng lại |
| Có lần load thành công mới hơn build | Nhắc chạy `make transform score marts` |

Dòng cuối so "mới hơn", không so "khác run". Nếu một lần load fail rồi transform, build gắn với lần
load fail đó, khác lần thành công gần nhất nhưng không hề cũ. Đổi lại, một lần load không nạp gì mới
vẫn gây cảnh báo.

### Shot map
Chỉ vẽ nửa sân tấn công, khung thành ở trên; có cú sút từ sân nhà thì khung hình tự dài ra. Bàn
thắng là chấm đặc, còn lại là vòng rỗng, nên không phải dựa vào màu. Cú sút có tọa độ ngoài sân không
được vẽ nhưng có ghi chú, và vẫn được tính.

Hình rộng bằng cột. Chỉ trình duyệt mới biết cột rộng bao nhiêu và chú thích chiếm bao nhiêu chiều cao,
nên giới hạn trục là biểu thức Vega theo `width` và `height`. Nhờ vậy một đơn vị sân luôn dài bằng nhau
ở hai trục. Phần sân được vẽ thì giống nhau ở mọi bề ngang: cột hẹp chừa trống bên dưới, cột rộng chừa trống bên phải.

**Phương án đã loại:** `mplsoccer` (thêm phụ thuộc chỉ để vẽ vài đường), mart cho `dq_results` (ghi
sau `dbt build` nên luôn chậm một lần build), `SELECT` trực tiếp trong từng trang.

## 4. Số đo trên dữ liệu thật (Premier League 2015/16)

| Mart | Số dòng | Thời gian build |
|---|---|---|
| `mart_match_shots` | 9.908 | 0,11 s |
| `mart_match_summary` | 760 | 0,08 s |
| `mart_coverage` | 80 | 0,20 s |
| `mart_player_season` | 561 | 0,07 s |
| `mart_club_season` | 20 | 0,06 s |
| `mart_club_match_trend` | 760 | 0,06 s |
| `mart_league_table` | 20 | 0,05 s |
| `mart_league_season` | 1 | 0,09 s |

- `make transform`: 215 node (2 seed, 17 table, 9 view, 182 data test, 5 unit test), 19,5 s. Kết quả:
  214 pass, 1 warn (vẫn là cú sút ngoài sân của M2).
- Bảng xếp hạng: 20/20 đội khớp bảng chính thức ở cả 8 cột.
- Truy vấn của dashboard, trung vị 20 lần: 1,6–8,2 ms. Chậm nhất là `players` (8,2 ms) và
  `club_shots` (8,0 ms).
- `mart_club_season`, `mart_league_*` và `mart_coverage` không có index: quét cả bảng
  `mart_club_season` mất 0,03 ms.

### Dashboard

| Trang | Ảnh |
|---|---|
| Home (khi đó: Overview) | [m3_overview.png](img/m3_overview.png) |
| Matches (Match Explorer) | [m3_match_explorer.png](img/m3_match_explorer.png) |
| Players (Player Analysis) | [m3_player_analysis.png](img/m3_player_analysis.png) |
| Clubs (Club Analysis) | [m3_club_analysis.png](img/m3_club_analysis.png) |
| Leagues (League Analysis) | [m3_league_analysis.png](img/m3_league_analysis.png) |
| Data quality | [m3_data_quality.png](img/m3_data_quality.png) |

Đọc thử: Leicester vô địch với 81 điểm nhưng chỉ đứng thứ 5 theo hiệu số xG (+20,1; Arsenal +31,5).
Họ ghi bàn gần đúng bằng xG và thủng lưới ít hơn xG đối thủ khoảng 10 bàn. Số liệu không cho biết đó
là thủ môn giỏi, hàng thủ gây khó, hay may mắn.

## 5. Đọc code theo thứ tự

1. `models/marts/mart_match_shots.sql`: `xg`, `situation`.
2. `mart_match_summary.sql` → `mart_club_season.sql`: từ cú sút lên trận, rồi lên mùa. Chú ý điều
   kiện `where` cuối file sau.
3. `mart_player_season.sql`: per 90, và vì sao join theo cả `team_id`.
4. `mart_league_table.sql`, `mart_club_match_trend.sql`: window function.
5. `_marts.yml`, phần `unit_tests`; rồi `tests/assert_season_totals_balance.sql`.
6. `src/goallens/db/repository.py`: `data_version`, `latest_build`, `freshness`.
7. `app/streamlit_app.py` → `components/common.py` → `views/match_explorer.py`.
8. `tests/integration/test_app.py`: cách kiểm tra một trang mà không cần trình duyệt.

```bash
make app                                            # http://localhost:8501
uv run pytest tests/integration/test_marts.py -q    # số tính tay
```

## 6. Tự phá để hiểu

Các thí nghiệm dưới đây đã được chạy thật.

| Thử | Kết quả quan sát được | Bài học |
|---|---|---|
| Trừ 1 giây của một cầu thủ (trận 3753972, dữ liệu thật) | `assert_full_teams_play_eleven_times_duration` fail 1 dòng; `mart_player_season` bị SKIP cùng 11 node khác | Lỗi ở core không lan sang mart, nhưng mart cũ vẫn được hiển thị: phải có banner |
| Bỏ hiệu số khỏi thứ tự xếp hạng (dữ liệu thật) | Test bảng chính thức fail 2 dòng: Crystal Palace 15→16, Bournemouth 16→15. Man City và Man Utd cũng bằng điểm nhưng không đổi hạng | Dữ liệu thật chỉ lộ một phần lỗi |
| Đổi `rank()` thành `row_number()`, hoặc bỏ số bàn thắng khỏi thứ tự | Unit test xếp hạng fail | PL 2015/16 không có hai đội bằng cả ba tiêu chí, nên cần dữ liệu giả |
| Bỏ `team_id` khi join cú sút với phút (dữ liệu thật) | `assert_player_season_reconciles` fail; khóa duy nhất fail 14 dòng | 11 cầu thủ đá cho hai đội; 7 người có sút ở cả hai nên bị nhân đôi dòng |
| Không tính phản lưới | `assert_season_totals_balance` fail 2 dòng, các mart sau bị SKIP | Phải so với core, không so mart với mart |
| Cho hòa 2 điểm | `assert_points_from_results` fail 2 dòng | |
| Giữ cả đối thủ ở mùa `single_club` | Unit test của `mart_club_season` fail | Dữ liệu thật chưa có mùa `single_club` nào |
| Nới bộ lọc độ phủ, tắt unit test | `assert_league_marts_full_only` fail 2, `assert_club_marts_allowed_only` fail 4 | Lớp kiểm tra thứ hai vẫn bắt được |
| Đổi ngưỡng `single_club` từ 10 xuống 9 | Unit test `coverage_class_rules` fail | |
| Tính per 90 từ số phút đã làm tròn | `test_per_90_uses_exact_seconds` fail | Chỉ làm tròn khi hiển thị |
| Tính tình huống cố định theo `shot_type` | 3 pytest fail | `shot_type` chỉ thấy cú đá phạt trực tiếp |
| Khóa cache chỉ dùng lần load | Test `data_version` fail | Transform không tạo run |
| Trang gọi thẳng, không qua khung | `test_every_page_is_in_the_frame` fail ở cả 6 trang | `AppTest.switch_page` đi qua entrypoint, trừ khi thư mục trang tên `pages/` |
| Để trang trong `pages/`, khởi động lại server rồi mở thẳng URL | 5 trang con mất attribution; tắt DB thì hiện exception thô | Phải thử bằng server mới cho từng trang |
| `own_goals_against` đọc phía mình (dữ liệu thật) | `assert_season_totals_balance` fail 17 dòng | Cột không ai so thì sai cũng không biết |
| `set_piece_*_against` đọc phía mình; đảo xG sân nhà và sân khách (dữ liệu thật) | `assert_season_totals_balance` fail 20 dòng, mỗi lỗi một lần chạy | |
| `starts` đếm mọi lần ra sân; `penalty_goals` đếm mọi bàn | `test_player_season_starts_and_penalty_goals` fail | |
| Lật trái phải shot map | `test_shot_map_is_not_mirrored_and_keeps_its_proportions` fail | |
| Chỉ lọc `full` ở cuối `mart_league_season` | Unit test lỗi "division by zero" | Lúc đầu unit test vẫn pass, vì `expect` không có cột `home_advantage` |
| Xóa hết dòng của seed bảng chính thức | Test so sánh pass, `assert_official_table_is_complete` fail | |
| Tắt DB khi mở dashboard | Mọi trang báo "Run `make up`" và vẫn có attribution | |
| Home khi chưa có lần load nào thành công | Trước khi sửa: trang văng lỗi. `/code-review` tìm ra; nay Data quality hiện "None yet" | Load fail vẫn giữ các trận đã nạp xong |

## 7. Câu hỏi tự kiểm tra

**Vì sao dashboard không đọc thẳng core?**
Mỗi trang sẽ tự gộp theo một cách. Mart giữ một định nghĩa, có test, và M4 chỉ phải đổi nguồn xG ở
một chỗ.

**Vì sao phản lưới có trong bàn thắng nhưng không có trong bàn − xG?**
Phản lưới không phải cú sút của đội được hưởng nên không có xG. Tính vào thì phần chênh lệch không
còn so cùng một thứ.

**Đã có data test, sao cần thêm unit test?**
Data test chỉ thấy tình huống có trong dữ liệu. PL 2015/16 không có mùa `single_club`, không có hai
đội bằng cả điểm, hiệu số và bàn thắng.

**Bảng xếp hạng khớp bảng chính thức thì chứng minh được gì?**
Tỉ số, điểm và thứ hạng đúng theo một nguồn độc lập. Nó không chứng minh gì về xG hay số phút.

**Khi một test fail, người xem thấy số nào?**
Bảng có test fail đã bị thay bằng dữ liệu mới, còn các bảng phía sau vẫn là bản cũ. Hai loại có thể
lệch nhau, nên banner liệt kê riêng từng loại.

**Bàn − xG dương có nghĩa là dứt điểm giỏi?**
Không đủ để kết luận. Trong một mùa, phần lớn chênh lệch là may rủi, và còn phụ thuộc mô hình xG.

**Vì sao `streamlit` nằm trong nhóm phụ thuộc riêng?**
Để M5 không phải cài nó vào môi trường Airflow. `import goallens` và CLI không dùng pandas, và có
test giữ điều đó.
