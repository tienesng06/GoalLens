# M1: Extract và raw layer

## 1. Bài toán

M0 cho ra một database rỗng. M1 trả lời câu hỏi: *dữ liệu nguồn vào database thế nào để lần nạp
nào cũng giống nhau, chạy lại không hỏng gì, và từng dòng đều biết mình từ đâu tới?*

Thiếu phần này, mọi tầng phía sau (dbt, mô hình xG, dashboard) đều đứng trên dữ liệu không kiểm
chứng được. Ta sẽ không biết một con số sai là do code hay do nguồn đã thay đổi.

M1 đảm bảo năm điều:
1. Chỉ tải đúng các file cần, ở một commit đã ghim, và không tải lại.
2. Mỗi trận được thay **trọn vẹn hoặc không thay gì**.
3. Chạy lại không thay đổi gì.
4. Record sai bị loại kèm lý do. Cấu trúc JSON lạ được ghi lại thành cảnh báo.
5. Mỗi dòng raw truy được về file, commit và lần chạy.

## 2. Bản đồ

```text
GitHub (statsbomb/open-data @ commit SHA)
   │  goallens extract     extract.py: diff → tải song song → ghi nguyên tử
   ▼
data/landing/<sha>/competitions.json, matches/2/27.json, events/<id>.json, lineups/<id>.json
   │  goallens load        load.py: lock → run → envelope + drift → replace-by-match (COPY)
   ▼
meta.pipeline_runs, meta.source_files, meta.rejected_records, meta.schema_drift
raw.competitions, raw.matches, raw.lineups, raw.events
```

| File | Vai trò |
|---|---|
| `migrations/versions/0002_create_meta_and_raw_tables.py` | 8 bảng của `meta` và `raw`, viết bằng SQL thuần |
| `src/goallens/extract.py` | Đường dẫn landing, tải có retry, chọn trận cần tải |
| `src/goallens/envelope.py` | Kiểm tra từng record: có id, đúng kiểu, không trùng |
| `src/goallens/drift.py` | Liệt kê key path của JSON, so với danh sách đã biết |
| `src/goallens/known_keys.json` | Danh sách key path; M1 sinh từ 380 trận PL 2015/16, M5 sinh lại từ 1.551 trận của 5 giải |
| `src/goallens/load.py` | Advisory lock, sổ sách run, replace-by-match, đếm số liệu |
| `src/goallens/cli.py` | Lệnh `goallens extract [--full]`, `load`, `known-keys` |
| `tests/fixtures/statsbomb/` | 2 trận tổng hợp, có bàn thắng, penalty, luân lưu, phản lưới, tọa độ sai, key lạ |

## 3. Công nghệ và phương pháp

### Ghim commit và diff theo match record
- **Vấn đề:** checksum của file chỉ biết được sau khi đã tải. Nếu dùng checksum để quyết định có
  tải hay không thì phải tải tất cả rồi mới biết.
- **Cách làm:** file `matches/2/27.json` (0,7 MB) chứa match record của từng trận, có
  `last_updated`. Extract so sánh từng record với `raw.matches.payload`. Chỉ trận mới hoặc trận có
  record đổi mới được tải events và lineups.
- **Điểm tinh tế:** nội dung file ở một commit SHA **không bao giờ đổi**. Vì vậy, trong cùng một
  SHA, file nào đã có trong landing thì không tải lại. `--full` chỉ có ích khi đổi commit, cho
  trường hợp nguồn sửa events mà không sửa match record.
- **Checksum vẫn cần**, nhưng ở bước load: so sha256 của file đã tải với file hiện hành của trận.
- **Phương án đã loại:** clone cả repo (nhiều GB). Tải lại mọi thứ mỗi lần (1,1 GB, 82 giây cho
  một lần chạy không có gì mới).

### Tải song song, retry và ghi nguyên tử
- `urllib` (thư viện chuẩn) với 8 luồng. Lần đo: 762 file, 1,14 GB, **81,8 giây**, không có lần
  retry nào.
- `response.read()` không tham số: nếu thân response ngắn hơn `Content-Length`, Python ném
  `IncompleteRead`, nên file thiếu không bao giờ được ghi.
- Retry: HTTP 429/5xx, lỗi mạng (`OSError`) và `IncompleteRead`. Tối đa 5 lần, chờ 1-2-4-8 giây.
  `HTTPError` được xét trước, vì nó cũng là một `OSError`. Nếu không xét trước, lỗi 404 sẽ bị
  retry vô ích.
- Ghi ra `<file>.<pid>.part` rồi `os.replace`. Một file mang tên thật luôn là file hoàn chỉnh. Có
  `pid` trong tên tạm thì hai lệnh extract chạy song song không ghi đè file tạm của nhau.
- **Phương án đã loại:** `requests`/`httpx` (thêm thư viện chỉ cho vài dòng retry), asyncio (phức
  tạp hơn mà không nhanh hơn ở 8 luồng).

### Replace-by-match trong một transaction
- Mỗi trận chạy trong một transaction: `DELETE` events và lineups của trận, upsert
  `raw.matches`, `COPY` events, insert lineups.
- Lỗi ở bất kỳ bước nào thì rollback, và phiên bản cũ của trận còn nguyên.
- **Vì sao không upsert từng event:** nếu nguồn xóa một event, upsert không bao giờ xóa nó khỏi
  raw. Xóa rồi nạp lại thì xử lý được việc này.
- **Vì sao mỗi trận một transaction, không phải cả run:** một trận hỏng không làm mất 379 trận
  tốt, và lock không bị giữ hàng phút.
- **COPY:** cách nạp hàng loạt nhanh nhất của PostgreSQL. Dữ liệu đi qua connection psycopg nằm
  bên dưới connection SQLAlchemy, nên vẫn ở trong cùng transaction.

### Quy tắc lỗi
| Tình huống | Kết quả |
|---|---|
| Một record sai trong file hợp lệ (thiếu `id`, trùng `index`) | Record vào `meta.rejected_records`, trận vẫn nạp, run vẫn `success` |
| File không đọc được, trận không còn event hợp lệ, hoặc không đủ 2 đội | Trận lỗi, giữ phiên bản cũ, các trận khác vẫn chạy, run `failed`, exit 1 |
| Lỗi kết nối DB (`OperationalError`) hoặc Ctrl-C | Dừng cả run, đánh dấu `failed` |
| Trận đã nạp nhưng không còn trong file matches mới | Không xóa, chỉ ghi vào `stats.stale_matches` và log cảnh báo |
| Hai lệnh load cùng lúc | Lệnh thứ hai thoát ngay, nhờ `pg_try_advisory_lock` |
| Tiến trình bị giết giữa chừng | Run kẹt ở `running`. Lần load sau (đã lấy được lock, chứng tỏ không ai khác đang chạy) đổi nó thành `failed` với lý do `interrupted` |

Lock được nhả tường minh bằng `pg_advisory_unlock`, vì đóng connection SQLAlchemy chỉ trả nó về
pool chứ không kết thúc session PostgreSQL.

### Kiểm tra envelope và schema drift
- **Envelope** chỉ kiểm tra "vỏ": id có không, đúng kiểu không, có trùng không. Quy tắc về nội
  dung (tọa độ, danh mục) là việc của dbt ở M2.
- **Drift:** mỗi record được biến thành tập key path, ví dụ `shot.freeze_frame[].location`. Path
  không có trong danh sách thì ghi `new`. Path *bắt buộc* (có mặt trong mọi record khi dựng danh
  sách) mà vắng thì ghi `missing`.
- Danh sách ở M1 sinh từ cả 380 trận bằng `goallens known-keys`, mất 21 giây (M5 sinh lại từ 5 giải):

  | Entity | Bắt buộc | Tùy chọn |
  |---|---|---|
  | competitions | 12 | 0 |
  | matches | 68 | 0 |
  | events | 19 | 195 |
  | lineups | 20 | 4 |

- Drift chỉ là cảnh báo, không chặn việc nạp. Rejects và drift được ghi **một lần cho mỗi nội dung
  file**, không lặp lại mỗi run.
- **Lưu ý:** "0 drift trên PL 2015/16" **không** chứng minh drift detection chạy đúng, vì danh sách
  được sinh từ chính dữ liệu đó. Bằng chứng là các test có key lạ (`new`) và key bắt buộc bị xóa
  (`missing`).

### Truy vết
```text
raw.events.source_file_id ──► meta.source_files (file_path, commit_sha, sha256)
raw.events.match_id ──► raw.matches.run_id ──► meta.pipeline_runs
```
- `meta.source_files` có một dòng cho mỗi *nội dung* file, do ràng buộc unique
  `(file_path, sha256)`. Vì vậy `loaded_run_id` là run **đầu tiên** thấy nội dung đó.
- Run đã nạp phiên bản hiện tại của trận là `raw.matches.run_id`. Lấy ví dụ nạp A, rồi B, rồi lại
  A: lần A thứ hai dùng lại dòng file cũ của A, nhưng `run_id` của trận là run mới nhất.

## 4. Số đo trên dữ liệu thật (Premier League 2015/16)

| Bước | Lần 1 | Lần 2 (không có gì mới) |
|---|---|---|
| `goallens extract` | 81,8 s, 762 file, 1.136.627.011 byte | 0,3–0,5 s, 0 file tải |
| `goallens load` | 66,0 s, 380 trận nạp | 2,8 s, 380 trận `unchanged`, không dòng raw nào bị ghi lại |

(Phiên bản code đầu tiên nạp lần 1 mất 86 s. Con số 66 s là của code cuối cùng, sau khi review.)

| Số đếm | Giá trị |
|---|---|
| Trận / dòng lineups | 380 / 760 |
| Events | 1.313.773 |
| Shots (`type.name = 'Shot'`) | 9.908, trong đó 91 penalty, 0 cú sút luân lưu |
| Bàn từ shot (period 1–4) | 988 |
| Event `Own Goal For` | 38 |
| Tổng `home_score + away_score` | **1.026** = 988 + 38. Không trận nào lệch |
| Records bị loại / drift | 0 / 0 |
| Dung lượng database | 1.381 MB, trong đó `raw.events` chiếm 1.370 MB |

Đối soát chạy theo từng trận: tỉ số của trận bằng số bàn từ shot ở period 1–4 cộng số event
`Own Goal For`. Cả 380 trận đều khớp.

Ước lượng thời gian của load lần 1 (một agent review đo trên 20 file rồi nhân lên 380, nên chỉ
là xấp xỉ): khoảng 26 giây là Python (`json.loads` 6 s, drift 10 s, `json.dumps` 5,6 s, envelope
3,1 s). Phần còn lại là PostgreSQL thực hiện COPY, parse JSONB và cập nhật index.

## 5. Đọc code theo thứ tự

1. `migrations/versions/0002_create_meta_and_raw_tables.py`: hình dạng dữ liệu đích và các ràng
   buộc.
2. `src/goallens/extract.py`: `run_extract`, rồi `matches_to_fetch`, rồi `download`.
3. `src/goallens/envelope.py`, rồi `src/goallens/drift.py`: hai hàm thuần, đọc song song với
   `tests/unit/`.
4. `src/goallens/load.py`: đọc từ dưới lên. `run_load` (lock, run), rồi `_Run.load` →
   `load_season` → `load_match` → `replace_match`.
5. `tests/integration/test_extract_load.py`: mỗi test là một tình huống trong bảng quy tắc lỗi.

## 6. Tự phá để hiểu

Các thí nghiệm dưới đây đã được chạy thật trên dữ liệu PL 2015/16.

| Thử | Kết quả quan sát được | Bài học |
|---|---|---|
| Chạy `goallens load` thứ hai khi lệnh thứ nhất đang chạy | `another load is running`, exit 1 | Advisory lock |
| Xóa một file events đã tải, rồi chạy `extract` và `load` | Extract tải 0 file (record trận không đổi). Load: 380 `unchanged`, `success` | Landing có thể dọn: raw vẫn là bản chuẩn |
| Sau đó chạy `extract --full` | Tải đúng 1 file (file vừa xóa), vì các file khác vẫn còn | `--full` bỏ qua diff nhưng vẫn tôn trọng file bất biến |
| Gửi SIGINT vào load sau 1 s | Exit do SIGINT, run cuối là `failed` với lý do "interrupted by user". Lần load sau `success` | Ctrl-C cũng để lại dấu vết |
| `SCOPE=2:99 goallens extract` | `2:99 not found in competitions.json at commit 4b73…`, exit 1 | Fail fast với thông báo dùng được |

Một bẫy gặp khi làm thí nghiệm SIGINT: chạy `goallens load &` trong một script, rồi `kill -INT`,
thì *không có gì xảy ra*. Shell không tương tác cho tiến trình nền bỏ qua SIGINT, và Python thừa
hưởng điều đó. Phải khởi động tiến trình với handler SIGINT mặc định thì mới thấy được hành vi
thật.

## 7. Câu hỏi tự kiểm tra

**Vì sao không dùng checksum để quyết định có tải file không?**
Checksum chỉ có sau khi tải. Thứ biết được trước là match record trong file matches nhỏ. Checksum
được dùng ở bước load.

**Upsert từng event có gì sai so với replace-by-match?**
Upsert không bao giờ xóa một event mà nguồn đã bỏ đi. Replace-by-match xóa rồi nạp lại trong một
transaction.

**Nếu tiến trình chết giữa trận thứ 200 thì sao?**
Transaction của trận 200 rollback. 199 trận trước đã commit. Lần chạy sau bỏ qua chúng (checksum
trùng) và nạp từ trận 200. Run cũ được đánh dấu `interrupted`.

**Vì sao `meta.source_files.loaded_run_id` không đủ để biết run nào nạp phiên bản hiện tại?**
Vì cùng một nội dung file chỉ có một dòng. Khi nạp A, rồi B, rồi lại A, dòng của A vẫn mang run
đầu tiên. `raw.matches.run_id` mới cho biết lần nạp gần nhất.

**Vì sao "0 drift" trên PL 2015/16 không chứng minh drift detection hoạt động?**
Vì danh sách key được sinh từ chính dữ liệu đó. Phải thử với key lạ và key bị thiếu, như các test
đã làm.

**Vì sao xét `HTTPError` trước `OSError`?**
`HTTPError` là lớp con của `OSError`. Đảo thứ tự thì lỗi 404 sẽ bị retry như lỗi mạng.

**Vì sao phải gọi `pg_advisory_unlock` thay vì chỉ đóng connection?**
SQLAlchemy dùng connection pool. Đóng chỉ trả connection về pool, session PostgreSQL vẫn sống và
lock vẫn bị giữ.
