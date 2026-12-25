# M6: Giao dự án cho người khác

## 1. Bài toán

Đến M5, mọi thứ chạy đúng trên một máy và người viết biết rõ mọi chỗ. M6 hỏi: *một người chưa từng thấy dự án có
dùng được, hiểu được và tin được nó không, chỉ bằng repository?*

Thiếu phần này thì vẫn có pipeline tốt, nhưng:
1. Người lạ không biết gõ lệnh nào trước, và không biết vì sao số của họ khác ảnh trong README.
2. Không ai biết vì sao chọn PostgreSQL hay vì sao `fact_events` không incremental, và có người sẽ "sửa" lại.
3. Dự án dùng dữ liệu StatsBomb mà chưa hiện logo, tức chưa theo đúng điều khoản.

## 2. Bản đồ

| File | Vai trò |
|---|---|
| `app/components/theme.py` | Bộ màu sáng và tối, chọn logo, và theo dõi giao diện của trình duyệt |
| `app/assets/` | Logo StatsBomb (nguyên file gốc), hai bản logo GoalLens |
| `README.md` | Sơ đồ, đường đi từ máy trắng, giới hạn, điều khoản dữ liệu |
| `LICENSE` | MIT cho code, và danh sách những gì không thuộc MIT |
| `docs/decisions/` | Chín quyết định: bối cảnh, quyết định, cái giá |
| `docs/articles/leicester_2015_16.{md,sql}` | Bài phân tích, và câu SQL sau mỗi con số |
| `scripts/leicester_figures.py` | Vẽ hai hình của bài |
| `docs/img/` | Ảnh dashboard, lineage, hình của bài |

```text
trình duyệt đổi sáng/tối ─► JS trong follow_browser so nền trang với giao diện Python đã dùng
                            khác nhau ─► xin chạy lại một lần ─► colours() và logo_path() trả bản mới
```

## 3. Công nghệ và phương pháp

### Vì sao cần JavaScript để đổi màu biểu đồ
Streamlit tự đổi màu chữ và nền, nhưng màu trong biểu đồ do Python chọn. Khi người dùng đổi giao diện, Streamlit
**không chạy lại script**, nên biểu đồ giữ màu cũ: chữ tối trên nền tối. `follow_browser` (tới M6 tên là `follow_theme`) đọc màu nền thật mỗi 200 ms, và khi
lệch thì xin chạy lại đúng một lần.

| Cách | Vấn đề |
|---|---|
| Chỉ dùng giao diện sáng | Người dùng máy ở chế độ tối vẫn đổi được trong menu |
| Màu trung tính dùng chung | Không đủ tương phản trên cả hai nền |
| **Hai bộ màu và một lần chạy lại** | Đã chọn. Đổi lại có một đoạn JS mà CI không chạy được |

Bẫy đã gặp: bản đầu để lại một bộ đếm giờ cũ sau mỗi lần chạy lại. Nó so với giao diện cũ và xin chạy lại mãi, khoảng 10
lần mỗi giây. Nay cả trang chỉ có một bộ đếm.

### Logo là điều khoản, không phải trang trí
User Agreement của StatsBomb, điều 1.4, yêu cầu bài công bố phải có logo. File được giữ nguyên từng byte, một test so sha256. Logo
GoalLens nằm ở đầu sidebar, logo StatsBomb ở cuối nội dung mỗi trang, cạnh dòng ghi nguồn, để không trông như hai bên hợp tác.

### Quyết định được viết kèm cái giá
Mỗi file trong `docs/decisions/` có mục Consequences gồm cả điều dở. Ví dụ
[quyết định 08](../decisions/08_fact_events_not_incremental.md): ngưỡng 60 giây được chốt trước khi đo, và file nói rõ
khi nào nên xem lại.

### Bài phân tích: tách số liệu khỏi diễn giải
Câu hỏi "Leicester giỏi hay may" thật ra là hai câu: bàn so với chất lượng cơ hội, và điểm so với bàn. Mỗi câu có một phần
chỉ gồm số, kèm mã `[Q1]`… trỏ tới SQL, rồi một phần diễn giải không có số mới.

Mô hình GoalLens đã học 27 trong 38 trận của Leicester, nên tự nó không phải nhân chứng độc lập. Một kết luận chỉ được nêu
khi xG của StatsBomb cũng cho thấy; chỗ hai bên khác nhau (hạng 4 và hạng 5 theo hiệu số xG) thì nói ra. Leicester có 13
penalty, nhiều nhất giải, nên bài đưa cả thứ hạng không penalty: khi đó hai bên cùng cho hạng 5.

### MIT chỉ cho code
Tác giả chỉ cấp phép được cho thứ mình sở hữu. Dữ liệu StatsBomb cấm dùng thương mại, còn MIT cho phép. Vì vậy số
liệu, hình, hai logo và bảng từ Wikipedia (CC BY-SA 4.0) được liệt kê là nằm ngoài MIT.

### dbt docs không nằm trong git
Một file 3,3 MB, đổi mỗi lần tạo, và GitHub không hiển thị HTML. Nó được đính vào
[Release `v1.0`](https://github.com/tienesng06/goallens/releases/tag/v1.0), trỏ vào `5c9fdab`. Mặc định file này ghi đường dẫn máy trong `root_path`, nên phải thay:

```bash
cd dbt/goallens && uv run --env-file ../../.env dbt docs generate --static --profiles-dir .
sed -E 's#"root_path": *"[^"]*"#"root_path": "goallens"#g' target/static_index.html > dbt_docs.html
```

## 4. Số đo

| Kiểm tra | Kết quả |
|---|---|
| Test | 264 đạt; `make test-dags` 4 đạt |
| Trang trong Chrome | 7 trang × 2 giao diện × 3 độ rộng (390, 1280, 1920 px): không lỗi, không cuộn ngang |
| Số lần chạy lại khi đổi giao diện | Tối đa 1; đứng yên 10 giây: 0 |
| Số liệu trước và sau khi thêm giao diện tối | Giống hệt ở cả 7 trang, trên database thật |
| Ảnh trong `docs/img` | Sáu ảnh, 84–252 KB, giữ đủ màu (giảm bảng màu từng làm chữ "Lens" của logo thành xám) |
| File dbt docs trong release | 3,3 MB, sha256 `dd05ee5e…ab92e`. 0 kết quả cho tên user, `/Users/`, email và secret. Trong 2.956 cầu thủ của năm giải có 1 tên, N'Golo Kanté, ở comment của `stg_lineup_players.sql`: ví dụ về lỗi dấu nháy, không phải dữ liệu. Trong 98 đội chỉ có 6 đội của ba trận Ligue 1 mà mô tả seed nêu tên. Máy quét lúc phát hành bắt được mọi giá trị cài thử nhưng bỏ sót tên này, vì file viết là `N''Golo Kant\u00e9` còn bản cài thử không có dạng dấu nháy đôi. Reviewer tìm ra; quét lại với dạng đó thì ra đúng 1 tên |

Kết quả chính của bài, Premier League 2015/16:

| Leicester | Thật | xG StatsBomb | xG GoalLens |
|---|---|---|---|
| Bàn từ cú sút | 67 | 66,3 | 65,8 |
| Bàn thua từ cú sút | 36 | 46,1 | 48,5 |
| Bàn thua, 19 trận cuối | 11 | 20,2 | 22,8 |

| Thứ hạng của Leicester | StatsBomb | GoalLens |
|---|---|---|
| xG tạo ra: có penalty / không penalty | 1 / 5 | 2 / 4 |
| Hiệu số xG: có penalty / không penalty | 5 / 5 | 4 / 5 |
| Thủng lưới ít hơn xG: có penalty / không penalty | 1 / 1 | 1 / 1 |

### Máy trắng
Clone mới từ GitHub ở `ef06da8`, database, cache uv và thư mục dữ liệu đều rỗng, chỉ gõ lệnh trong README, Premier League:

| Bước | Giây |
|---|---|
| `git clone`, `make setup` | 2 + 18 |
| `make up migrate` | 3 + 6 |
| `make pipeline` | 247, trong đó tải 88, nạp 90, transform khoảng 20 |
| `train`, `evaluate`, `activate`, `make score marts` | 2 + 1 + 1 + 4 |
| `make test` | 131, 264 test đạt |
| `make pipeline` lần thứ hai | 21, tải 0 file, nạp 0 trận |

| Dung lượng | |
|---|---|
| Thư mục dự án (`.venv` 0,8 GB, `data/` 1,1 GB) | 1,9 GB |
| Cache uv | 0,8 GB |
| Volume PostgreSQL (riêng database 1,6 GB) | 2,7 GB |
| Image `postgres:16` | 0,7 GB |

- **Số khớp:** 380 trận, 1.313.773 event, 9.908 cú sút, 988 bàn từ cú sút, `logreg-7a06c100e7bb`. Trong `evaluation.md`
  chỉ dòng ngày và commit đổi, nên log loss test vẫn là 0,2807. Mọi event truy được về file, commit và lần nạp.
- **7 trang** mở không lỗi cả trước và sau khi có mô hình. Trước: nhãn "xG (StatsBomb, temporary)"; sau: tên mô hình.
- **Chỗ phải làm khác README:** tên project Docker riêng, vì máy này đã có một bản GoalLens; Streamlit không tự mở
  trình duyệt. Cổng 5432 đang bận, nên đổi `POSTGRES_PORT`, đúng cách README hướng dẫn.
- **Chưa trắng hẳn:** Docker, uv, Python 3.12 và image `postgres:16` có sẵn, nên thời gian không gồm phần tải chúng.
  Lần `score` đầu mất khoảng 35 giây dù chưa có mô hình; chưa tìm nguyên nhân, các lần sau vài giây.

### Quét bảo mật
| Kiểm tra | Kết quả |
|---|---|
| `gitleaks` 8.30.1, 72 commit tới `ef06da8` | 0 secret. Cài hai key giả vào một repo khác thì nó báo cả hai |
| Đọc code: SQL, subprocess, file, JavaScript, Docker, CI | Không thấy lỗ hổng khai thác được. SQL dùng tham số; không có `shell=True`; các cổng chỉ mở trên `127.0.0.1` |
| File model (`joblib`) | Mở file có thể chạy code. Đã kiểm SHA-256 với registry; không bảo vệ khỏi người ghi được cả hai |
| Mọi file từng có trong lịch sử | Không có `.env`, dữ liệu StatsBomb hay model; hai file `events/` là dữ liệu giả |
| Email và link phiên Claude trong lịch sử | Lúc quét: email tác giả ở 67 commit, link phiên ở 2 commit. Đã xóa hết ngày 26/12/2026, xem [kế hoạch public](../plans/public.md) |
| Metadata của ảnh | Chỉ có dpi |

## 5. Đọc code theo thứ tự

1. `app/components/theme.py`: `PALETTES`, `current_theme`, rồi `_FOLLOW_JS`.
2. `page_frame` trong `app/components/common.py`: vì sao `follow_browser` và logo đứng trước mọi thứ có thể lỗi.
3. `assert_only_the_theme_changes` trong `tests/integration/test_app.py`: cách chứng minh chỉ có màu đổi.
4. `docs/articles/leicester_2015_16.sql`: ba view tạm ở đầu, rồi Q2, Q6 và Q9.
5. `docs/decisions/09_test_set_opened_once.md`, cạnh `src/goallens/ml/evaluate.py`.

## 6. Tự phá để hiểu

Mỗi dòng đã được chạy thật; lỗi trong code được cài trên bản sao.

| Thử | Kết quả quan sát được |
|---|---|
| 1. `stroke="white"` trong biểu đồ của trang xG model | Test giao diện fail: `'white'` không thuộc bộ màu |
| 2. `color="black"` cho tên đội ở Leagues | Test giao diện fail: `'black'` không thuộc bộ màu |
| 3. Bỏ `follow_browser()` | `test_every_page_is_in_the_frame` fail ở cả 7 trang |
| 4. Bỏ logo GoalLens, hoặc cố định bản sáng | Cùng test đó fail ở cả 7 trang |
| 5. Đổi mật khẩu trong `.env` sau `make up` đầu tiên | `password authentication failed`. Lệnh `\password` trong README sửa được mà không mất dữ liệu |

Trước khi có commit `af26ce4`, ba phép đầu **không** làm test đỏ. Reviewer tìm ra: test chỉ so mã màu dạng `#rrggbb`, nên
màu viết bằng tên lọt qua.

## 7. Câu hỏi tự kiểm tra

**Leicester vô địch nhờ giỏi hay nhờ may?**
Dữ liệu không trả lời được. Nó cho thấy cơ hội thuộc nhóm đầu nhưng không nhất giải (hạng 5 theo hiệu số xG không penalty), thủng lưới ít hơn chất lượng cơ hội
của đối thủ khoảng 10–12,5 bàn, và nhiều hơn khoảng 10 điểm so với hiệu số. Một mùa không tách được giỏi và may.

**Vì sao "phòng ngự tốt" chưa giải thích được chức vô địch?**
Vì sau khi tính cả phòng ngự, hiệu số của Leicester chỉ ngang ba đội kia, và kém Tottenham. Khác biệt nằm ở cách bàn thắng
rải ra: 14 trận thắng cách biệt một bàn.

**Vì sao so với xG của StatsBomb khi đã có mô hình riêng?**
Mô hình riêng đã học phần lớn mùa này. Đồng ý với chính dữ liệu đã học thì không phải bằng chứng.

**Người khác clone về và thấy xG khác ảnh trong README. Lỗi ở đâu?**
Không có lỗi. Chưa train thì dashboard dùng xG của StatsBomb và ghi "temporary"; ảnh dùng xG của GoalLens.

**Vì sao `evaluate` trên máy mới không vi phạm luật mở test một lần?**
Luật cấm **chọn** dựa trên tập test. Đo lại đúng version cũ không chọn gì. Version thứ hai mới bị từ chối.

**CI xanh thì đổi giao diện chắc chắn chạy đúng?**
Không. CI kiểm rằng mọi trang có `follow_browser` và màu đúng bộ, nhưng không chạy JavaScript. Sau khi nâng Streamlit phải thử
đổi giao diện trong trình duyệt.
