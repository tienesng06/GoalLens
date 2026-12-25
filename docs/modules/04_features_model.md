# M4: Features, mô hình xG và chấm điểm theo lô

## 1. Bài toán

Đến M3, mọi xG là của StatsBomb. M4 trả lời: *từ các thông tin có **trước** khi bóng rời chân, xác suất
cú sút này thành bàn là bao nhiêu, và làm sao biết con số đó đáng tin?*

Phần thuật toán chỉ vài dòng scikit-learn. Phần khó là tránh tự lừa mình:
1. **Rò rỉ dữ liệu.** Một cột chỉ biết sau cú sút lọt vào feature thì điểm số rất đẹp và vô dụng.
2. **Dùng test để chọn mô hình.** Thử nhiều lần trên cùng tập test thì con số cuối không còn là ước lượng
   cho trận mới.
3. **Trộn nguồn.** Bảng xếp hạng lấy xG chỗ của mô hình, chỗ của StatsBomb thì không còn nghĩa.
4. **Không tái tạo được.** Số trên dashboard không truy ngược được về mô hình, dữ liệu và code nào.

## 2. Bản đồ

```text
make transform                make score                      make marts
core ─► features.             active model ─► ml.             marts.mart_match_shots ─► các mart khác
        shot_model_input ───────────────────► shot_predictions ─►  (xg, xg_source, xg_method)
              │
              └─► make train ─► ml.model_registry (inactive) + models/<version>.joblib
                    └─► goallens model evaluate ─► metric test vào registry, reports/evaluation.md
                          └─► goallens model activate
```

| File | Vai trò |
|---|---|
| `dbt/goallens/models/features/shot_model_input.sql` | Một dòng mỗi cú sút mô hình chấm được; tỉ số trước cú sút; loại kiến tạo |
| `migrations/versions/0005_*.py`, `0006_*.py` | Cột `step` của `dq_results`; hai bảng `ml` |
| `src/goallens/ml/shot_features.py` | Danh sách feature được phép, khoảng cách, góc. Train và score dùng chung |
| `src/goallens/ml/dataset.py` | Đọc dữ liệu, chia theo ngày. Chỉ `evaluate` gọi hàm đọc test |
| `src/goallens/ml/train.py` | Pipeline scikit-learn, tên phiên bản, `goallens train` |
| `src/goallens/ml/experiment.py` | Quy tắc giữ feature |
| `src/goallens/ml/metrics.py`, `evaluate.py`, `report.py` | Metric, mở test một lần, báo cáo |
| `src/goallens/ml/registry.py` | Ghi và kiểm artifact, activate |
| `src/goallens/ml/score.py` | Chấm mọi cú sút trong một transaction |
| `src/goallens/transform.py` | Hai lần build dbt, các điều kiện từ chối |
| `app/views/model_evaluation.py` | Trang xG model |

## 3. Công nghệ và phương pháp

### Vì sao tách `make transform` và `make marts`
Marts cần dự đoán, dự đoán cần core. Một lần `dbt build` không chen được bước Python vào giữa. Hai lần
build chia hết mọi test: `--exclude marts source:ml` và `--select marts source:ml`. dbt mặc định gán một
test cho lần build nào chạm tới bất kỳ bảng nào của nó, nên hai lựa chọn này bù nhau đúng, có test giữ.

`marts` từ chối chạy khi core gần nhất fail, hoặc khi model đang active chưa chấm lần core đó. Nếu không,
transform lại mà quên score sẽ cho bảng xếp hạng nửa mới nửa cũ mà không báo gì.

### Logistic regression
Mô hình cộng các feature có trọng số rồi ép về khoảng 0–1. Chọn vì xem được từng hệ số, ít dữ liệu vẫn
chạy, và xác suất thường đã khá đúng mà không cần hiệu chỉnh.

Với hồi quy logistic có hằng số không bị phạt, **tổng xG trên tập train luôn bằng tổng bàn thắng**. Đây
là tính chất toán học, không phải thành tích. Nó cho một phép thử solver (đo được: 611,000004 so với 611
bàn), và là lý do dashboard ghi rõ rằng tổng xG gần tổng bàn không chứng minh mô hình tốt.

`newton-cholesky` với `tol = 1e-8` được chọn thay `lbfgs` vì dừng rất sát điểm tối ưu. Trên dữ liệu giả,
tổng xG lệch tổng bàn 9e-7, so với 8e-5 của `lbfgs`. Máy khác nhờ vậy ra gần như cùng hệ số.

### Góc sút
`atan2(8·dx, dx² + dy² − 16)`: góc giữa hai đường nối tới hai cột dọc. `atan2` không cần xử lý riêng khi
cú sút nằm trên đường biên ngang (dx = 0), nơi công thức `arctan` thường chia cho 0.

### Tỉ số trước cú sút
Window dùng `range … 1 preceding` trên `event_index`: bàn thắng và chính cú sút tạo ra nó có cùng
`event_index`, nên `current row` sẽ để cú sút nhìn thấy kết quả của nó. Penalty và cú sút ngoài sân được
lọc **sau** window vì bàn từ chúng vẫn đổi tỉ số.

### Chia theo ngày, không theo cú sút
Các cú sút trong một trận giống nhau về đối thủ, thủ môn, thế trận. Chia ngẫu nhiên thì mô hình đã "gặp"
trận test. Ở đây cả ngày thi đấu nằm trọn một phần, và test là phần muộn nhất, giống lúc dùng thật. Câu
SQL của train và experiment dừng ở cutoff của validation nên không bao giờ cầm dòng test.

### Bootstrap theo trận
Muốn biết chênh lệch có phải may rủi, ta lấy mẫu lại 2.000 lần và xem kết quả dao động ra sao. Đơn vị lấy
mẫu là **trận**. Lấy theo cú sút coi chúng là độc lập và cho khoảng tin cậy quá hẹp.

### Tên phiên bản là hash của đầu vào
Cùng dữ liệu, tham số, thư viện thì cùng tên. Hash lấy x, y gốc, không lấy khoảng cách đã tính, vì bit
cuối của `hypot` khác nhau giữa các CPU. Đổi công thức thì phải tăng `FEATURE_CODE_VERSION`; artifact cũ
khi đó bị từ chối, nếu không nó sẽ nhận feature nó chưa từng học.

### Artifact và checksum
Mở file joblib có thể chạy code bên trong. SHA-256 được kiểm trên các byte trước khi mở. Cách này chặn file
hỏng hoặc nhầm, không chặn người ghi được vào cả thư mục lẫn database.

### Mở test một lần
`evaluate` từ chối nếu có trận test nào đã được dùng cho phiên bản khác. So từng trận chứ không so cutoff,
vì dời cutoff một ngày không tạo ra tập test mới. `--reopen-test` cho phép, nhưng bị ghi vào registry và
báo cáo. Lệnh cũng ghi commit của code và từ chối khi `src/` hay `dbt/` có thay đổi chưa commit.

### Hai loại cú sút mô hình không chấm

| Loại | xG | Vì sao |
|---|---|---|
| Penalty (91) | 55/63 = 0,873, tỉ lệ của giai đoạn train | Hình học không nói gì về penalty |
| Tọa độ ngoài sân (1) | 611/6.812 = 0,0897, tỉ lệ nền của train | Không bịa tọa độ, không mượn số của StatsBomb |

63 quả là mẫu nhỏ (CI 95%: 0,769–0,934). Cả mùa chỉ vào 74/91, nên penalty nhận 79,4 xG và kéo bàn − xG của
toàn giải xuống 5,4. npxG không bị ảnh hưởng.

**Phương án đã loại:** `coalesce` về StatsBomb khi thiếu dự đoán (trộn nguồn), một mô hình khác cho từng
phần dữ liệu để dashboard không chấm dữ liệu train (nhiều artifact, trận mới vẫn cần thêm một mô hình), tỉ
lệ penalty cả mùa (dùng dữ liệu test).

## 4. Số đo trên dữ liệu thật (Premier League 2015/16)

### Chia dữ liệu

| Phần | Ngày | Trận | Cú sút | Bàn |
|---|---|---|---|---|
| Train | 2015-08-08 → 2016-02-27 | 266 | 6.812 | 611 |
| Validation | 2016-02-28 → 2016-04-10 | 57 | 1.453 | 146 |
| Test | 2016-04-13 → 2016-05-17 | 57 | 1.551 | 156 |

### Thử feature (chi tiết: [experiments.md](../../reports/experiments.md))

| Feature thêm | Mức giảm log loss | Cận dưới 95% | Quyết định |
|---|---|---|---|
| `one_on_one` | +0,00159 | −0,00123 | Loại |
| `technique` | +0,00381 | +0,00071 | Giữ |
| `assist_type` | +0,00384 | +0,00026 | Giữ |
| `score_diff_before_shot` | −0,00023 | −0,00107 | Loại |

`assist_type` được giữ sát ngưỡng: đổi seed bootstrap 200 lần thì 192 lần giữ, 8 lần loại. Với `technique`
là 200/200. Quy tắc và seed 42 đã chốt trước nên quyết định không đổi theo phép kiểm này.

`assist_type`: 4.509 `pass`, 2.641 `none`, 1.140 `cross`, 1.012 `set_piece`, 333 `through_ball`,
181 `cut_back`. Nhóm `cross` gồm 3 quả ném biên được gắn cờ tạt, vì `set_piece` chỉ gồm phạt góc và đá phạt.

### Kết quả test, mở một lần (chi tiết: [evaluation.md](../../reports/evaluation.md))

| Dự đoán | Log loss (CI 95%) | Brier (CI 95%) | ROC-AUC |
|---|---|---|---|
| Baseline | 0,3271 (0,2943–0,3611) | 0,0906 (0,0790–0,1026) | 0,500 |
| `logreg-7a06c100e7bb` | 0,2807 (0,2524–0,3128) | 0,0802 (0,0705–0,0909) | 0,767 |
| StatsBomb | 0,2688 (0,2376–0,3020) | 0,0757 (0,0656–0,0868) | 0,788 |

- Tốt hơn baseline: log loss chênh −0,0464 (−0,0627 đến −0,0300).
- Kém StatsBomb: chênh +0,0119 (0,0026 đến 0,0213). Họ có thể dùng vị trí thủ môn và hậu vệ.
- Các khoảng của từng dự đoán chồng lên nhau mà vẫn kết luận được, vì chênh lệch được tính trên cùng một
  mẫu trận: trận khó thì khó với cả hai.
- Mô hình đoán hơi thấp trên test: xG trung bình 0,0885 so với tỉ lệ thật 0,1006. Tỉ lệ thành bàn của giai
  đoạn này cao hơn tập train (0,0897). StatsBomb cũng thấp, 0,0936.

Tính lại bằng SQL thẳng từ `ml.shot_predictions` cho 0,28068, 0,26878 và 0,32706, khớp báo cáo.

### Đổi nguồn xG thì bảng xếp hạng đổi ra sao
Kiểm tra hợp lý, không dùng để chỉnh mô hình.

| Đội | Hạng thật | Hiệu số xG StatsBomb | Hạng | Hiệu số xG mô hình | Hạng |
|---|---|---|---|---|---|
| Leicester City | 1 | 20,1 | 5 | 17,3 | 4 |
| Arsenal | 2 | 31,5 | 1 | 32,9 | 1 |
| Tottenham Hotspur | 3 | 26,8 | 2 | 20,9 | 3 |
| Manchester City | 4 | 25,5 | 3 | 29,3 | 2 |
| Manchester United | 5 | 3,7 | 8 | 1,3 | 9 |
| Southampton | 6 | 14,5 | 6 | 11,5 | 6 |
| West Ham United | 7 | 0,3 | 9 | 2,5 | 8 |
| Liverpool | 8 | 20,3 | 4 | 14,1 | 5 |
| Stoke City | 9 | −14,9 | 16 | −13,4 | 16 |
| Chelsea | 10 | 5,6 | 7 | 8,4 | 7 |
| Everton | 11 | −3,8 | 10 | −4,8 | 10 |
| Swansea City | 12 | −8,6 | 12 | −10,1 | 14 |
| Watford | 13 | −9,3 | 13 | −8,1 | 12 |
| West Bromwich Albion | 14 | −10,1 | 14 | −10,2 | 15 |
| Crystal Palace | 15 | −10,4 | 15 | −9,3 | 13 |
| AFC Bournemouth | 16 | −6,4 | 11 | −6,2 | 11 |
| Sunderland | 17 | −18,7 | 18 | −19,0 | 19 |
| Newcastle United | 18 | −15,6 | 17 | −13,8 | 17 |
| Norwich City | 19 | −20,5 | 19 | −17,5 | 18 |
| Aston Villa | 20 | −30,0 | 20 | −25,8 | 20 |

- Hai thứ hạng gần như trùng nhau (tương quan hạng 0,986).
- **Đổi hạng nhiều nhất** là 2 bậc: Swansea (12 → 14) và Crystal Palace (15 → 13). Bốn đội từ hạng 12 đến 15
  chỉ cách nhau khoảng 2 xG, nên lệch 1–1,5 xG là đủ đổi chỗ. Đây không phải khác biệt đáng nói.
- **Đổi giá trị nhiều nhất** là Liverpool, −6,2, toàn bộ ở phía tấn công. 4,1 trong số đó đến từ cú sút cách
  khung thành dưới 12 đơn vị. Có thể StatsBomb thấy thủ môn và hậu vệ ở đâu còn mô hình này thì không,
  nhưng đây là phỏng đoán, chưa kiểm chứng.

### Chấm dữ liệu train có làm lệch bảng không
Trên 266 trận train, so mô hình với dự đoán ngoài mẫu (chia 5 phần theo trận): log loss 0,2517 so với
0,2552. Hiệu số xG của một đội lệch nhiều nhất 0,44 (Stoke), trung bình 0,19; hai đội đổi chỗ một bậc. Mức
này nhỏ vì mô hình chỉ có vài chục hệ số trên 6.812 cú sút.

### Tái tạo
Train lại với `MODEL_DIR` trống trong một database tạm: cùng phiên bản, cùng SHA-256 (`2c3d366f…`), cùng metric.
Mới thử trên một máy; trường hợp khác CPU chỉ có test giả lập.

### Thời gian

| Bước | Kết quả | Thời gian |
|---|---|---|
| `make transform` | 172 node: 171 pass, 1 warn | 20–34 s |
| `make score` | 9.816 mô hình + 91 penalty + 1 tỉ lệ nền | 2–3 s |
| `make marts` | 69 node, tất cả pass | 5–8 s |
| `make train` | 1 phiên bản | 3 s |
| `make pipeline`, không có dữ liệu mới | exit 0 | 35 s |

### Dashboard

| Trang | Ảnh |
|---|---|
| xG model (khi đó: Model Evaluation) | [model_evaluation.png](../../reports/figures/model_evaluation.png) |
| Home (Overview) | [m4_overview.png](img/m4_overview.png) |
| Leagues (League Analysis) | [m4_league_analysis.png](img/m4_league_analysis.png) |

## 5. Đọc code theo thứ tự

1. `shot_model_input.sql` và hai unit test trong `_features.yml`.
2. `ml/shot_features.py`: `SOURCES` là danh sách trắng, `build_features` bỏ mọi cột khác.
3. `ml/dataset.py`: hàm nào đọc được test, ai gọi nó.
4. `ml/train.py`: `make_pipeline`, `fit`, `model_version`.
5. `ml/experiment.py`: `lower_bound`, `try_features`.
6. `ml/evaluate.py`: các điều kiện từ chối trước, `measure` sau.
7. `ml/registry.py`: `save`, `load_artifact`, `activate`.
8. `ml/score.py`, rồi `mart_match_shots.sql` để thấy dự đoán đi vào mart.
9. `tests/integration/test_ml_pipeline.py`: cả vòng đời của một mô hình.

```bash
uv run goallens model experiment          # chỉ đọc train và validation, ghi reports/experiments.md
uv run pytest tests/unit/test_model_training.py -q
```

Không chạy `goallens model evaluate` cho phiên bản khác trên dữ liệu thật: tập test đã được mở.

## 6. Tự phá để hiểu

Mỗi dòng đã được chạy thật trên một bản sao của code, với database riêng.

| Thử | Kết quả quan sát được |
|---|---|
| 1. Thêm `statsbomb_xg` vào feature | 2 unit test fail, gồm test so với danh sách cấm của SPEC §4.4 |
| 2. Đảo tử và mẫu của góc sút | 6 test hình học fail |
| 3. Tính phản lưới cho sai đội | dbt unit test `score_before_shot_counts_every_earlier_goal` fail |
| 4. Window gồm cả cú sút hiện tại | Cùng unit test đó fail |
| 5. Bỏ bàn từ penalty trước window | Cùng unit test đó fail |
| 6. Fit scaler trên cả validation | `test_the_scaler_in_the_artifact_saw_only_the_training_rows` fail |
| 7. Chia theo cú sút | Test không chung trận và test số trận mỗi phần fail |
| 8. Bỏ kiểm SHA-256 | Test artifact bị sửa fail |
| 9. `coalesce` về StatsBomb | **Lọt lúc đầu.** `assert_every_shot_is_scored` đã chặn trước nên không ai kiểm riêng mart. Thêm unit test `a_missing_prediction_is_null_not_statsbomb_xg`, nay fail (`NULL → 0.2`) |
| 10. Không dọn dự đoán mồ côi | Test đưa mô hình tới marts sau transform mới fail |
| 11. `latest_build` chỉ đọc lần build cuối | 2 test fail, gồm test "marts pass không che core fail" |
| 12. Đếm penalty cả mùa | **Lọt lúc đầu.** Fixture chỉ có một penalty nên hai cách đếm ra cùng số. Thêm `test_penalties_after_the_training_period_are_not_counted`, nay fail |
| 13. Mart bỏ điều kiện `is_active` | Build marts fail, 8 test lỗi theo |
| 14. `marts` không kiểm `core_invocation_id` | Test transform lại mà chưa score fail |

Reviewer cài thêm 7 lỗi mà cả 205 test lúc đó vẫn xanh. Sau khi bổ sung, bộ test có 210 test và mỗi lỗi làm
đỏ ít nhất một test:

| Lỗi reviewer cài | Test bắt được |
|---|---|
| Baseline lấy tỉ lệ bàn của chính tập test | `test_evaluation_compares_with_the_training_rate_and_statsbombs_xg` |
| Dự đoán "StatsBomb" bị thay bằng dự đoán của mô hình | Cùng test đó |
| CI 95% thành khoảng 5–95 | `test_interval_leaves_out_two_and_a_half_percent_on_each_side` |
| Trang đảo "Better" và "Worse" | `test_the_page_shows_the_registered_test_metrics`, nay có đủ ba trường hợp |
| `Right Foot` thành `other` | dbt unit test `assist_type_priority_and_body_part` |
| `activate` không kiểm artifact | `test_a_model_without_its_artifact_does_not_replace_the_active_one` |
| Marts ghi `run_id` của lần load mới nhất | `test_marts_are_recorded_under_the_load_that_core_read` |

Bài học: test chỉ so kết quả với chính công thức của code, hoặc chỉ kiểm có đủ tên cột, thì không thấy số sai.

Lỗi tìm ra khi review và khi viết test cho trang, đã sửa:
- Đổi công thức hình học thì artifact cũ vẫn được dùng với feature mới.
- PostgreSQL không giữ thứ tự khóa của `jsonb`, nên bảng đọc từ registry bị đảo dòng.

## 7. Câu hỏi tự kiểm tra

**Vì sao dùng log loss mà không dùng accuracy?**
Chín trên mười cú sút không vào. Đoán "không vào" cho tất cả đã đúng 90% mà không nói gì. Log loss chấm chính
xác suất và phạt nặng khi tự tin mà sai.

**ROC-AUC 0,767 có nghĩa là gì?**
Lấy ngẫu nhiên một cú thành bàn và một cú không, 76,7% trường hợp mô hình cho cú thành bàn xG cao hơn. Nó
chỉ đo xếp hạng: nhân đôi mọi xG thì AUC không đổi. Vì vậy cần thêm reliability.

**Vì sao không train lại trên train + validation trước khi dùng?**
Artifact đó chưa từng được đo. Ở đây artifact trong báo cáo chính là artifact đang chạy.

**Mô hình kém StatsBomb thì dùng làm gì?**
Mục tiêu là một mô hình tự làm, đo trung thực và truy vết được từ dữ liệu tới bảng xếp hạng. Dashboard ghi
cả hai số. Muốn thu hẹp khoảng cách thì cần dữ liệu vị trí cầu thủ (freeze-frame).

**Tổng xG mô hình cả mùa là 949,8, bàn từ cú sút là 988. Vậy mô hình tốt?**
Con số đó không cho biết. Khoảng 70% cú sút là dữ liệu train, nơi tổng luôn bằng nhau. Chỉ metric test là
bằng chứng.

**Vì sao phải dự đoán lại toàn bộ sau mỗi lần transform?**
Nạp lại một trận có thể thay cú sút của nó. Chấm lại tất cả mất khoảng 2 giây và không để sót dòng cũ.
