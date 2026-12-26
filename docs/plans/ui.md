# Kế hoạch UI

Owner duyệt ngày 25/12/2026.

Nguồn: `docs/feedback_UI.md` ở `8af819c`, đã được reviewer kiểm trên bản `1db33ce` với dữ liệu thật.
Mã LỖI-xx và UI-xx trỏ về file đó. Kế hoạch này thắng khi hai file khác nhau.

## 1. Quyết định của owner
1. Giao diện **toàn bộ tiếng Anh**, theo bảng thuật ngữ ở mục 6 của feedback. Tài liệu trong `docs/` vẫn tiếng Việt.
2. Màu: **phương án A**, theo màu logo (xanh đen và xanh lá).
3. Chia ba phần, mỗi phần dừng chờ review.

## 2. Reviewer đã kiểm
| Mục | Kết quả |
|---|---|
| LỖI-01, 02, 03, 04, 08, 10; UI-07; UI-10 (mặc định là thủ môn 0 cú sút) | Tái hiện đúng |
| Tương phản các màu trong feedback | Tính đúng |
| Bảng màu của feedback (mục 7.1) | **Không dùng.** Xanh lá "bàn thắng" và xanh lá "W" gần như trùng nhau (ΔE 7, cần 15); vàng nâu và xanh lá khó phân biệt với người mù màu |
| LỖI-05, 06, 07, 09 | Chưa tự tái hiện. Builder tái hiện trước khi sửa |

## 3. Bỏ hoặc đổi so với feedback
| Mã | Quyết định | Vì sao |
|---|---|---|
| UI-29 | **Bỏ** | So tổng bàn với tổng xG của La Liga, Ligue 1 là đang đo mô hình trên các giải được giữ làm tập test sạch. Không hiện, không tính, không dùng làm lý do thiết kế |
| UI-11 | Đổi | Bảng ngắn ở trang chủ theo **một giải đang chọn**. Xếp hạng xG gộp nhiều giải là so xG giữa các giải, SPEC §12 cấm |
| UI-32 | Đổi | Giữ ba nhóm của mart: Open play, Set piece, Penalty. Thêm nhóm thứ tư sẽ lệch với bảng Set pieces của Clubs. Lọc theo ba nhóm này |
| UI-34 | Đổi | Câu kết luận phải sinh từ số trong registry và khoảng tin cậy, không viết cứng |
| Vạch suất châu Âu | Bỏ | Không có dữ liệu |
| UI-19 (thứ hạng per 90) | Để sau | Cần thêm luật và ngưỡng, không phải việc giao diện |
| LỖI-05 (Dark theo từng trang) | Giữ là giới hạn đã biết | Hành vi của Streamlit, không vá bằng JavaScript |
| Mục 7.1 (màu) | Thay bằng mục 4 dưới đây | |

## 4. Màu và kiểu
| Vai trò | Light | Dark |
|---|---|---|
| Dải đầu trang | `#0f2038` → `#1b4a45`, chữ trắng, chữ phụ `#cfdce8` | như Light |
| Bàn thắng, tab, mục đang chọn, bên hơn trong thanh so sánh | `#1f8a3b` | `#2fa04f` |
| Chữ màu xanh lá | `#1c7f36` | `#5fd38d` |
| Cao hơn xG (▲) | `#257de0`, chữ `#1d5fbf` | `#338ced`, chữ `#85b8f8` |
| Thấp hơn xG (▼) | `#c2570c` | `#e76624`, chữ `#f2a070` |
| W / D / L | `#15803d` / `#5f6762` / `#b42318` | `#5fd38d` / `#b5b1ab` / `#ff8f85` |
| Chữ phụ, chú thích | `#59615d`, không làm mờ | `#b5b1ab` |

- Xanh lá và đỏ chỉ cho W/L, GD, xGD (ngoài vai trò bàn thắng và mục đang chọn ở bảng trên). G − xG và "vs xG" dùng xanh dương và cam, vì vượt xG không phải là giỏi.
- Không đặt xanh lá cạnh cam trong cùng một biểu đồ. Màu luôn đi kèm chữ, dấu hoặc ▲▼.
- Mọi màu nằm trong `theme.py` hoặc `config.toml`. Trước khi dựng, kiểm lại bằng skill `dataviz`; test tương phản sẵn có phải
  phủ cả màu mới.
- Đầu mỗi trang bóng đá là một dải: tên, một dòng thông tin, tối đa ba số lớn (Clubs: bốn). Dải viết bằng `st.html`,
  mọi tên phải qua `html.escape`.

## 5. Phần UI-A: nền móng
1. Đưa `docs/feedback_UI.md` vào `main` (cherry-pick `8af819c`). Lưu kế hoạch này ở `docs/plans/ui.md`, link từ handoff.
2. **Tiếng Anh** cho mọi chữ trên bảy trang, biểu đồ, tooltip và thông báo. Cảnh báo rút ngắn theo mục 6.3, **không bỏ
   câu nào**.
3. **Menu hai nhóm:** Football (Home, Leagues, Clubs, Players, Matches), About the data (xG model, Data quality).
4. **Nguồn dữ liệu:** logo StatsBomb và "Data: StatsBomb Open Data" ở chân phần nội dung của mọi trang, kể cả khi mất
   database. Kèm tên mô hình xG đang dùng. (LỖI-01, UI-04)
5. **Bộ chọn chung** League → Club → Player / Match, trên một hàng. (LỖI-02, 03, 04; UI-01, 10, 30)
   - Giữ lựa chọn khi đổi trang; địa chỉ chứa lựa chọn, mở lại ra đúng chỗ.
   - Địa chỉ dùng **id**, không dùng tên: có 6 tên thường gọi trùng nhau trong cùng một giải.
   - Players và Matches có "All clubs". Mặc định là cầu thủ nhiều bàn nhất; danh sách xếp theo số bàn và nói rõ điều đó.
   - Tìm bằng `filter_mode="contains"`. Gõ `Ozil` và `Aguero` phải ra đúng người.
6. **Bấm tên để mở trang** đội, cầu thủ, trận từ các bảng. (UI-02)
7. **Tên thường gọi:** `core.dim_player.player_nickname` đã có, trống thì dùng tên đầy đủ. Đưa vào các mart cần dùng.
   Tìm được bằng cả hai tên. (UI-18)
8. Màu, cỡ tiêu đề 28–32 px, bớt khoảng trống đầu trang, chú thích không mờ. Ẩn nút Deploy bằng
   `client.toolbarMode = "viewer"`. (LỖI-08, UI-07, UI-22)

**Reviewer đã thử với Streamlit 1.69:**
- `bind="query-params"` có bẫy: mở link rồi sang trang khác thì mất lựa chọn, và `st.switch_page(query_params=…)` báo lỗi
  khi tham số đó đã gắn với ô chọn.
- Cách này chạy đúng khi đổi trang, tải lại, mở link và bấm từ bảng (bản thử dùng tên làm giá trị, chưa thử với id):

```python
def choose(label, key, options, **kw):
    """The choice lives in session_state[key]; the widget mirrors it. A new session reads the address."""
    state, widget = st.session_state, "_" + key
    wanted = state.get(key, st.query_params.get(key))
    state[widget] = wanted if wanted in options else options[0]
    value = st.selectbox(
        label,
        options,
        key=widget,
        filter_mode="contains",
        on_change=lambda: state.update({key: state[widget]}),
        **kw,
    )
    state[key] = value
    st.query_params[key] = value
    return value


# From a table: st.session_state.update(player=...); st.switch_page(...)
```

  Tham số trong địa chỉ là chuỗi còn id là số, nên phải đổi kiểu. Id lạ thì về mặc định, không báo lỗi.
- Để gõ "ozil" ra Özil: nhãn kèm dạng không dấu khi hai dạng khác nhau, ví dụ `Mesut Özil (Mesut Ozil)`.
- `toolbarMode = "viewer"` ẩn Deploy và vẫn giữ menu Light / Dark.
- `st.dataframe` báo ô được bấm qua `on_select="rerun", selection_mode="single-cell"`.
- Cột `pinned=True` bị tô xám và nhảy lên đầu bảng: không dùng cho cột Team.
- AppTest không kiểm được địa chỉ và việc đổi trang như trình duyệt thật, nên các hành vi này phải thử bằng trình duyệt.

## 6. Phần UI-B: năm trang bóng đá
| Trang | Việc | Mã |
|---|---|---|
| Home | Một câu nói web là gì. Trận, cú sút, bàn thắng lên đầu. Ba bảng năm dòng của giải đang chọn: Top scorers, Best xGD, Biggest wins, bấm được. Log loss, Brier, ROC-AUC chuyển sang xG model | UI-05, 06, 11, 12 |
| Leagues | Ba tab: Table, xG analysis, Compare leagues (**không có xG**). Bảng `Pos Team Pl W D L GF GA GD Pts Last 5 xGD xG rank vs xG`, nút Short / Full. Short là `Pos Team Pl W GD Pts` | UI-20, 21, 26, 27, 28 |
| Clubs | Dải đầu: hạng, Pts, W – D – L, GF – GA, xGD. Bảng Results có H/A, tỉ số, W/D/L, xG – xGA. Câu "Conceded 12.6 fewer than expected" thay cột "Cách đọc" | UI-16, 23, 24, 25 |
| Players | Ba số lớn: Goals, xG, Non-penalty G − xG. Shot map cạnh Per 90 và Biggest chances. Bảng cú sút có Opponent. Lọc cú sút theo tình huống | UI-13, 14, 15, 17, 32 |
| Matches | Tỉ số lớn, người ghi bàn và phút. Thanh so sánh xG, npxG, Shots. Giải thích vì sao xG của StatsBomb khác. Lọc cú sút theo tình huống, thay ô lọc "Shot type" | UI-08, 31, 32, 33 |

- **Last 5** xếp từ cũ tới mới và phải ghi rõ điều đó.
- **Phút:** StatsBomb đếm từ 0, bóng đá đếm từ 1, nên phút hiển thị là `minute + 1`. Bù giờ viết `45+2'`, `90+5'` theo cột
  `period`. Ví dụ để test: Vardy gặp Sunderland, `minute` 65 và 94, hiện `66'` và `90+5'`. Áp dụng cho dải đầu, bảng cú sút và
  tooltip, để cùng một bàn không có hai phút khác nhau. Không đổi cột trong mart.
- **Phản lưới:** dữ liệu không có tên người đá. Ghi "Own goal 34'" cho đội được hưởng. Số người ghi bàn cộng phản lưới phải
  bằng tỉ số ở mọi trận; viết dbt test cho điều này. Dashboard chỉ đọc `marts`, nên cần đưa phản lưới vào mart.
- **Lọc theo tình huống** (UI-32): đúng ba nhóm của mart, Open play, Set piece, Penalty, không thêm nhóm thứ tư. Ở Matches, bộ
  lọc này thay ô lọc "Shot type"; cột "Shot type" trong bảng cú sút vẫn giữ để nhận ra đá phạt trực tiếp. Bộ lọc chỉ đổi shot
  map và danh sách cú sút. Các số tổng của trận và của cầu thủ không đổi theo, và trang phải nói rõ điều đó. Nhãn đã chọn của
  bộ lọc phải đạt tương phản 4,5:1 ở cả Light và Dark.
- **Đội chưa đủ mùa** (Leverkusen): không hiện hạng.
- Ligue 1: cảnh báo ba trận thiếu vẫn nằm trên bảng xếp hạng.
- Ô trống hiện "–", không hiện `None`. Tên đội không bị cắt ở 1440 px. (LỖI-06, 07)

## 7. Phần UI-C: hai trang kỹ thuật, điện thoại, tài liệu
1. xG model: ba câu kết luận trên đầu, phần kỹ thuật giữ nguyên. Bỏ câu tự trỏ về chính nó. (UI-34, LỖI-10)
2. Data quality: một dòng trạng thái trên đầu, cảnh báo viết bằng lời, số lấy từ `meta.dq_results`. (UI-35)
3. Điện thoại 390 px: ba số một hàng, thấy Pts không cần cuộn, khung sân giống nhau ở mọi bề ngang. (UI-37, 38; LỖI-09)
4. SPEC §12, README, sáu ảnh trong `docs/img`, module doc, handoff.

## 8. Ranh giới
- **Không số nào được đổi**, trừ cách ghi phút ở mục 6. Trước và sau mỗi phần, so mọi con số của bảy trang trên dữ liệu thật; checksum các cột cũ của
  mọi mart phải giữ nguyên. Chỉ thêm cột.
- Không train, không evaluate, không `--reopen-test`, không tính metric nào của mô hình trên La Liga, Serie A, Ligue 1, Bundesliga.
- Test đổi chữ thì chỉ sửa chữ. Không xóa, không nới điều kiện nào.
- Logo StatsBomb giữ nguyên file gốc. Không dùng logo hay ảnh của trang khác.
- Không dời tag `v1.0`. Repo vẫn private trong lúc làm UI. Commit bằng email noreply, không có dòng ghi công AI.

## 9. Điều kiện đạt của mỗi phần
1. `make lint`, `make test`, CI xanh.
2. Mở app thật, chụp mọi trang ở 1440 và 390 px, Light và Dark: không tràn ngang, không lỗi, không còn chữ tiếng Việt.
3. UI-A, thử bằng trình duyệt: chọn Leicester ở Clubs → sang Players → tải lại → sang Matches, lựa chọn vẫn giữ. Mở link
   ở cửa sổ mới ra đúng trang. Gõ `Ozil`, `Aguero`, `Vardy`. Bấm tên đội trong bảng.
4. Test cho từng hành vi mới. Với mỗi test, cài thử một lỗi để thấy nó đỏ.
5. Bảy việc ở mục 2 của feedback làm lại được, với ít lần bấm hơn.
6. Cập nhật handoff, push, báo mã commit, rồi **dừng chờ review**.
