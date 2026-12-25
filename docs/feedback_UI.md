# Góp ý giao diện GoalLens từ một người dùng thử

- **Ngày dùng thử:** 2026-12-25, trên bản code `1db33ce`, máy Mac, trình duyệt trong app.
- **Vai:** người mê bóng đá, theo dõi Premier League, biết xG là gì, không biết code. Tôi không đọc code,
  README hay SPEC trước khi thử.
- **Người đọc:** reviewer, để lập kế hoạch sửa UI cho builder. File này đủ nghĩa khi không có ảnh chụp.
- **Quy ước:** "**Tôi thấy**" là điều đã nhìn thấy trên màn hình. "**Tôi nghĩ**" là ý kiến. Trong các bảng,
  cột *Vấn đề* là điều tôi thấy, cột *Đề xuất* là điều tôi nghĩ.

## 1. Tóm tắt: năm điều đáng sửa nhất

Xếp theo lợi ích cho người dùng.

| # | Điều cần sửa | Vì sao | Chi tiết |
|---|---|---|---|
| 1 | **Đường đi tới cầu thủ và đội.** Lọc theo tầng giải → câu lạc bộ → cầu thủ, tìm được tên không dấu, nhớ giải đã chọn khi sang trang khác, bấm tên trong bảng là mở được trang | Gõ "Ozil" không ra Mesut Özil. Mỗi lần đổi trang lại quay về La Liga. Không bảng nào bấm được sang trang khác | LỖI-02, LỖI-03, UI-01, UI-02, UI-10 |
| 2 | **Một ngôn ngữ, từ của giới bóng đá.** Giao diện tiếng Anh: W – D – L, Pts, GD, Non-penalty | Hiện tên trang tiếng Anh, nhãn tiếng Việt, giá trị lại tiếng Anh. Nhãn dài làm cột bị cắt | UI-03, mục 6 |
| 3 | **Trang chủ phải nói đây là web gì và dẫn tới bóng đá.** Đưa Log loss, Brier, ROC-AUC về Model Evaluation | Mười giây đầu tôi tưởng đây là báo cáo của một mô hình | UI-05, UI-06 |
| 4 | **Thay chữ bằng hình.** Tỉ số lớn và thanh xG đối nhau ở trang trận, ô W/D/L, màu cho số có dấu, ba số lớn thay cho tám số bằng nhau | Mọi số cùng cỡ, mọi biểu đồ cùng một màu xanh, mắt không biết nhìn đâu trước | UI-08, UI-13, UI-16, UI-20, mục 7 |
| 5 | **Điện thoại.** Hiện logo và dòng nguồn StatsBomb, hiện cột điểm, bớt khoảng trống | Ở 390 px, nguồn StatsBomb biến mất (vi phạm một điều bắt buộc) và bảng xếp hạng không thấy điểm | LỖI-01, UI-21 |

## 2. Nhật ký dùng thử

### Mười giây đầu ở trang chủ

Tôi thấy tiêu đề "GoalLens", một hộp xanh ghi "Nguồn xG đang dùng: xG (mô hình logreg-7a06c100e7bb)", rồi ba số
lớn: Log loss 0.281, Brier 0.080, ROC-AUC 0.767. Số liệu bóng đá (1,551 trận, 38,728 cú sút, 4,093 bàn, 2.64
bàn mỗi trận) nằm phía dưới, rồi đến bảng độ phủ với các từ `full`, `single_club`.

Tôi nghĩ: trông như trang báo cáo của một mô hình, không phải web thống kê bóng đá. Không có câu nào nói web này để
làm gì, cũng không có nút nào mời bấm tiếp.

### Bảy việc

Số lần bấm không gồm lúc gõ chữ.

| # | Việc | Bấm | Xong? | Kết quả | Vướng ở đâu |
|---|---|---|---|---|---|
| 1 | Jamie Vardy, Premier League 2015/16 | 4, gõ tên, Enter | Xong | 24 bàn (19 không tính penalty), xG 21.69, npxG 16.45 | Trang mở ra ở La Liga với một thủ môn của Getafe, mọi số bằng 0. Gõ "Vardy" còn ra Zabaleta và Ivo Pinto |
| 2 | Cầu thủ chỉ nhớ câu lạc bộ | 2, gõ "Leicester" | Xong, nhờ đoán | Ra Riyad Mahrez: 17 bàn, xG 12.22 | Không có gì báo rằng gõ tên câu lạc bộ được. Danh sách không theo thứ tự nào tôi nhận ra, không có vị trí, lẫn Kelechi Iheanacho của Man City |
| 3 | Leicester thắng, hòa, thua; so bàn với xG | 4, gõ tên, Enter | Xong | 23 – 12 – 3, 81 điểm. 67 bàn từ cú sút, xG 65.81, tức nhiều hơn 1.19 | Phải chọn lại Premier League dù vừa chọn ở trang trước. Hàng phòng ngự ghi −12.55 kèm "dương là xấu": phủ định hai lần, tôi phải dừng lại nghĩ |
| 4 | Đội có hạng tốt hơn nhiều so với hạng xG | 5 | Xong | Stoke hạng 9, hạng xG 16 (+7). Man Utd 5 và 9 (+4). Leicester 1 và 4 (+3). Ngược lại, Bournemouth 16 và 11 (−5) | Phải bấm tiêu đề cột hai lần, và đọc chú thích dưới bảng mới biết dấu cộng nghĩa là gì |
| 5 | Sunderland – Leicester 2016-04-10, cơ hội lớn nhất | khoảng 7, gõ 2 lần | Xong, chậm | Vardy phút 94:42, bàn thắng, xG 0.32. Sát sau là Wes Morgan phút 14:07, xG 0.31 | Gõ "Leicester Sunderland" chỉ ra trận lượt đi 2015-08-08. Phải gõ ngày. xG của StatsBomb cho cú sút của Vardy là 1.00 nhưng cột đó khuất bên phải, và không có lời giải thích vì sao lệch |
| 6 | So bàn mỗi trận giữa hai giải | 0, cuộn tới cuối trang | Xong | La Liga 2.74, Premier League 2.70, Serie A 2.58, Ligue 1 2.52 | Bảng so sánh nằm cuối cùng của League Analysis. Không có gì báo trước là có nó |
| 7 | Model Evaluation và Data Quality | 2 | Hiểu một phần nhỏ | Hiểu cột "Tốt hơn / Kém hơn" và việc so với StatsBomb | Không hiểu Log loss, Brier, ROC-AUC, reliability, "góc sút (radian)". Data Quality hoàn toàn là nội dung cho người làm dữ liệu |

Cả bảy trang đều đã mở ở Light và Dark, ở bề ngang 1440 px và khoảng 390 px (điện thoại: xem mục 9).

## 3. Lỗi chức năng

Tách khỏi góp ý thiết kế. Không trang nào bị sập và tôi không tìm thấy con số nào sai.

| Mã | Cách làm lại | Tôi thấy | Đáng lẽ | Mức |
|---|---|---|---|---|
| LỖI-01 | Mở trang bất kỳ ở bề ngang 390 px. Hoặc trên máy tính, thu thanh bên lại | Logo StatsBomb và dòng "Data: StatsBomb Open Data" biến mất, vì chúng chỉ nằm trong thanh bên | Hiện ở mọi trang, mọi bề ngang. Ví dụ đặt thêm ở chân trang của phần nội dung | Cao |
| LỖI-02 | Player Analysis → Premier League → gõ `Ozil`. Rồi gõ `Aguero` | "Ozil" ra Kozák, Galloway, Okazaki, không có Mesut Özil. "Aguero" không ra Sergio Agüero. Gõ có dấu thì ra | Không dấu và có dấu cho cùng kết quả | Cao |
| LỖI-03 | Player Analysis → chọn Premier League → mở Club Analysis, League Analysis, Match Explorer. Hoặc tải lại trang | Trang nào cũng quay về La Liga. Lựa chọn không nằm trong địa chỉ, nên gửi link cho người khác thì họ thấy trang mặc định | Giải đã chọn được giữ khi đổi trang. Địa chỉ chứa giải, đội, cầu thủ, trận | Cao |
| LỖI-04 | Match Explorer → Premier League → gõ `Leicester Sunderland` | Chỉ ra trận 2015-08-08 (4–2). Trận 2016-04-10 trên sân Sunderland không hiện | Hiện cả hai trận, không phụ thuộc thứ tự tên đội | Vừa |
| LỖI-05 | Máy đang ở nền sáng. Menu ⋮ → chọn Dark → sang trang khác bằng thanh bên → tải lại trang | Trở về nền sáng. Lựa chọn được trình duyệt lưu riêng theo từng trang | Giữ Dark ở mọi trang. Tôi nghĩ đây là cách Streamlit hoạt động, builder cần xác nhận có sửa được không | Vừa |
| LỖI-06 | Player Analysis với cầu thủ không sút lần nào. Club Analysis → "Bảng từng trận", bốn dòng đầu cột "Hiệu số xG, 5 trận" | Hiện chữ `None` | Hiện "–" | Vừa |
| LỖI-07 | League Analysis ở 1440 px. Match Explorer → bảng cú sút | Tên bị cắt: "Tottenham Hotspu", "West Bromwich Al", "RC Deportivo La C", "Sunderla". Cột cuối của bảng so sánh giải và cột "xG (StatsBomb)" khuất bên phải | Tên đọc được trọn vẹn hoặc dùng tên ngắn. Cột quan trọng không khuất | Vừa |
| LỖI-08 | Mở web như khách bình thường | Nút "Deploy" ở góc phải. Có lần hiện hộp của Streamlit mời "Enable skills", che góc trên bên phải | Khách không thấy công cụ dành cho người viết web | Vừa |
| LỖI-09 | Mở shot map ở 1440 px rồi ở 390 px | Màn hình rộng: sân dừng ở vạch giữa. Màn hình hẹp: vẽ cả vòng tròn giữa sân và phần bên kia vạch | Cùng một khung sân ở mọi bề ngang | Thấp |
| LỖI-10 | Mở Model Evaluation, đọc chú thích đầu trang | Chú thích bảo "xem trang Model Evaluation" trong khi đang ở trang đó | Bỏ câu này ở chính trang đó | Thấp |

**Số liệu đã đối chiếu.** Các dòng tôi xem trong bảng Premier League 2015/16 khớp với Flashscore, ESPN và trang
chính thức của Premier League (ví dụ Leicester 23-12-3, 68:36, 81 điểm; Arsenal 71; Tottenham 70). Vardy 36 trận,
24 bàn khớp với Flashscore.

## 4. Các trang lớn làm thế nào

Tất cả xem ngày 2026-12-25. Cookie: chọn từ chối ở các trang có hỏi.

### 4.1. Trang nào xem được

| Trang | Kết quả |
|---|---|
| Flashscore | Xem được: bảng xếp hạng, đội, cầu thủ, trận, tìm kiếm, bản điện thoại |
| Premier League (trang chính thức) | Xem được: bảng xếp hạng, đội, cầu thủ, trận, trang thống kê, bản điện thoại |
| ESPN | Chỉ xem bảng xếp hạng 2015/16 |
| xGscore | Chỉ xem danh sách trận có xG. Trang có link cá cược, tôi không bấm |
| FotMob | Chỉ trang chủ (ô tìm kiếm trên đầu, danh sách trận theo ngày). Trang bên trong đòi xác minh là người |
| Opta Analyst | Không vào được: Cloudflare chặn (403) |
| FBref | Không vào được: Cloudflare chặn (403) |
| Understat | Không vào được: trang báo "We will come back soon" |
| Sofascore | Không vào được: từ chối kết nối |
| FootyStats | Không vào được: Cloudflare chặn (403) |

Tôi không tìm cách vượt trang nào. ESPN, Premier League và xGscore là các trang tôi xem thay. Hệ quả: hai trang gần
GoalLens nhất về xG (Understat, FBref) **không có trong so sánh này**, và **tôi không thấy shot map nào** ở các trang
mở được.

### 4.2. So sánh theo màn hình

| Màn hình | Flashscore | Premier League | Trang khác | GoalLens hiện nay |
|---|---|---|---|---|
| **Bảng xếp hạng** | Cột `# TEAM MP W D L G GD PTS FORM`. PTS in đậm. FORM là năm ô vuông có chữ: W xanh lá, D vàng cam, L đỏ. Số hạng nằm trong ô màu cho suất cúp châu Âu. Chữ 13 px. Tên ngắn: "Manchester Utd" | Cột `Pos Team Pl W D L GF GA GD Pts Form`. Vạch màu bên trái cho suất châu Âu. FORM là chấm tròn. Bộ lọc là ba nút nhỏ trên một hàng | ESPN: `GP W D L F A GD P`, GD xanh khi dương, đỏ khi âm, có dấu +/− | 13 cột, chỉ một màu chữ, không có form, không có vạch suất châu Âu |
| **Trang đội** | Tên và sân ở đầu, rồi các tab Summary, Results, Fixtures, Standings, Squad | Ba số lớn: Games Played, Goals, Goals Conceded. Dưới là các nhóm Attack, Defence, Possession, mỗi dòng một nhãn và một số. xG đứng ngay dưới Goals | – | Bốn số, không có hạng, rồi bảng có cột "Cách đọc" |
| **Trang cầu thủ** | Tên, vị trí, câu lạc bộ. Các trận gần đây có ô W/D/L. Bảng sự nghiệp theo mùa | Ba số lớn: Appearances, Goals, Assists. Dưới là các nhóm. Attack: Goals, xG, xA, … Penalties (Scored) | – | Tám số cùng cỡ, hai hàng, rồi hai đến ba dòng chú thích |
| **Trang trận** | Tỉ số lớn ở giữa, đội hai bên. Mỗi chỉ số có nhãn ở giữa, số hai bên và hai thanh đối nhau, bên hơn tô đỏ. "Expected goals (xG)" là **chỉ số đầu tiên**, có nút ⓘ | Tỉ số lớn, người ghi bàn và phút ngay dưới. xG đứng ngay sau Possession. Vạch màu ở phía đội hơn | xGscore: tỉ số trong ô màu, xG chữ nhỏ ngay dưới từng số bàn | Bảng hai dòng. Không có tỉ số lớn, không có người ghi bàn |
| **Tìm cầu thủ, đội** | Tìm kiếm ở mọi trang. Gõ "Aguero" không dấu vẫn ra. Câu lạc bộ ghi dưới tên | Ô tìm kiếm **và** bộ lọc Season → Clubs → Positions → Reset. Danh sách bấm được | FotMob: ô tìm kiếm trên đầu trang chủ | Một danh sách dài mỗi trang, phân biệt dấu |
| **Từ bảng sang trang khác** | Bấm tên đội là mở trang đội | Bấm tên cầu thủ, tên đội trong bảng | – | Không có |
| **Màu** | Nền xám nhạt, thẻ trắng, đầu trang xanh đen, nhấn đỏ | Nền gần trắng, thẻ trắng bo góc, chữ tím đậm, dải tiêu đề tím sang xanh | ESPN: dòng xen kẽ nền xám nhạt | Trắng hoặc đen, một màu xanh dương cho mọi biểu đồ |
| **Điện thoại (390 px)** | Hạng và tên đội đứng yên khi cuộn ngang. Có nút đổi giữa bảng gọn và bảng đủ | Bảng có ba chế độ **Short / Full / Form**. Short chỉ còn `Pos Team Pl W GD Pts`, vừa đúng màn hình. Ba số lớn vẫn nằm trên một hàng | – | Thấy Hạng, CLB, Trận, Thắng, Hòa, Thua. Điểm khuất bên phải |

**URL đã xem**

- Flashscore: [bảng 2015/16](https://www.flashscore.com/football/england/premier-league-2015-2016/standings/),
  [đội](https://www.flashscore.com/team/leicester/KrrdAMyI/),
  [cầu thủ](https://www.flashscore.com/player/vardy-jamie/fP3OohgD/),
  [trận](https://www.flashscore.com/match/football/arsenal-hA1Zm19f/manchester-united-ppjDR086/summary/stats/?mid=byL7b0nn)
- Premier League: [bảng 2015/16](https://www.premierleague.com/en/tables/premier-league/2015-16/matchweek-38),
  [danh sách cầu thủ](https://www.premierleague.com/en/players),
  [cầu thủ](https://www.premierleague.com/en/players/223094/erling-haaland/stats),
  [đội](https://www.premierleague.com/en/clubs/3/arsenal/stats),
  [trận](https://www.premierleague.com/en/match/2645350/leeds-united-vs-fulham/stats),
  [Stats Centre](https://www.premierleague.com/en/stats),
  [đội ghi nhiều bàn nhất 2015/16](https://www.premierleague.com/en/stats/top/clubs/goals/2015-16)
- ESPN: [bảng 2015/16](https://www.espn.com/soccer/standings/_/league/ENG.1/season/2015)
- xGscore: [xG Premier League](https://xgscore.io/xg-statistics/epl)

### 4.3. Đối chiếu với ba ý của chủ dự án

**Ý 1. Chữ nhiều, nên lọc theo tầng, "không penalty" thành "Non-penalty". Đồng ý, thêm một điều kiện.**
Trang Premier League cho lọc Season → Clubs → Positions nhưng vẫn giữ ô tìm kiếm. Tôi nghĩ GoalLens cũng nên có cả
hai: lọc theo tầng cho người chỉ nhớ câu lạc bộ (việc 2), gõ tên cho người đã biết (việc 1). Tầng câu lạc bộ cần có
lựa chọn "All clubs". "Non-penalty" ngắn và đúng nghĩa hơn; tôi không thấy trang nào mở được dùng từ này.

**Ý 2. Dùng từ của giới bóng đá. Đồng ý hoàn toàn.**
Flashscore, ESPN và Premier League đều dùng W, D, L, GD. Riêng điểm thì mỗi nơi một kiểu: PTS, P, Pts. Tôi chọn
**Pts** vì "P" dễ nhầm với "played". Bảng đầy đủ ở mục 6.

**Ý 3. Đơn điệu, chủ yếu là chữ. Đồng ý, nhưng thiếu màu không phải nguyên nhân chính.**
Trang Premier League cũng gần như chỉ có trắng và một màu chữ, mà vẫn dễ đọc, vì có ba số lớn trên cùng và phần còn
lại chia nhóm. GoalLens cho tám số cùng cỡ. Tôi nghĩ nên sửa **thứ bậc** trước, thêm màu sau. Hướng cụ thể ở mục 7.

**Ngôn ngữ: nên để toàn bộ tiếng Anh.** Tôi nghĩ vậy vì:

- Web dùng để ứng tuyển ở cả Việt Nam và châu Âu. Nhà tuyển dụng châu Âu không đọc được tiếng Việt; người làm kỹ
  thuật ở Việt Nam đọc được tiếng Anh.
- Các thuật ngữ vốn là tiếng Anh. Nhãn ngắn hơn hẳn, nên giảm được cột bị cắt (LỖI-07).
- README và code đã là tiếng Anh, web sẽ đồng bộ.

Cái mất là người hâm mộ Việt Nam đọc chú thích khó hơn. Bù lại bằng câu ngắn và tooltip dễ hiểu. Tôi không đề xuất nút
đổi ngôn ngữ: phải nuôi hai bộ chữ, lợi ích nhỏ. Đây là quyết định của chủ dự án.

## 5. Góp ý từng trang

### Mọi trang

| Mã | Vấn đề | Đề xuất | Tham khảo | Mức |
|---|---|---|---|---|
| UI-01 | Mỗi trang chọn giải riêng, ô chọn dài hết bề ngang và xếp chồng | Bộ lọc là một hàng nút nhỏ: League, Club, Player. Giải dùng chung cho mọi trang | Premier League, ESPN | Cao |
| UI-02 | Không tên nào trong bảng bấm được | Bấm tên đội mở Club Analysis, tên cầu thủ mở Player Analysis, trận mở Match Explorer, đúng giải và đúng mục | Flashscore, Premier League | Cao |
| UI-03 | Ba kiểu chữ lẫn nhau: tên trang tiếng Anh, nhãn tiếng Việt, giá trị "Off T", "Open Play" tiếng Anh | Toàn bộ tiếng Anh theo mục 6 | Mục 4.3 | Cao |
| UI-04 | "xG (mô hình logreg-7a06c100e7bb)" lặp lại trong nhãn số, tiêu đề cột và chú thích, làm cột rất rộng | Nhãn chỉ ghi "xG". Mỗi trang có xG đặt một thẻ nhỏ cố định gần tiêu đề: `xG model: GoalLens · logreg-7a06c100e7bb`, bấm vào sang Model Evaluation. Cột của StatsBomb vẫn ghi rõ "xG (StatsBomb)" | Premier League chỉ ghi "xG" | Cao |
| UI-07 | Chú thích 14 px, mờ 60%. Tương phản ở Light là 3.89:1, dưới mức 4.5:1 của WCAG AA. Ở Dark là 6.05:1, đạt | Dùng màu chữ phụ ở mục 7, không làm mờ | WCAG AA | Cao |
| UI-09 | Mỗi trang có hai đến bốn đoạn cảnh báo, đoạn dài nhất khoảng ba dòng ở 1440 px | Rút mỗi cảnh báo còn một câu, phần dài vào tooltip hoặc mục mở rộng. Bản rút gọn ở mục 6.3 | Flashscore đặt ⓘ cạnh nhãn xG | Vừa |
| UI-22 | Khoảng 100 px trống phía trên tiêu đề, tiêu đề 44 px | Giảm khoảng trống, tiêu đề 28–32 px để số liệu lên cao hơn | Premier League | Vừa |

### Overview

| Mã | Vấn đề | Đề xuất | Tham khảo | Mức |
|---|---|---|---|---|
| UI-05 | Không có câu nào nói web này là gì | Một câu dưới tiêu đề, ví dụ: "Shots, goals and expected goals (xG) for the 2015/16 season in Europe's top leagues." | Tôi nghĩ | Cao |
| UI-06 | Ba số đầu tiên là chất lượng mô hình | Đưa bóng đá lên trước: trận, cú sút, bàn thắng. Log loss, Brier, ROC-AUC về Model Evaluation, ở đây chỉ còn một dòng dẫn sang | Tôi nghĩ | Cao |
| UI-11 | Không có đường đi tiếp | Bốn thẻ bảng xếp hạng ngắn, mỗi thẻ năm dòng, bấm được: Top scorers, Highest xG, Best xGD, Biggest wins | Stats Centre của Premier League | Vừa |
| UI-12 | `full`, `single_club`, `sparse`, "Build gần nhất" lộ ra cho người hâm mộ | Đổi thành "Full season" và "One club only (Leverkusen)". Phần độ mới chuyển sang Data Quality, ở đây chỉ một dòng "Data updated: …" | Tôi nghĩ | Vừa |

### Player Analysis

| Mã | Vấn đề | Đề xuất | Tham khảo | Mức |
|---|---|---|---|---|
| UI-10 | Mặc định là một thủ môn không có cú sút nào. Danh sách không có vị trí và không theo thứ tự rõ ràng | Lọc League → Club → Player. Mặc định là cầu thủ ghi nhiều bàn nhất của giải. Danh sách xếp theo số bàn hoặc theo chữ cái, và nói rõ là theo cách nào | Premier League | Cao |
| UI-13 | Tám số cùng cỡ | Ba số lớn: Goals, xG, G − xG (non-penalty). Số trận, số phút, số cú sút thành một dòng nhỏ. Còn lại chia nhóm | Premier League | Cao |
| UI-14 | Bàn − xG có penalty và không penalty nằm cạnh nhau, không rõ nên tin số nào | Ưu tiên bản non-penalty. Trang Model Evaluation cho thấy mỗi penalty được tính 0.873 xG, trong khi 91 quả ở Premier League chỉ thành 74 bàn (tổng 79.4 xG), nên bản có penalty bị lệch | Số liệu của chính GoalLens | Vừa |
| UI-15 | Shot map chiếm khoảng 45% bề ngang, bên phải trống, không có bộ lọc | Đặt per 90 hoặc danh sách cơ hội lớn nhất cạnh shot map. Thêm lọc Goals / All và Open play / Set piece / Penalty | Tôi nghĩ | Vừa |
| UI-17 | Bảng cú sút lặp cột Đội, Cầu thủ nhưng không có đối thủ | Bỏ hai cột lặp, thêm Opponent, bấm sang trận | Tôi nghĩ | Vừa |
| UI-18 | Tên khai sinh rất dài: "Lionel Andrés Messi Cuccittini", "Sergio Leonel Agüero del Castillo" | Dùng tên thường gọi nếu dữ liệu StatsBomb có sẵn. Tìm được bằng cả hai tên | Flashscore: "Vardy Jamie" | Vừa |
| UI-19 | Không biết 0.65 bàn mỗi 90 phút là cao hay thấp | Thêm thứ hạng trong giải ("2nd in league"), chỉ tính người đá đủ số phút tối thiểu và ghi rõ ngưỡng đó | Tôi nghĩ | Thấp |

### Club Analysis

| Mã | Vấn đề | Đề xuất | Tham khảo | Mức |
|---|---|---|---|---|
| UI-16 | Không thấy hạng của đội. Bảng từng trận nằm trong mục mở rộng, sân nhà là ô tick, không có W/D/L và tỉ số gộp | Đầu trang: hạng, Pts, W – D – L, GF – GA, xGD. Bảng trận có H/A, ô W/D/L có màu và chữ, tỉ số, xG – xGA, bấm được | Flashscore | Cao |
| UI-23 | "Cách đọc: dương là xấu" ở hàng phòng ngự | Viết thành câu có nghĩa: "Conceded 12.6 fewer than expected". Bỏ cột "Cách đọc" | Tôi nghĩ | Cao |
| UI-24 | Hai shot map cả mùa quá dày (khoảng 525 chấm) | Mặc định chỉ hiện bàn thắng, có nút bật tất cả | Tôi nghĩ | Vừa |
| UI-25 | "Mẫu nhỏ" là cột ô tick trống, trông như bấm được | Chỉ hiện nhãn "Small sample" ở dòng cần cảnh báo | Tôi nghĩ | Vừa |

### League Analysis

| Mã | Vấn đề | Đề xuất | Tham khảo | Mức |
|---|---|---|---|---|
| UI-20 | Bảng 13 cột không màu, không điểm nhấn. Dấu của "Chênh hạng" phải đọc chú thích | Theo thứ tự `Pos Team Pl W D L GF GA GD Pts Form`, rồi nhóm xG riêng: `xGD, xG rank, vs xG`. Pts in đậm. Cột cuối viết ▲7 hoặc ▼5 | Premier League, ESPN | Cao |
| UI-26 | So sánh các giải nằm cuối trang | Chia tab: Table, xG analysis, Compare leagues. Trong tab cuối, đánh dấu giá trị cao nhất mỗi cột. **Vẫn không có xG** | Flashscore đánh dấu giá trị tốt nhất mỗi cột | Vừa |
| UI-27 | Biểu đồ phân tán: tên đội đè lên nhau, nặng nhất ở Ligue 1 và trên điện thoại | Chỉ ghi tên các đội ở rìa, đội còn lại xem bằng tooltip, hoặc dùng mã ba chữ | Tôi nghĩ | Vừa |
| UI-28 | Hai biểu đồ cột cùng màu xanh, một cái "dương là tốt", một cái "dương là xấu" | Tiêu đề nói thẳng: "Scored more / fewer than xG", "Conceded more / fewer than xGA". Hai phía của mốc 0 hai màu | ESPN tô màu theo dấu | Vừa |
| UI-29 | Ở La Liga và Ligue 1, tổng bàn cao hơn tổng xG rõ rệt (2.74 so với 2.39, 2.52 so với 2.12 mỗi trận), nên phần lớn đội trông như ghi vượt xG | Ghi một dòng: mức chênh trung bình của giải, để so đội với mức đó | Tôi nghĩ | Vừa |

### Match Explorer

| Mã | Vấn đề | Đề xuất | Tham khảo | Mức |
|---|---|---|---|---|
| UI-08 | Không có tỉ số lớn, không có người ghi bàn, xG nằm trong một bảng hai dòng | Đầu trang: tên đội, tỉ số lớn, người ghi bàn và phút. Dưới là thanh đối nhau cho xG, npxG, Shots | Flashscore, Premier League | Cao |
| UI-30 | Phải gõ hoặc cuộn trong danh sách cả mùa để tìm một trận | Lọc League → Club → Match, danh sách ghi ngày, đối thủ, tỉ số | Premier League lọc theo vòng và câu lạc bộ | Cao |
| UI-31 | xG của GoalLens 0.32, của StatsBomb 1.00 cho cùng một cú sút, không có lời giải thích | Đặt hai cột cạnh nhau, tooltip nói mô hình GoalLens không biết vị trí thủ môn và hậu vệ | Chú thích sẵn có ở Model Evaluation | Vừa |
| UI-32 | "Tình huống cố định" đi cùng "Open Play" trên một dòng, trông như mâu thuẫn. Không lọc được theo tình huống cố định | Gộp còn một cột, bốn giá trị: Open play, Set piece, Direct free kick, Penalty | Tôi nghĩ | Vừa |
| UI-33 | Phải tự sắp xếp bảng mới thấy cơ hội lớn nhất | Khối "Biggest chances": ba cú sút xG cao nhất. Bảng đầy đủ ở dưới | Tôi nghĩ | Thấp |

### Model Evaluation và Data Quality

| Mã | Vấn đề | Đề xuất | Tham khảo | Mức |
|---|---|---|---|---|
| UI-34 | Model Evaluation mở đầu bằng cảnh báo dài và bảng số | Ba câu kết luận trên cùng: tốt hơn cách đoán theo tỉ lệ trung bình, kém hơn StatsBomb, mới đo trên 57 trận Premier League. Phần kỹ thuật giữ nguyên bên dưới | Tôi nghĩ | Vừa |
| UI-35 | Data Quality không trả lời câu "dữ liệu có ổn không". Có 2 `warn` nhưng không nói là gì | Một dòng trạng thái trên cùng: "Data OK: 219 checks passed, 2 warnings", kèm hai cảnh báo viết bằng lời | Tôi nghĩ | Vừa |
| UI-36 | Hai trang này đứng ngang hàng với các trang bóng đá | Tách menu thành hai nhóm: "Football" và "About the data" | Tôi nghĩ | Vừa |

### Điện thoại (390 px)

| Mã | Vấn đề | Đề xuất | Tham khảo | Mức |
|---|---|---|---|---|
| UI-21 | Bảng xếp hạng chỉ thấy tới cột Thua, Points khuất | Bảng gọn `Pos Team Pl W GD Pts`, và nút sang bảng đủ | Premier League: Short / Full / Form | Cao |
| UI-37 | Mỗi số chiếm một hàng, để trống phần lớn bề ngang. League Analysis dài 4,571 px | Ba số trên một hàng | Premier League | Vừa |
| UI-38 | Nút công cụ của bảng đè lên tiêu đề mục | Chừa chỗ hoặc ẩn trên màn hình hẹp | Tôi nghĩ | Thấp |

## 6. Bảng thuật ngữ

Cột *Ai dùng* chỉ ghi trang tôi đã thấy: **FS** Flashscore, **PL** Premier League, **ESPN**, **xGS** xGscore. Dấu "–"
nghĩa là không thấy ở trang nào mở được, nhãn là đề xuất của tôi. Riêng **npxG, xGA, xGD và per 90** tôi biết là từ
quen dùng, nhưng không xác nhận được hôm nay vì Understat và FBref không vào được.

### 6.1. Nhãn chung và trang bóng đá

| Nhãn hiện tại | Đề xuất | Ai dùng |
|---|---|---|
| Overview, Match Explorer, Player / Club / League Analysis, Model Evaluation, Data Quality | Home, Matches, Players, Clubs, Leagues, xG model, Data quality | PL dùng Matches, Table, Clubs |
| Mùa giải; Giải; Mùa | League (kèm 2015/16); League; Season | PL, ESPN |
| Câu lạc bộ; Đội; Cả hai đội | Club; Team; Both teams | FS, PL (Team, Clubs) |
| Cầu thủ | Player | FS, PL |
| Trận (chọn trận) | Match | FS, PL |
| Trận (số trận của đội) | Pl | PL. FS: MP, ESPN: GP |
| Trận (đá chính) | Apps (starts) | PL: Appearances |
| Số phút | Minutes | PL: Minutes Played |
| Ngày; Phút; Đối thủ | Date; Min; Opponent | – |
| Hạng | Pos | PL. FS: # |
| Thắng; Hòa; Thua | W; D; L | FS, PL, ESPN |
| Thắng – hòa – thua | W – D – L | FS, PL, ESPN |
| Điểm; Điểm tích lũy | Pts; Cumulative pts | PL, FS (PTS) |
| Bàn thắng (cầu thủ, trận) | Goals | FS, PL |
| Bàn thắng; Bàn thua (bảng xếp hạng) | GF; GA | PL. ESPN: F, A |
| Bàn thắng – bàn thua | GF – GA | PL |
| Hiệu số | GD | FS, PL, ESPN |
| Trong đó phản lưới; Phản lưới | Own goals | PL |
| Sân nhà; Sân nhà và sân khách | H / A; Home & away | PL: Home & Away. FS: Home, Away |
| Cú sút | Shots | PL, FS (Total shots) |
| Danh sách cú sút (n) | All shots (n) | – |
| xG (mô hình logreg-…) | xG, kèm thẻ nguồn ở đầu trang | FS, PL, xGS |
| xG (StatsBomb) | xG (StatsBomb), giữ nguyên | – |
| npxG | npxG, tooltip "xG without penalties" | – |
| Bàn (không tính penalty) | Goals (non-penalty) | – |
| Bàn − xG; Bàn − xG, không penalty | G − xG; Non-penalty G − xG | – |
| xG đối thủ | xGA | – |
| Hiệu số xG; Hiệu số xG mỗi trận | xGD; xGD per match | – |
| Hiệu số xG, 5 trận; Xu hướng: hiệu số xG trung bình 5 trận; Trận thứ | xGD, 5-match average; xGD trend (5-match average); Match no. | – |
| Per 90 phút; Cú sút/90; Bàn/90; Bàn không penalty/90; xG/90; npxG/90 | Per 90; Shots; Goals; Non-penalty goals; xG; npxG (tiêu đề nhóm đã ghi per 90) | – |
| xG mỗi cú sút | xG per shot | – |
| Cú sút cho \<CLB\> | Shots for \<club\> | – |
| Kết quả; Không thành bàn | Result; No goal | – |
| Goal; Saved; Off T; Blocked; Wayward | Goal; Saved; Off target; Blocked; Off target | FS, PL: Shots off target, Blocked shots |
| Tình huống: Bóng sống; Tình huống cố định; Penalty | Situation: Open play; Set piece; Penalty | PL: Penalties, Free Kicks |
| Loại cú sút: Open Play; Free Kick; Penalty; Tất cả | Gộp vào Situation, thêm Direct free kick; All | PL: Free Kicks |
| Tọa độ hợp lệ | Ẩn khỏi người dùng, chỉ ghi chú khi không hợp lệ | – |
| Tấn công; Phòng ngự (đối thủ sút); Tấn công và phòng ngự | Attack; Defence; Attack & defence | PL: Attack, Defence |
| Bàn từ cú sút | Goals from shots, tooltip "own goals excluded" | – |
| Cách đọc (dương là tốt / xấu) | Bỏ, thay bằng câu "Scored 1.2 more than expected" | – |
| Bảng từng trận | Results | FS |
| Shot map cả mùa; Đối thủ sút | Season shot map; Shots conceded | – |
| Cầu thủ sút nhiều nhất | Most shots | – |
| Mẫu nhỏ | Small sample | – |
| Bàn mỗi trận; Cú sút mỗi trận; xG … mỗi trận | Goals per match; Shots per match; xG per match | – |
| Tỉ lệ chuyển hóa; Chuyển hóa (%) | Shot conversion | – |
| % thắng nhà – hòa – thắng khách; Thắng nhà (%); Hòa (%); Thắng khách (%) | Home win – draw – away win; Home win %; Draw %; Away win % | – |
| Lợi thế sân nhà (điểm/trận) | Home advantage (pts per match) | – |
| Cách biệt nhất – bét | Gap, first to last | – |
| Bảng xếp hạng và thứ hạng theo hiệu số xG | Table | PL: Table. FS: Standings |
| Hạng xG; Chênh hạng | xG rank; vs xG (▲ cao hơn hạng xG) | – |
| Tấn công và phòng ngự theo xG; xG tạo ra | xG for and against; xG | – |
| Bàn thực tế so với xG; Bàn ghi được − xG; Bàn thủng lưới − xG đối thủ | Goals vs xG; G − xG; GA − xGA | – |
| Bảng số liệu của các biểu đồ | Chart data | – |
| So sánh các giải; Bàn | Compare leagues; Goals | – |

### 6.2. Trang chủ, Model Evaluation, Data Quality

Các từ ở đây dành cho người làm kỹ thuật, nên cột *Ai dùng* không áp dụng.

| Nhãn hiện tại | Đề xuất |
|---|---|
| Nguồn xG đang dùng; Mô hình đang active | xG model in use |
| đo trên tập test; Kết quả trên tập test | Test-set results |
| Log loss; Brier; ROC-AUC | Giữ, thêm tooltip một câu: "Lower is better" hoặc "Higher is better; 0.5 is guessing" |
| Trận; Sự kiện; Cú sút; Bàn thắng | Matches; Events; Shots; Goals |
| Độ phủ dữ liệu; Độ phủ | Data coverage; Coverage |
| `full`; `single_club`; `sparse` | Full season; One club only; A few matches |
| Trận đã nạp; Trận dự kiến; Trận thiếu | Loaded; Expected; Missing |
| Độ mới; Lần load thành công gần nhất; Build gần nhất; Thành công | Data freshness; Last load; Last build; Success |
| Mô hình; Dự đoán; So với; Metric | Model; Prediction; Compared with; Metric |
| CI 95% | 95% CI |
| xG trung bình | Average xG |
| Mô hình trừ dự đoán kia | Difference |
| Tốt hơn / Kém hơn | Better / Worse |
| Xác suất có đúng không (reliability); Tỉ lệ thành bàn thật | Are the probabilities right? (calibration); Actual goal rate |
| Xếp hạng cú sút (ROC) | Ranking shots (ROC curve) |
| Mô hình sai ở đâu; Chia theo; Nhóm; Bàn thật; xG mô hình; Ghi chú | Where the model is wrong; Split by; Group; Actual goals; Model xG; Note |
| góc sút (radian) | Shot angle, đổi sang độ |
| Mô hình được huấn luyện thế nào | How the model was trained |
| Các lần load gần nhất; Bắt đầu; Kết thúc; Trạng thái; Nguồn chạy | Recent loads; Started; Finished; Status; Triggered by |
| Commit của StatsBomb; Run | StatsBomb commit; Run ID |
| Kết quả build gần nhất của mỗi bước; Bước; Loại; Tên; Model | Latest build results; Step; Type; Name; Model |
| Chỉ hiện warn, fail, error và skipped | Show problems only |
| Số dòng vi phạm; Thông báo | Failing rows; Message |
| Bản ghi bị loại khi nạp | Rejected records |
| Thay đổi cấu trúc JSON (schema drift); Loại file; Khóa; Thay đổi; Số file; Gần nhất | Schema changes; File type; Key; Change; Files; Last seen |
| Số dòng và dòng bị gắn cờ | Row counts and flagged rows |
| Cú sút ngoài sân; Sự kiện ngoài sân; Cú sút luân lưu | Shots off the pitch; Events off the pitch; Shootout shots |

"Shots off the pitch" nghĩa là tọa độ nằm ngoài sân. Tránh "off target" để không nhầm.

### 6.3. Cảnh báo: rút ngắn, không bỏ

| Cảnh báo | Bản ngắn, luôn hiện | Phần dài, trong tooltip | Đặt ở đâu |
|---|---|---|---|
| Bàn − xG không chứng minh tài dứt điểm | "G − xG over one season is mostly luck. It does not prove finishing skill." | "It also includes goalkeeping." | Ngay dưới số G − xG |
| Mô hình chưa được đo ở bốn giải khác | "xG not validated for this league." | "The model has not seen any match from this league, and its quality here has not been measured." | Cạnh thẻ nguồn xG |
| Premier League: mô hình đã học khoảng 70% số trận | "Includes matches the model was trained on." | "Total xG close to total goals is not proof of a good model. See xG model for results on unseen matches." | Cạnh thẻ nguồn xG |
| Ligue 1 thiếu ba trận | "3 matches missing: totals and table may differ from official ones." | Danh sách ba trận: Bastia 1–2 Gazélec Ajaccio; Saint-Étienne 0–2 PSG; Troyes 2–4 Bordeaux | Trên bảng xếp hạng, vẫn màu vàng |
| Mẫu nhỏ | Nhãn "Small sample" | Ngưỡng đang dùng | Ngay tại dòng |
| So sánh giải không có xG | "No xG here: the model is not validated for every league." | – | Dưới bảng so sánh |
| Per 90 thấp hơn trang khác | "Per 90 uses real time played, including stoppage time." | "About 7% lower than sites that count 90 minutes per match." | Tiêu đề Per 90 |
| Phản lưới không có xG | "Own goals excluded." | "Own goals have no xG." | Cạnh "Goals from shots" |
| Bundesliga chỉ có một câu lạc bộ | "Bundesliga: Leverkusen matches only, no league table." | "34 matches loaded." | Danh sách giải |

## 7. Hướng thiết kế

Toàn bộ mục này là ý kiến của tôi. Tương phản do tôi tính theo công thức WCAG.

### 7.1. Màu

| Vai trò | Light | Tương phản trên nền / thẻ | Dark | Tương phản trên nền / thẻ |
|---|---|---|---|---|
| Nền trang | `#FFFFFF` | – | `#171614` (giữ) | – |
| Nền thẻ, dòng xen kẽ | `#F4F6F5` | – | `#21201D` (giữ) | – |
| Chữ chính | `#1B1F1D` | 16.7 / 15.4 | `#EDEBE8` (giữ) | 15.2 / 13.7 |
| Chữ phụ, chú thích | `#59615D` | 6.4 / 5.9 | `#B5B1AB` | 8.5 / 7.6 |
| Nhấn: tab, nút, **bàn thắng** | `#0B6E4F` | 6.3 / 5.8 | `#4FD1A1` | 9.4 / 8.5 |
| **xG** (luôn màu này) | `#1D5FBF` | 6.1 / 5.6 | `#85B8F8` | 8.8 / 7.9 |
| Tốt: W, GD dương | `#15803D` | 5.0 / 4.6 | `#5FD38D` | 9.6 / 8.7 |
| Xấu: L, GD âm | `#B42318` | 6.6 / 6.1 | `#FF8F85` | 8.2 / 7.4 |
| Vượt xG, cảnh báo | `#8A5300` | 6.3 / 5.8 | `#F2B84B` | 10.1 / 9.1 |
| Cú sút không vào (viền rỗng, không dùng cho chữ) | `#7A7F7C` | 4.1 / 3.8 | `#8F8B85` | 5.3 / 4.8 |

Ô kết quả: chữ trắng trên W `#15803D` (5.0), D `#5F6762` (5.8), L `#B42318` (6.6) ở Light. Ở Dark, chữ `#10130F`
trên `#5FD38D`, `#B5B1AB`, `#FF8F85` (từ 8.5 trở lên).

Bốn quy tắc:

1. **Một màu một nghĩa.** Xanh lá đậm là bàn thắng, xanh dương là xG, ở mọi biểu đồ.
2. **Xanh lá và đỏ chỉ dùng cho điều tốt xấu rõ ràng**: W/L, GD, xGD.
3. **G − xG và "vs xG" không dùng xanh lá / đỏ.** Tô xanh cho người ghi vượt xG là ngầm khen tài dứt điểm, đúng điều
   mà cảnh báo của GoalLens phủ nhận. Dùng vàng nâu khi vượt xG, xanh dương khi dưới xG.
4. **Màu không bao giờ đứng một mình.** Luôn kèm chữ W/D/L, dấu +/− hoặc ▲▼, cho người mù màu.

### 7.2. Chữ và khoảng cách

| Thành phần | Hiện nay | Đề xuất |
|---|---|---|
| Tiêu đề trang | 44 px | 28–32 px |
| Số chính, tối đa ba số mỗi trang | 36 px cho mọi số | 36 px |
| Số phụ | 36 px | 16–18 px, dạng "nhãn … số" |
| Tỉ số trận | Không có | 44–48 px |
| Chú thích | 14 px, mờ 60% | 14 px, màu chữ phụ, không mờ |
| Số trong bảng | – | Canh phải, chữ số rộng bằng nhau, cùng số chữ số thập phân mỗi cột |

Chia nội dung thành thẻ: nền thẻ, bo góc 8 px, cách nhau 16 px. Mỗi thẻ trả lời một câu hỏi. Giữ font hiện tại.

### 7.3. Phác thảo

Số của Vardy và Leicester lấy từ GoalLens; dòng per 90 tôi tự chia từ các số đó. Ô W/D/L và dấu "…" chỉ để minh họa.

**Player Analysis**

```text
Players                         [xG model: GoalLens · logreg-7a06c100e7bb >]
[Premier League 2015/16 v] [Leicester City v] [Jamie Vardy v]  [Search player…]

Jamie Vardy                                                  Leicester City >
36 apps (36 starts) · 3,338 min · 118 shots

+----------------+  +----------------+  +--------------------------+
| Goals          |  | xG             |  | Non-penalty G − xG       |
| 24             |  | 21.69          |  | +2.55                    |
| 19 non-penalty |  | npxG 16.45     |  | with penalties: +2.31    |
+----------------+  +----------------+  +--------------------------+
  (i) G − xG over one season is mostly luck. It does not prove finishing skill.

+-- Shot map -------------------------+  +-- Per 90 -----------------+
| (All) (Goals)   [Situation v]       |  | Shots                3.18 |
|  +-------------------------------+  |  | Goals                0.65 |
|  |      ●    ○  ●                |  |  | Non-penalty goals    0.51 |
|  |    ○   ●    ○    ○            |  |  | xG                   0.58 |
|  |        ○       ○              |  |  | npxG                 0.44 |
|  +-------------------------------+  |  | xG per shot          0.18 |
|  ● goal  ○ no goal  size = xG       |  | (i) includes stoppage time|
+-------------------------------------+  +---------------------------+

All shots (118)      Date | Opponent > | Min | Result | Situation | xG | xG (StatsBomb)
------------------------------------------------------------------------------------
[StatsBomb logo]  Data: StatsBomb Open Data
```

**Club Analysis**

```text
Clubs                           [xG model: GoalLens · logreg-7a06c100e7bb >]
[Premier League 2015/16 v] [Leicester City v]

Leicester City      1st                              Last 5  [W][D][W][W][D]
+----------+  +-------------+  +-------------+  +------------------+
| Pts      |  | W – D – L   |  | GF – GA     |  | xGD              |
| 81       |  | 23 – 12 – 3 |  | 68 – 36     |  | +17.3  (4th)     |
+----------+  +-------------+  +-------------+  +------------------+

+-- Attack --------------------------+  +-- Defence -------------------------+
| Goals ██████████████████████ 67    |  | Conceded ████████████ 36           |
| xG    █████████████████████  65.8  |  | xGA      ████████████████ 48.6     |
| Scored 1.2 more than expected      |  | Conceded 12.6 fewer than expected  |
| (i) own goals excluded             |  |                                    |
+------------------------------------+  +------------------------------------+

+-- xGD trend (5-match average) ---------------------------------------------+
|  +1 |        /\      ___/\__                                               |
|   0 |--\____/--\____/-------\-----------------------------------           |
+----------------------------------------------------------------------------+

Results     Date | H/A | Opponent > |  Result  | xG – xGA | Pts
            10 Apr |  A  | Sunderland | [W] 2–0  | 1.76–0.78 |  …

(Results) (Home & away) (Set pieces) (Shot maps) (Most shots)     <- tabs
------------------------------------------------------------------------------------
[StatsBomb logo]  Data: StatsBomb Open Data
```

**League Analysis**

```text
Leagues                         [xG model: GoalLens · logreg-7a06c100e7bb >]
[Premier League 2015/16 v]      (Table)  (xG analysis)  (Compare leagues)

2.70 goals per match   ·   2.50 xG per match

                                                        |      xG
Pos Team           Pl  W  D  L  GF GA  GD  Pts  Form    |  xGD  Rank  vs xG
 1| Leicester >    38 23 12  3  68 36 +32   81  WDWWD   | +17.3   4    ▲3
 …
 5| Man Utd >      38  …  …  …   …  …   …   66  …       |   …     9    ▲4
 …
 9  Stoke >        38  …  …  …   …  …   …   51  …       |   …    16    ▲7
 …
16  Bournemouth >  38  …  …  …   …  …   …    …  …       |   …    11    ▼5

▲ = higher in the table than on xG        | = European places

Phone:   (Short) (Full) (xG)      Pos  Team  Pl  W  GD  Pts
------------------------------------------------------------------------------------
[StatsBomb logo]  Data: StatsBomb Open Data
```

Vạch suất châu Âu cần luật của từng giải mùa đó. Nếu dữ liệu không có sẵn thì bỏ, không nên đoán.

## 8. Điều nên giữ

- **Số đúng.** Mọi con số tôi đối chiếu đều khớp với các trang khác (mục 3).
- **Luôn nói xG đến từ đâu**, và có cả xG của StatsBomb để so.
- **Cảnh báo trung thực.** Ít web nói thẳng rằng Bàn − xG phần lớn là may rủi. Chỉ cần nói ngắn hơn.
- **Cảnh báo vàng của Ligue 1** nêu rõ tên ba trận thiếu.
- **Shot map**: bàn thắng tô đặc, cú không vào chỉ có viền, nên không phụ thuộc vào màu. Tooltip có đủ cầu thủ, đối
  thủ, phút, xG, kết quả.
- **Hai shot map đặt cạnh nhau** ở trang trận.
- **Biểu đồ phân tán** có chú thích giải thích góc nào là tốt.
- **Bảng so sánh giải không có xG**, và nói rõ lý do.
- **Sắp xếp được mọi bảng** bằng cách bấm tiêu đề cột.
- **Nền Dark** dễ đọc, logo có bản riêng cho nền tối.
- **Trên điện thoại**, chọn trang xong thì menu tự đóng.

## 9. Chưa kiểm được

- **Opta Analyst, FBref, Understat, Sofascore, FootyStats** không mở được; **FotMob** chỉ xem được trang chủ. Tôi không
  suy đoán họ làm gì.
- **Shot map của trang khác**: không thấy cái nào, nên góp ý về shot map chỉ dựa trên việc dùng GoalLens.
- **npxG, xGA, xGD, per 90**: chưa xác nhận được trang lớn nào viết như vậy hôm nay.
- **ESPN và xGscore**: mỗi trang chỉ xem một màn hình.
- **Điện thoại**: xem bằng cửa sổ 390 px trong trình duyệt, không phải điện thoại thật. Chưa thử cảm ứng.
  Nền Dark ở bề ngang này tôi chưa xem đủ cả bảy trang.
- **Trình duyệt khác** (Safari, Firefox), bàn phím và trình đọc màn hình: chưa thử.
- **Tốc độ tải trang**: không đo.
- **Độ đúng của số liệu**: chỉ đối chiếu bảng Premier League và Vardy. Chưa đối chiếu bốn giải còn lại, và chưa đối
  chiếu xG với nguồn ngoài nào.
- **Đề xuất cần dữ liệu tôi chưa biết có hay không**: tên thường gọi (UI-18), vị trí cầu thủ, suất châu Âu (mục 7.3).
- **Bảng màu**: mới tính tương phản, chưa thử trên web thật và chưa kiểm bằng công cụ mô phỏng mù màu.
