# M2: Staging và core (dbt)

## 1. Bài toán

M1 để lại 1,3 triệu event dạng JSONB trong `raw`. Dữ liệu đúng nhưng khó dùng: muốn biết một cầu
thủ đá bao nhiêu phút, phải tự parse JSON, tự hiểu đồng hồ trận đấu, và tự biết những chỗ nguồn ghi
sai. M2 trả lời câu hỏi: *làm sao biến raw thành các bảng dễ truy vấn (trận, cầu thủ, cú sút, số
phút), và chứng minh các bảng đó đúng mỗi lần build?*

Thiếu M2 thì M3 (dashboard) và M4 (mô hình xG) phải tự xử lý JSON và tự đoán ý nghĩa từng trường,
mỗi nơi theo một kiểu. M2 đảm bảo:
1. Mỗi khái niệm có đúng một bảng và một định nghĩa (ví dụ `minutes_played`).
2. Không dòng nào bị xóa trong im lặng. Dòng có vấn đề vẫn được giữ, gắn cờ và liệt kê.
3. Mỗi lần build chạy 127 test, và kết quả được ghi vào `meta.dq_results`.
4. Tỉ số của mọi trận khớp với số bàn tính từ event.

## 2. Bản đồ

```text
raw.competitions ─► stg_competitions ─┐
seed expected_season_matches ─────────┼─► dim_competition_season (coverage_class)
raw.matches ─► stg_matches ─┬─► dim_match ◄─ int_match_periods ◄─┐
                            └─► dim_team                         │
raw.lineups ─► stg_lineup_players ─┬─► dim_player                 │
                                   └─► fact_player_appearances ◄─ int_pitch_changes
raw.events ─► stg_events ─┬─► fact_events ─► flagged_events       ▲
                          ├─► int_match_periods ──────────────────┤
                          └─► int_pitch_changes ◄─ stg_starting_xi ◄─ raw.events
raw.events ─► stg_shots ─► fact_shots
raw.events ─► stg_own_goals ─► fact_own_goals
```

| File | Vai trò |
|---|---|
| `dbt/goallens/dbt_project.yml`, `profiles.yml` | staging là view, core là table; kết nối chỉ qua biến môi trường |
| `dbt/goallens/macros/generate_schema_name.sql` | Dùng đúng tên schema `staging`, `core` |
| `dbt/goallens/models/staging/` | 7 view: chỉ ép kiểu, làm phẳng JSON, đổi tên, flag vắng thành `false` |
| `dbt/goallens/models/core/int_*.sql` | Hai view trung gian để tính số phút |
| `dbt/goallens/models/core/dim_*.sql`, `fact_*.sql`, `flagged_events.sql` | Bảng chiều, bảng sự kiện, danh sách event bị gắn cờ |
| `dbt/goallens/models/*/_*.yml` | Mô tả cột và test generic |
| `dbt/goallens/tests/*.sql` | 13 singular test (đối soát tỉ số, số phút, độ phủ) |
| `dbt/goallens/tests/generic/in_range.sql` | Generic test tự viết: giá trị trong [min, max] |
| `dbt/goallens/seeds/expected_season_matches.csv` | Số đội và số trận dự kiến của 5 giải 2015/16 |
| `migrations/versions/0003_create_dq_results.py` | Bảng `meta.dq_results` |
| `src/goallens/transform.py` | `goallens transform`: lock, chạy `dbt build`, ghi kết quả |
| `tests/fixtures/make_fixtures.py` | Sinh 2 trận tổng hợp chứa các bẫy dữ liệu |
| `tests/integration/test_transform.py` | 22 test: dbt trên fixture, trong DB `_test` |
| `docs/source_semantics.md` | Quy tắc đọc nguồn và các bẫy đã đo |

## 3. Công nghệ và phương pháp

### dbt cho người mới, bằng ví dụ của dự án
- **Model** là một file `SELECT`. dbt bọc nó thành `CREATE VIEW` hoặc `CREATE TABLE` tùy
  `materialized`. Ví dụ, `stg_matches.sql` chỉ là một câu `SELECT` trên `raw.matches`.
- **`ref()` và `source()`** thay cho tên bảng. `{{ ref('stg_events') }}` cho dbt biết model này
  phụ thuộc `stg_events`. Từ các phụ thuộc đó, dbt dựng đồ thị (DAG) để build đúng thứ tự và vẽ
  lineage trong `dbt docs`.
- **Test** là một câu `SELECT` trả về các dòng vi phạm: 0 dòng là pass. Test *generic* khai báo
  trong YAML (`unique`, `not_null`, `relationships`, `accepted_values`, `in_range`). Test
  *singular* là một file SQL trong `tests/`, ví dụ `assert_score_reconciles.sql`.
- **Severity:** `error` làm build thất bại, `warn` chỉ ghi lại. Trên PL 2015/16 chỉ có đúng một
  warn: cú sút ngoài sân.
- **`dbt build`** chạy seed, model và test theo thứ tự của DAG. Test của một model fail ở mức
  error thì các model phía sau bị bỏ qua (`SKIP`).
- **Seed** là một file CSV được nạp thành bảng (`expected_season_matches`).
- **`run_results.json`, `manifest.json`** là hai file dbt ghi vào `target/`: kết quả từng node, và
  mô tả toàn bộ project (test nào gắn với model nào).

### Staging là view, core là table
- Staging chỉ đổi hình dạng dữ liệu, không join và không có quy tắc nghiệp vụ. Để dạng view thì
  không nhân đôi 1,3 GB của `raw.events`.
- Core là table, vì dashboard và mô hình sẽ đọc nhiều lần. `fact_events` và `fact_shots` có index
  trên `match_id`, tạo bằng `post_hook`.
- **Phương án đã loại:** staging dạng table (nhân đôi dung lượng), ephemeral (không test và không
  truy vấn được), incremental (để M5, nếu số đo cho thấy cần).

### Schema `staging` và `core`, không có tiền tố
Mặc định dbt đặt tên schema là `<schema mặc định>_<tên>`, ví dụ `core_staging`. Macro
`generate_schema_name` dùng đúng tên khai báo. Môi trường được tách bằng database (`goallens` và
`goallens_test`), không bằng tiền tố schema.

### `minutes_played`: thời gian thực tế trên sân
**Định nghĩa:** số phút cầu thủ có mặt trên sân, **tính cả bù giờ**, chỉ ở hiệp 1–4. Đá trọn trận
thì bằng thời lượng trận (trung bình 96,41 phút trên PL), không phải 90. Vì vậy chỉ số per-90 sẽ
thấp hơn khoảng 7% so với các trang dùng mốc 90 phút.

Có ba nguồn có thể dùng, và hai nguồn sai:
- **`minute`:** hiệp 2 bắt đầu lại từ 45, nên phút bù giờ hiệp 1 (45–54) trùng với đầu hiệp 2.
  Lấy hiệu hai mốc ở hai hiệp sẽ ra kết quả sai.
- **Positions trong lineups:** 58/59 cầu thủ bị đuổi vẫn ghi "Final Whistle"; có khoảng đảo period;
  có đội không có starter nào.
- **Event (cách đã chọn):** `timestamp` tính từ đầu mỗi hiệp, nên cộng được.

Cách tính:
1. `int_match_periods`: độ dài hiệp = `timestamp` lớn nhất của `Half End` (hai đội). Điểm bắt đầu
   hiệp = tổng độ dài các hiệp trước.
2. `int_pitch_changes`: thời điểm mốc = điểm bắt đầu hiệp + `least(timestamp, độ dài hiệp)`. Event
   sau `Half End` (có ở 13 hiệp) bị kẹp về cuối hiệp.
   - Vào sân: `Starting XI` (thời điểm 0), người vào thay trong `Substitution`, `Player On`.
   - Rời sân: người bị thay ra, `Player Off`, Red Card hoặc Second Yellow (từ `foul_committed`
     hoặc `bad_behaviour`), nhưng thẻ chỉ tính **nếu cầu thủ đang ở trên sân**. Mốc gần nhất trước
     thẻ phải là "vào". Bị đuổi là vĩnh viễn, nên chỉ thẻ đầu tiên có tác dụng.
   - Hai mốc cùng thời điểm của một cầu thủ xếp theo `event_index`, tức đúng thứ tự xảy ra. Luật
     "rời trước vào" chỉ dùng khi đếm cả đội trong `assert_max_eleven_on_pitch`, để một lần thay
     người không bao giờ cho thấy 12 người trên sân.
   - **Lỗi do dữ liệu mới làm lộ (M5).** Bản đầu dùng "rời trước vào" cho cả từng cầu thủ. Premier
     League không có ca nào hai mốc trùng thời điểm nên không test nào thấy. La Liga có trận 3825739:
     Bale vào lại sân 0,5 giây sau `Half End` hiệp 1 nên mốc đó bị kẹp về cuối hiệp, trùng với lúc bị
     thay ra đầu hiệp 2. Hai mốc bị đảo, số phút thành 137,64 thay vì 44,59. Test xen kẽ vào/rời bắt
     được và chặn các bảng phía sau. Vì vậy "thêm giải chỉ cần cấu hình" không đạt ngay lần đầu: phải
     sửa một file `.sql` trước.
3. `fact_player_appearances`: phút = (Σ thời điểm rời − Σ thời điểm vào, cộng thời lượng trận nếu
   mốc cuối là "vào") / 60, làm tròn 2 chữ số. Không có mốc nào thì 0.

Đẳng thức "tổng phút của đội = 11 × thời lượng − phần thiếu người" luôn đúng theo cách tính, nên
không thể dùng làm test. Thay vào đó, các test kiểm tra những tính chất mà cách tính **không** tự
đảm bảo:

| Test | Kiểm tra |
|---|---|
| `assert_max_eleven_on_pitch` | Không đội nào có quá 11 người trên sân |
| `assert_pitch_changes_alternate` | Mốc của mỗi cầu thủ xen kẽ vào, rời, vào… bắt đầu bằng vào |
| `assert_full_teams_play_eleven_times_duration` | Đội không bị đuổi người, không Player Off: tổng giây trên sân = đúng 11 × thời lượng (599/760 đội-trận). Cộng từ `match_seconds` chưa làm tròn, so sánh tuyệt đối: lệch 1 giây ở một cầu thủ là fail |
| `assert_appeared_matches_lineup` | Phút > 0 khi và chỉ khi lineups có positions. Hai nguồn độc lập |
| `fact_player_appearances_minutes_within_match` | 0 ≤ phút ≤ thời lượng trận |
| pytest trên fixture | So với số tính tay: thẻ đỏ, ra rồi vào lại, thẻ cho người đã bị thay, thẻ cho dự bị |

### Giữ lại và gắn cờ, không cách ly
SPEC ban đầu định "cách ly" (quarantine) dòng có tọa độ sai. Nhưng cú sút ngoài sân duy nhất trên
PL lại là một **bàn thắng** (phạt góc vào thẳng). Bỏ nó đi thì đối soát tỉ số hỏng. Vì vậy:
- dòng vẫn ở `fact_shots`, `fact_events`, với `has_valid_location = false`;
- `flagged_events` liệt kê event × lý do (`location_out_of_range`, `penalty_shootout`);
- người dùng nào cần loại thì tự lọc (M4 loại khỏi dữ liệu train).

### `coverage_class`
Tính trong `dim_competition_season` theo số trận đã nạp:
- `full`: có dòng seed, ≥ 95% số trận dự kiến, đủ đội, mỗi đội ≥ 90% của 2 × (số đội − 1);
- `single_club`: không `full`, một câu lạc bộ có mặt trong mọi trận, ≥ 10 trận, không cần seed;
- `sparse`: có ít nhất một trận; `not_loaded`: chưa có trận nào.

### `goallens transform` và `meta.dq_results`
1. Lấy advisory lock **chung với load**: build không bao giờ đọc raw khi đang nạp dở.
2. `run_id` = lần load mới nhất. Chưa load lần nào thì báo lỗi.
3. Xóa `run_results.json` cũ, chạy `dbt build` bằng subprocess. Biến môi trường lấy từ
   `Settings`, nên dbt không bao giờ thấy DB khác với DB của lệnh.
4. Trong `finally`, kể cả khi dbt thất bại: ghi mỗi node một dòng vào `dq_results`. Không có
   `run_results.json` thì ghi một dòng `invocation` với trạng thái `error`.
5. Exit code của lệnh = exit code của dbt.

dbt được gọi qua subprocess, không import, để M5 có thể đặt dbt trong venv riêng của Airflow.

**Giới hạn đã biết:** `dbt build` thay bảng core trước khi test chạy trên bảng đó. Test fail thì
các model phía sau bị bỏ qua, nhưng bản core cũ của chính model đó không được giữ lại.

## 4. Số đo trên dữ liệu thật (Premier League 2015/16)

| Bảng | Số dòng |
|---|---|
| `fact_events` | 1.313.773 (179 MB) |
| `fact_shots` | 9.908, gồm 988 bàn và 91 penalty |
| `fact_own_goals` | 38 |
| `fact_player_appearances` | 13.678, gồm 10.469 lần ra sân và 8.360 lần đá chính |
| `dim_player` / `dim_team` / `dim_match` | 644 / 20 / 380 |
| `dim_competition_season` | 80: PL 2015/16 `full`, 79 mùa `not_loaded` |
| `flagged_events` | 3: 1 shot, 2 pass `location_out_of_range` |

- `dbt build`: 146 node (1 seed, 9 table, 9 view, 127 test). Kết quả: 145 pass, 1 warn
  (`fact_shots_location_in_pitch`, đúng cú sút tại [120.2, 1.0]).
- Đối soát tỉ số: 760/760 cặp trận-đội khớp.
- Chạy transform hai lần: checksum của cả 10 bảng core giống hệt.
- Thời lượng trận: 93,02–103,38 phút, trung bình 96,41. Hiệp 1 trung bình 47,05, hiệp 2 trung bình
  49,36.
- 59 cầu thủ bị đuổi (56 đội-trận) mất 1.978,6 phút. Tổng phút thiếu của 56 đội-trận đó là
  1.988,1, lớn hơn 9,5 phút vì gồm cả lúc cầu thủ khác tạm rời sân (Player Off rồi Player On).
  Nguyên mẫu trong kế hoạch ghi 1.979, khớp với con số thứ nhất.
- Thời gian (máy cá nhân, 4 thread): `goallens transform` khoảng 20 s. Riêng `dbt build`: 17,7–17,9
  s với `int_*` là view, 14,9–15,6 s nếu đổi sang table (3 lần mỗi cách). Chênh 2,5 s nên giữ view.
  Node chậm nhất là `fact_events` (khoảng 11 s).

### Tính tay 5 cầu thủ thật, trận 3754217 (Chelsea 2–0 Arsenal)
Hiệp 1 dài 2918,326 s, hiệp 2 dài 3038,204 s, cả trận 5956,530 s = **99,28 phút** (Čech đá trọn
trận: 99,28).

| Cầu thủ | Trường hợp | Phép tính | Bảng |
|---|---|---|---|
| Gabriel | Thẻ vàng lúc 44:54, thẻ đỏ (`bad_behaviour`) lúc 45:44 ở hiệp 1 | 2744,427 / 60 | 45,74 |
| Calum Chambers | Vào thay lúc hiệp 2, 00:00.217 | (5956,530 − (2918,326 + 0,217)) / 60 | 50,63 |
| Francis Coquelin | Player Off 21:41.335, Player On 22:04.886, bị thay ở hiệp 2, 00:00.217 | (1301,335 − 0 + 2918,543 − 1324,886) / 60 | 48,25 |
| John Terry | Dự bị không vào sân | không có mốc | 0,00 |
| Mesut Özil | Bị thay ở hiệp 2, 29:33.392 | (2918,326 + 1773,392) / 60 | 78,20 |

Thêm Cazorla (Second Yellow ở hiệp 2, 33:23.074): (2918,326 + 2003,074) / 60 = 82,02, khớp bảng.
Lineups ghi Özil rời sân lúc "74:33", tức là không tính 3,6 phút bù giờ của hiệp 1.

## 5. Đọc code theo thứ tự

1. `docs/source_semantics.md`: các bẫy của nguồn. Đọc trước thì mới hiểu vì sao có các model.
2. `dbt/goallens/models/staging/stg_events.sql`, rồi `stg_shots.sql`: JSON trở thành cột.
3. `models/core/int_match_periods.sql` → `int_pitch_changes.sql` → `fact_player_appearances.sql`:
   toàn bộ logic số phút.
4. `models/core/_core.yml`: mô tả cột và test generic. Rồi `dbt/goallens/tests/`.
5. `models/core/dim_competition_season.sql`: `coverage_class`.
6. `src/goallens/transform.py`, rồi `pipeline_lock` trong `load.py`.
7. `tests/fixtures/make_fixtures.py` (docstring mô tả từng bẫy), rồi
   `tests/integration/test_transform.py`.

Lệnh hữu ích:
```bash
make transform                     # build + test trên DB thật, ghi meta.dq_results
make dbt-docs                      # lineage tại http://localhost:8080
set -a; . ./.env; set +a; cd dbt/goallens && uv run dbt build --profiles-dir . --select staging
```

## 6. Tự phá để hiểu

Các thí nghiệm dưới đây đã được chạy thật.

| Thử | Kết quả quan sát được | Bài học |
|---|---|---|
| Bỏ điều kiện "đang ở trên sân" của thẻ đỏ, chạy `test_transform.py` | 15/22 test fail. Test xen kẽ vào/rời trên `int_pitch_changes` fail, nên dbt bỏ qua `fact_player_appearances` | Fixture có các ca mà dữ liệu thật không có (cả 59 thẻ trên PL đều rơi vào cầu thủ đang ở trên sân) |
| Phiên bản đầu của test 0 ≤ phút ≤ thời lượng so với thời lượng chưa làm tròn | 3.258 dòng fail: 96,42 > 96,4167 | Hai vế của phép so sánh phải được làm tròn như nhau |
| Sửa `home_score` thành 5 trong raw của DB `_test`, chạy transform | Exit khác 0, `dq_results` có đúng một dòng fail: `assert_score_reconciles` | Lỗi được ghi lại, không chỉ in ra màn hình |
| Giữ advisory lock từ một session khác rồi chạy `goallens transform` | `another load or transform is running`, exit 1 | Load và transform loại trừ nhau |
| Chạy transform hai lần trên PL | Checksum của 10 bảng core giống hệt | Build tất định |
| `flagged_events` đọc từ `stg_events` (view) so với đọc từ `fact_events` (table) | 4,04 s xuống còn 0,43 s, nội dung giống hệt | View đọc lại JSONB mỗi lần được truy vấn |
| `int_*` dạng table thay vì view | 15,3 s so với 17,8 s | Chưa đáng đổi: ít hơn 15% |

## 7. Câu hỏi tự kiểm tra

**Vì sao không tính phút bằng trường `minute`?**
Hiệp 2 bắt đầu lại từ 45, nên các phút bù giờ của hiệp 1 trùng với đầu hiệp 2. `timestamp` tính
từ đầu mỗi hiệp nên cộng được: điểm bắt đầu hiệp + timestamp.

**Vì sao không tin positions trong lineups?**
58/59 cầu thủ bị đuổi vẫn ghi "Final Whistle", có khoảng đảo period, và Swansea ở trận 3754047
không có starter nào. Lineups chỉ dùng làm danh sách cầu thủ và để kiểm tra chéo (phút > 0 khi và
chỉ khi có positions).

**Thẻ đỏ cho một cầu thủ đã bị thay ra thì sao?**
Không đổi số phút. Thẻ chỉ là mốc rời sân nếu mốc gần nhất trước nó là "vào". `sent_off` vẫn là
true.

**Vì sao "tổng phút = 11 × thời lượng − phần thiếu người" không phải là một test tốt?**
Nó luôn đúng theo cách tính, kể cả khi quy tắc sai. Test tốt kiểm tra tính chất mà cách tính không
tự đảm bảo, ví dụ không quá 11 người trên sân, hoặc khớp với một nguồn độc lập.

**Vì sao giữ cú sút ngoài sân thay vì loại bỏ?**
Đó là một bàn thắng thật. Loại đi thì đối soát tỉ số hỏng. Gắn cờ giữ được cả hai: tỉ số đúng, và
M4 vẫn lọc được.

**`dq_results` vẫn có dữ liệu khi `dbt build` thất bại không?**
Có. Việc ghi nằm trong `finally`. Nếu dbt không ghi được `run_results.json`, một dòng `invocation`
với trạng thái `error` ghi lại exit code.

**Vì sao transform dùng chung lock với load?**
Để `dbt build` không đọc raw khi một trận đang được thay giữa chừng (DELETE rồi COPY).

**Vì sao staging là view mà core là table?**
Staging chỉ đổi hình dạng và chỉ được đọc khi build. Để dạng table thì nhân đôi 1,3 GB. Core được
đọc nhiều lần nên tính sẵn.
