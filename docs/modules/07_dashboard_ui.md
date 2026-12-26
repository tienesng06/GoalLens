# UI: dashboard cho người xem bóng đá

## 1. Bài toán

Sau M6, dashboard đúng số nhưng khó dùng. Người dùng thử ghi lại trong [feedback_UI.md](../feedback_UI.md): chữ lẫn tiếng
Việt và tên cột kỹ thuật, đổi trang là mất đội đang xem, gõ `Ozil` không ra Özil, trên điện thoại không thấy cột điểm.

Câu hỏi của phần này: *làm sao để một người chỉ biết bóng đá tự tìm được câu trả lời, mà không số nào bị đổi và không
câu nào nói quá điều dữ liệu cho phép?* Kế hoạch đã duyệt: [plans/ui.md](../plans/ui.md), làm trong ba phần UI-A, UI-B, UI-C.

## 2. Bản đồ

| File | Vai trò |
|---|---|
| `app/streamlit_app.py` | Menu hai nhóm, bảy trang |
| `app/components/common.py` | Khung trang, đọc có cache, nhãn xG, `show_table` và bấm ô để mở trang |
| `app/components/choices.py` | Ô chọn giải, đội, cầu thủ, trận; giữ lựa chọn và ghi vào địa chỉ |
| `app/components/header.py` | Dải đầu trang có số lớn, thanh so sánh hai đội, phút kiểu bóng đá |
| `app/components/pitch.py` | Shot map và danh sách cú sút |
| `app/components/theme.py` | Màu, CSS, và `follow_browser`: hỏi trình duyệt về giao diện và bề rộng |
| `app/components/phone.py` | Bề rộng cột trên điện thoại |
| `app/components/verdicts.py` | Ba câu kết luận của trang xG model |
| `app/components/checks.py` | Dòng trạng thái và cảnh báo bằng lời của trang Data quality |

```text
bấm tên trong bảng ─► open_link: ghi id ─► switch_page ─► choose() đọc id ─► trang mới, địa chỉ mới
trình duyệt ─► follow_browser so giao diện và bề rộng với cái Python đã dùng ─► khác thì chạy lại một lần
registry ─► conclusions() ─► ba câu        meta.dq_results ─► build_status(), warning_texts() ─► một dòng, vài câu
```

## 3. Công nghệ và phương pháp

### Câu chữ sinh từ số
Viết cứng "mô hình tốt hơn đoán trung bình" thì câu đó vẫn nằm yên khi mô hình sau kém hơn. `conclusions()` nhận mục `test` của
registry và quyết định bằng khoảng tin cậy 95% của hiệu (mô hình trừ bên kia), không bằng chính hiệu đó:

| Khoảng tin cậy của log loss và Brier | Câu |
|---|---|
| Cả hai nằm dưới 0 | Better than … |
| Cả hai nằm trên 0 | Worse than … |
| Cả hai chứa 0 | No clear difference from … |
| Hai chỉ số nói khác nhau | Mixed against …, rồi ghi từng chỉ số |

Câu thứ ba luôn có: chỉ đo trên bao nhiêu trận, và chưa biết gì về giải khác. Test đưa vào hai bộ số ngược nhau, một bộ có mô
hình kém hơn mốc so sánh. Chỉ thử một bộ thì câu viết cứng vẫn đạt.

### Một dòng trả lời "dữ liệu có ổn không?"
`build_status()` xét theo thứ tự, gặp điều nào trước thì nói điều đó:

| Tình huống | Dòng trạng thái |
|---|---|
| Chưa có build nào | Not checked yet |
| Có test hỏng, bảng không dựng được, bước bị bỏ qua, hoặc dbt dừng giữa chừng | Data not OK |
| Core xong, marts chưa chạy | Not finished |
| Có lần nạp hoặc transform mới hơn marts | Not up to date |
| Còn lại | Data OK, kèm số cảnh báo |

Chưa kiểm không được tính là đạt, nên hai trường hợp đó có dòng riêng. Mỗi dbt test mức `warn` có một câu giải thích trong
`WARNINGS`; một test đọc thư mục dbt và đỏ nếu thiếu câu nào. Con số trong câu lấy từ `failures` của lần build. Riêng cảnh báo
cú sút ngoài sân không nêu số: dbt đếm số *giá trị* sai, không đếm cú sút (dữ liệu thật: dbt ghi 1, có 2 cú sút).

### Python không biết màn hình rộng bao nhiêu
CSS lo được phần lớn: xếp số lớn thành hàng, cỡ chữ. Nhưng cột nào có mặt trong bảng, bề rộng cột và chiều cao biểu đồ do Python
quyết định. `follow_browser` là đoạn JS đã có từ M6 để theo dõi sáng/tối; nay nó báo thêm "đây có phải điện thoại" (tới 640 px, đúng
mốc Streamlit xếp một cột). Lần chạy đầu là bản màn hình rộng, rồi trang chạy lại một lần.

| Cách | Vì sao không chọn |
|---|---|
| Đọc `User-Agent` | Cửa sổ hẹp trên máy tính cũng cần; và chuỗi này đoán sai được |
| Chỉ dùng CSS | Bảng của Streamlit vẽ trên canvas, CSS không ẩn được cột |
| Bản riêng cho điện thoại | Hai bản sẽ lệch nhau |

Bảng ở Leagues mở bản Short trên điện thoại, Full trên màn hình rộng. Đó chỉ là mặc định: đã bấm chọn thì xoay máy vẫn giữ lựa chọn đó.

### Bảng trên điện thoại
Màn hình 390 px chừa cho bảng 356 px. Streamlit chỉ đo mười dòng để chọn bề rộng cột, nên tên dài ở dòng khác bị cắt.
`fit_columns` tự tính từ mọi ô: ước lượng bề rộng từng chữ, vừa thì dùng luôn, thiếu một ít thì cho cột dài nhất xuống hai dòng, thiếu
nhiều thì để bảng cuộn ngang như cũ. Ước lượng được so với Chrome trên 2.076 tên: thiếu nhiều nhất 1,7 px, thừa nhiều nhất 14,7 px.

Bảng Data coverage có chín cột, không cách nào vừa, nên trên điện thoại nó thành danh sách với đúng các số đó.

### Khung sân giống nhau ở mọi bề ngang
Trước UI-C, cột hẹp thấy thêm phần sân bên dưới. Nay các đường kẻ dừng ở vạch giữa sân (hoặc 2 đơn vị dưới cú sút xa nhất), phần thừa để
trống. Vòng tròn giữa sân chỉ vẽ nửa trên, tính bằng góc cắt.

### Lựa chọn sống ở hai nơi
`st.session_state` giữ lựa chọn khi đổi trang; địa chỉ giữ nó khi tải lại hoặc gửi link. Cả hai dùng id: có sáu tên thường gọi trùng
nhau trong cùng một giải. Id lạ thì hiện mục đầu danh sách nhưng không bị ghi đè, nên quay lại giải cũ vẫn thấy đội cũ.

### Phút phản lưới dưới tỉ số
`mart_match_summary` có cột `own_goal_times_for` để trang Matches hiện phút phản lưới, và dbt test `assert_scorers_match_score` kiểm số
người ghi bàn cộng phản lưới bằng tỉ số ở mọi trận.

## 4. Số đo

Đo ngày 2026-12-25 trên dữ liệu thật của năm giải, bằng Chrome.

| Kiểm tra | Kết quả |
|---|---|
| Số liệu trước và sau UI-C | 4.267 màn hình (mọi giải, đội, cầu thủ, trận), khoảng 2,76 triệu ô bảng và điểm biểu đồ: 0 khác. Chỉ chữ của hai trang kỹ thuật đổi |
| Mart | 9 bảng, checksum các cột cũ giống trước UI-A |
| 7 trang × 390 và 1440 px × sáng và tối | 28 lượt: không cuộn ngang, không lỗi, không chữ tiếng Việt |
| Bảng ở Home, 390 px, năm giải | 14 bảng, không bảng nào phải kéo ngang |
| Bảng ngắn ở Leagues, 390 px, bốn giải đủ mùa | Rộng đúng 356 px, thấy Pts ngay |
| Bảng của năm trang bóng đá, 1440 px | Không cột nào bị khuất |
| Số lớn trên điện thoại | Ba số một hàng. Clubs có bốn số nên xếp 2 × 2 |
| Khung sân ở 390, 700, 1000, 1280, 1440, 1920 px | Giống nhau: từ vạch giữa sân lên khung thành |
| Chạy lại khi đổi sáng/tối hoặc đổi bề rộng | Một lần mỗi lần đổi; đứng yên 5 giây: 0 |
| Bảy việc của người dùng thử | 18 lần bấm, trước là 24. Riêng "so các giải" từ 0 thành 1, vì nay nằm trong tab |
| Lỗi giả cài vào để thử test mới của UI-C | 57 lỗi, cả 57 làm test đỏ (hai lỗi chỉ đỏ sau khi sửa test) |

Trang xG model khi dùng `logreg-7a06c100e7bb`:
- Better than guessing the average goal rate: log loss 0,2807 so với 0,3271; Brier 0,0802 so với 0,0906.
- Worse than StatsBomb's xG: log loss 0,2807 so với 0,2688; Brier 0,0802 so với 0,0757.
- Đo trên 57 trận.

Data quality: `Data OK: 221 checks passed, 2 warnings`.

**Chưa vừa ở 390 px:** bảng Full của Leagues và các bảng nhiều cột ở trang khác vẫn cuộn trong khung của mình.

**Chưa vừa ở 360 px**, vì `PHONE` tính cho màn hình 390 px:
- Bảng ngắn ở Leagues của La Liga và Ligue 1 dài hơn khung 4–5 px.
- Bảng ở Home cũng kéo ngang: Ligue 1 và Bundesliga tới 30 px, Premier League 19 px, La Liga 13 px. Serie A thì vừa.
- Dải ba số xếp thành 2 + 1, không còn ba số một hàng.

## 5. Đọc code theo thứ tự

1. `app/streamlit_app.py`, rồi `page_frame` trong `common.py`: mọi trang đi qua đây.
2. `choices.py`: `choose`, rồi `run_page`. Chú ý vì sao địa chỉ chỉ được ghi một lần, ở cuối.
3. `show_table` và `open_link` trong `common.py`.
4. `verdicts.py` và `checks.py`: hàm thuần, đọc cùng `tests/unit/test_verdicts.py` và `test_checks.py`.
5. `theme.py`: `_FOLLOW_JS`, `_remember_screen`, `is_phone`; rồi `phone.py`.
6. `tests/integration/test_status_and_phone.py`: cách giả một chiếc điện thoại khi không có trình duyệt.

## 6. Tự phá để hiểu

Mỗi dòng đã được chạy thật trên bản sao của repo.

| Thử | Kết quả quan sát được |
|---|---|
| Đổi `high < 0` thành `high <= 0` trong `reading` | `test_the_interval_decides_not_the_difference` đỏ: khoảng chạm 0 bị gọi là "Better" |
| Ghi cứng 57 trận, hoặc ghi cứng Premier League | `test_a_model_worse_than_the_baseline_says_so` đỏ. Test với số thật vẫn xanh, nên cần bộ số thứ hai |
| Bỏ nhánh "Mixed" | Hai trường hợp của `test_the_interval_decides_not_the_difference` đỏ |
| Trả "Data OK" khi chưa có build | `test_no_build_is_not_a_good_build` đỏ |
| Đếm `warn` là đạt | Ba trường hợp của `test_the_status_line` đỏ |
| Xóa câu của `assert_own_goal_pairs` | `test_every_dbt_test_that_only_warns_has_words` đỏ |
| Bỏ qua lần nạp mới hơn build | `test_old_marts_are_not_called_ok[load]` đỏ |
| Mặc định Full trên điện thoại | `test_leagues_opens_with_the_points_in_sight_on_a_phone` đỏ |
| Tính bề rộng cột từ số thô thay vì số hiện ra | Lúc đầu **không test nào đỏ**: số mẫu là 0,64, thô và hiện dài gần bằng nhau. Đổi số mẫu thành 1/3 thì đỏ |
| Vẽ lại cả sân thay vì nửa sân | `test_the_map_ends_at_the_halfway_line_at_every_width` đỏ |

## 7. Câu hỏi tự kiểm tra

**Vì sao không viết thẳng ba câu kết luận? Số của mô hình đâu có đổi.**
Đổi khi có mô hình mới. Khi đó trang vẫn khen mô hình cũ, và không test nào thấy.

**Log loss thấp hơn mà vẫn ghi "No clear difference", có mâu thuẫn không?**
Không. Tập test nhỏ, hiệu trung bình có thể do vài trận. Khoảng tin cậy chứa 0 thì dữ liệu chưa đủ để nói bên nào hơn.

**"Data OK, 2 warnings" có phải là che lỗi?**
Hai cảnh báo được nêu bằng lời ngay bên dưới. Chúng là giới hạn đã biết của nguồn. Test mức `error` hỏng thì dòng đó thành "Data not OK".

**AppTest xanh thì giao diện chắc chắn đúng?**
Không. AppTest không chạy JavaScript, không bấm được ô trong bảng, không biết chữ rộng bao nhiêu. Những việc đó phải đo bằng trình duyệt
thật sau mỗi lần sửa hoặc nâng Streamlit.

**Trên điện thoại vì sao không ẩn bớt cảnh báo cho gọn?**
Điện thoại đổi cách xếp, không đổi nội dung. Người xem ở đó cũng cần biết giới hạn của số.
