# M5: Các giải 2015/16, đo hiệu năng và Airflow

## 1. Bài toán

Đến M4, mọi thứ chạy đúng với một giải và bằng tay. M5 hỏi ba câu:
1. **Hệ thống có thật sự nhận giải mới chỉ bằng cấu hình không?** Hay nó ngầm giả định Premier League ở
   nhiều chỗ mà chưa ai thấy?
2. **Dữ liệu gấp bốn lần thì có cần model incremental không?** Phải trả lời bằng số đo, không bằng cảm giác.
3. **Airflow thêm được gì** cho một pipeline đã chạy tốt bằng `make`, và làm sao để nó không cho ra số khác?

Thiếu phần này thì lỗi vẫn có, chỉ là không ai biết: bảng La Liga sai thứ hạng mà test vẫn xanh, hoặc thêm
giải làm đổi tên mô hình đang dùng.

## 2. Bản đồ

```text
.env: SCOPE ───────────┬─► make pipeline ─────────────┐
      TRAIN_SCOPE      └─► DAG goallens_pipeline ─────┴─► cùng các lệnh goallens
                                                          extract ► load ► transform ► score ► marts
TRAIN_SCOPE ─► goallens train (make train, hoặc DAG goallens_train) ─► mô hình inactive
                    evaluate, activate: người chạy tay, ngoài Airflow

make airflow-up:  git archive HEAD ─► image ─► apiserver (127.0.0.1:8081), scheduler, dag-processor
                                               airflow-db (riêng)   db (của GoalLens)
```

| File | Vai trò |
|---|---|
| `dbt/goallens/seeds/expected_season_matches.csv` | Số đội, số trận, luật `tiebreak` của mỗi giải |
| `dbt/goallens/seeds/missing_matches.csv` | Trận mà nguồn không có, kèm tỉ số thật |
| `dbt/goallens/models/marts/mart_league_table.sql` | Bảng xếp hạng, gồm luật đối đầu |
| `dbt/goallens/tests/assert_league_table_matches_official.sql` | Bảng chính thức = tính ra + trận thiếu |
| `scripts/fetch_official_table.py` | Lấy bảng chính thức từ revision Wikipedia đã ghim |
| `src/goallens/config.py` | `SCOPE` và `TRAIN_SCOPE` |
| `app/components/common.py` | `xg_note`: giải đã học và chưa học; cảnh báo trận thiếu |
| `airflow/dags/*.py` | Hai DAG, chỉ gọi CLI |
| `docker/airflow/Dockerfile` | Image có ba môi trường Python |
| `docker-compose.yml` | Profile `airflow` |
| `tests/dags/test_dags.py` | Đọc DAG bằng Airflow thật |

## 3. Công nghệ và phương pháp

### `TRAIN_SCOPE` tách khỏi `SCOPE`
Tên phiên bản mô hình là hash của đầu vào, gồm cả danh sách giải. Nếu dùng chung một biến, nạp thêm La Liga
sẽ khiến `make train` tạo mô hình khác, và máy mới không dựng lại được mô hình đang dùng. Tách ra thì nạp
giải nào cũng không đụng tới mô hình.

### Luật xếp hạng là dữ liệu, không phải code
Premier League và Ligue 1 xét hiệu số khi bằng điểm. La Liga và Serie A xét **đối đầu**: chỉ tính các trận
giữa những đội bằng điểm. Dùng luật hiệu số cho tất cả thì sai 3 cặp ở La Liga và 2 cặp ở Serie A. Luật nằm
ở cột `tiebreak` của seed; mùa đủ trận mà thiếu cột này là lỗi, không âm thầm dùng mặc định.

### Ligue 1 thiếu 3 trận
Bảng tính ra không thể khớp bảng chính thức. Có ba cách:

| Cách | Vấn đề |
|---|---|
| Nới test cho Ligue 1 | Sau này sai thật cũng không thấy |
| Thêm tỉ số vào mart | Bảng có trận không có cú sút: bàn có mà xG không |
| **Khai báo trận thiếu, test so `chính thức = tính ra + thiếu`** | Đã chọn. Vẫn so chặt mọi cột, trừ thứ hạng |

Dashboard giữ số tính từ dữ liệu và ghi rõ ba trận nào thiếu.

### Không viết incremental
Ngưỡng chốt **trước khi đo**: chỉ xét khi `fact_events` mất từ 60 giây *và* chiếm từ 1/3 `transform`. Đo ra
23–37 giây và 49–57%, nên không viết. Incremental nhanh hơn nhưng thêm ba kiểu sai: trận được sửa, trận bị
xóa, và code model đổi mà dòng cũ vẫn còn. Chưa chậm tới mức đáng trả giá đó.

### Airflow chỉ gọi CLI
Mỗi task là một lệnh `goallens`. DAG không có SQL và không có logic, nên `make` và Airflow không thể lệch
nhau. Đổi lại, Airflow không thấy bên trong một bước: 180 kết quả dbt hiện thành một ô xanh hoặc đỏ. Chi tiết
đã có trong `meta.dq_results` và trang Data Quality.

- **Không đặt lịch.** Commit nguồn đã ghim nên chạy hằng tuần sẽ không bao giờ thấy gì mới.
- **Chỉ `extract` được retry**, vì chỉ nó phụ thuộc mạng. Test dữ liệu fail thì chạy lại vẫn fail.
- **`evaluate` và `activate` không nằm trong DAG.** Mở tập test và đổi mô hình là quyết định của người.
- **Airflow thêm được:** lịch sử chạy, log từng bước, retry mạng, và chạy tiếp từ bước hỏng.

### Ba môi trường Python trong image
Constraints của Airflow ghim scikit-learn 1.9.1, dự án dùng 1.10.0. Phiên bản scikit-learn nằm trong tên mô
hình, nên cài chung thì artifact bị từ chối. Airflow, `goallens` và dbt vì vậy mỗi thứ một môi trường, và chỉ
gặp nhau qua dòng lệnh.

### Image chỉ chứa code đã commit
`git archive HEAD | docker build` đưa vào đúng những file git quản lý. Cách thường gặp là `COPY .` kèm
`.dockerignore`: quên một dòng là `.env` lọt vào image.

Code trong image thuộc root và chỉ root ghi được. Chỉ thuộc root thì **chưa đủ**: `git archive` mặc định cho nhóm
quyền ghi (664 và 775), mà user của Airflow luôn thuộc nhóm root. Vì vậy `Makefile` dùng
`git -c tar.umask=0022 archive`. Trong `/opt/goallens`, task chỉ ghi được `data/`, `models/`, cùng `target/` và `logs/` của dbt.

### Cùng một lock
Load, transform, score và marts dùng chung một advisory lock, nên chạy `make` khi DAG đang chạy thì một bên
báo lỗi ngay. Lock giữ theo từng lệnh, không giữ suốt DAG: lệnh khác có thể xen vào giữa hai task. `score` và
`marts` kiểm lần build core trước khi chạy nên không trộn dữ liệu.

## 4. Số đo trên dữ liệu thật

### Dữ liệu

| Giải | Trận | Cú sút | Bàn từ cú sút | Phản lưới | Độ phủ |
|---|---|---|---|---|---|
| Premier League | 380 | 9.908 | 988 | 38 | `full` |
| La Liga | 380 | 9.168 | 1.014 | 29 | `full` |
| Serie A | 380 | 9.998 | 951 | 28 | `full` |
| Ligue 1 | 377 | 8.814 | 916 | 33 | `full`, thiếu 3 trận |
| Bundesliga | 34 | 840 | 90 | 6 | `single_club` (Leverkusen) |

Tổng 5.436.699 event. Database 6,5 GB, file nguồn 4,4 GB. `transform`: 178 pass, 2 warn; `marts`: 73 pass. Hai
warn được chấp nhận: Ligue 1 và Bundesliga thiếu trận so với cả mùa, và hai cú sút có x = 120,2. Mọi số của
Premier League giữ nguyên sau khi thêm giải.

### "Thêm giải chỉ cần cấu hình": không đạt ngay lần đầu
- **Biết trước, sửa trong A2–A5:** luật xếp hạng, test bảng chính thức, script lấy bảng, scope huấn luyện, ghi
  chú xG và thứ tự danh sách mùa đều đang giả định Premier League.
- **Không biết trước:** reviewer nạp thử thì trận 3825739 của La Liga làm hỏng `int_pitch_changes`. Bale vào lại
  sân ngay sau khi hiệp 1 kết thúc, hai mốc trùng thời điểm bị đảo, và số phút thành 137,64 thay vì 44,59. Phải
  sửa một file `.sql` trước khi nạp ([tài liệu M2](02_staging_core.md)).
- Sau đó, commit nạp bốn giải (`863f235`) chỉ có cấu hình.

Điều này đúng cho bốn giải đã nạp. Giải thứ sáu vẫn có thể có tình huống chưa gặp.

### Giới hạn: "bàn − xG" ở giải mới
Mô hình chỉ học Premier League, và chất lượng của nó ở bốn giải kia **chưa được đo**. Không metric nào được tính ở
đó, để các giải này còn dùng làm tập test sạch cho mô hình sau.

- Trang League và Club vẫn hiện bàn cạnh xG, nên ai cũng có thể cộng ra mô hình đoán cao hay thấp ở một giải.
  Rò rỉ gián tiếp này được chấp nhận, với điều kiện không dùng nó để quyết định gì về mô hình.
- Vì vậy chênh lệch "bàn − xG" ở giải mới có thể do đội dứt điểm tốt, **hoặc** do mô hình sai với giải đó. Hiện
  không phân biệt được. Bảng so sánh các giải không có xG vì lý do này.
- **Một lần nhìn thấy ngoài ý muốn.** Mục Penalty của trang Model Evaluation từng cộng penalty của mọi giải đã
  nạp, nên khi nạp giải mới nó thành một kết quả của mô hình trên giải mới. Tổng này đã bị nhìn thấy một lần khi
  kiểm trang, và không dùng để chọn gì. Từ `56259a3` mục đó chỉ tính `training_scope` của mô hình.

### Hiệu năng năm giải (giây, máy yên, chạy bằng lệnh trực tiếp)

| Bước | Một giải (trung vị) | Năm giải, ba lần |
|---|---|---|
| load, không có gì mới | 2,5 | 9,4 / 9,5 / 11,3 |
| transform | 13,1 | 46,4 / 61,4 / 75,8 |
| trong đó `fact_events` | 6,0 | 23,1 / 35,0 / 37,4 |
| score | 1,9 | 2,0 / 2,2 / 2,1 |
| marts | 3,5 | 3,9 / 6,4 / 4,9 |

`/dev/shm` phải tăng từ 64 lên 256 MB: hash join song song của PostgreSQL dùng vùng nhớ này.

### Airflow so với `make pipeline`
Năm giải, không có dữ liệu mới:

| | DAG | `make pipeline` |
|---|---|---|
| Thời gian, từng lần chạy | 132 / 179 / 104 giây | 176 / 119 / 107 giây |
| Đỉnh RAM, cộng mọi tiến trình | 1.353 MB | 459 MB |
| trong đó Airflow khi chưa chạy gì | 747 MB | 0 (đã tắt) |

- **Thời gian: không phân biệt được.** Cùng một cách chạy đã dao động gần gấp đôi giữa các lần, lớn hơn mọi
  chênh lệch giữa hai cách. Phần lớn thời gian là `transform` (75–143 giây trong DAG).
- **RAM: Airflow tốn thêm khoảng 0,9 GB**, chủ yếu vì ba service của nó luôn chạy. Số này lấy từ lần chạy thứ ba
  của mỗi cách, gồm cả swap. Hai lần đầu không tính swap, mà Docker đã đẩy khoảng 640 MB ra đó, nên bị bỏ.
- Với `make`, dbt và Python chạy trên macOS chứ không trong Docker, nên hai cột đo bằng hai công cụ khác nhau
  (RSS và cgroup). Coi đây là độ lớn, không phải con số chính xác.

**Cùng số.** Sau mỗi lần chạy, checksum mọi dòng và **mọi cột** của 22 bảng trong `core`, `features`, `marts`, cộng
số dòng ba bảng `raw`, giống hệt nhau. Không cột nào bị loại, vì các bảng này không chứa thời điểm chạy hay mã
run. Không so: 10 view, vì view không lưu dữ liệu; và `meta`, `ml.shot_predictions`, nơi mỗi lần chạy phải ghi
mã run mới (giá trị dự đoán được so qua `mart_match_shots`). Mỗi lần chạy lại: 0 file đăng ký, 0 trận nạp.

**Image** 2,36 GB, build và khởi động lần đầu 50 giây. Liệt kê file của cả 25 layer: `data/` và `models/` rỗng, không
có `.env`, `.joblib` hay file nguồn, và không tìm thấy ba bí mật của Airflow. Giá trị `POSTGRES_PASSWORD` có xuất
hiện, vì máy này đang dùng mật khẩu mẫu của `.env.example`, vốn đã công khai trong repo.

**Mô hình trong container.** `goallens_train` cho đúng `logreg-7a06c100e7bb`; registry và artifact không đổi.
`goallens model evaluate` bị từ chối: image có lệnh `git` nhưng không có repository, nên không ghi được commit của
code. Tên phiên bản chỉ phụ thuộc đầu vào, và `train` không so kết quả fit với artifact đã đăng ký, nên riêng lần chạy
này không chứng minh mô hình dựng lại được trên Linux.

**Trên Linux x86 (số của reviewer, builder không đo lại).** Reviewer train lại từ đầu: cùng phiên bản, log loss test
0,28068, tổng xG Premier League 949,82, khớp số trong [tài liệu M4](04_features_model.md). Đây là so kết quả, không so
từng byte của artifact. Reviewer cũng đã chạy Airflow ở đó với `AIRFLOW_UID=1000` và trigger bằng trang web.

## 5. Đọc code theo thứ tự

1. `airflow/dags/goallens_pipeline.py`: cả DAG trong một màn hình.
2. `docker-compose.yml`, khối `x-airflow`: cái gì lấy từ `.env`, cái gì bị ghi đè.
3. `docker/airflow/Dockerfile`: ba môi trường, và quyền sở hữu của code.
4. `Makefile`, `airflow-up`: sinh bí mật, `git archive` và `tar.umask`.
5. `tests/dags/test_dags.py`: những gì DAG không được phép đổi.
6. `mart_league_table.sql`: CTE `head_to_head`.
7. `assert_league_table_matches_official.sql`, rồi `tests/integration/test_official_table.py`.
8. `xg_note` trong `app/components/common.py`.

```bash
make airflow-up       # rồi mở http://localhost:8081 và bấm Trigger ở goallens_pipeline
make test-dags        # không cần database, không cần Docker
make airflow-down
```

## 6. Tự phá để hiểu

Mỗi dòng đã được chạy thật. Lỗi trong code được cài trên bản sao; phép thử hỏng dữ liệu và giữ lock chạy trên
một database tạm dựng từ fixture.

| Thử | Kết quả quan sát được |
|---|---|
| 1. `train` hoặc `experiment` đọc `SCOPE` | Test scope fail |
| 2. Bỏ luật đối đầu, hoặc tính đối đầu trên mọi trận | Build fixture fail |
| 3. Cho phép mùa đủ trận thiếu `tiebreak` | Test `tiebreak` fail |
| 4. Không đòi khai báo trận thiếu; cho khai báo trận đã nạp | `test_official_table.py` fail ở cả hai |
| 5. Cho qua bảng chính thức thiếu đội; không so thứ hạng | Cùng file đó fail |
| 6. Giữ cả đối thủ của đội `single_club` | Build fixture fail |
| 7. Đảo hai câu của `xg_note` | `test_model_page.py` fail |
| 8. Đảo `score_shots` và `build_marts`; bỏ `--trigger airflow`; thêm `evaluate` vào train; đặt lịch tuần; cho `transform` retry | `make test-dags` fail ở cả năm |
| 9. Bỏ điều kiện giải trong truy vấn penalty | `test_the_penalty_total_covers_only_the_training_scope` fail |
| 10. Sửa tỉ số trong `raw.matches`, chạy DAG | **Mọi task xanh.** `load` so nội dung trận với file nguồn, thấy khác và nạp lại, nên lỗi tự hết |
| 11. Sửa tỉ số trong file nguồn, chạy DAG | `transform` đỏ ở `assert_score_reconciles`, `score_shots` và `build_marts` không chạy, mart giữ nguyên, trang Data Quality nêu tên test |
| 12. Trả lại file, chạy DAG | Xanh, mart như cũ |
| 13. Giữ lock từ session khác, chạy DAG | `load_raw` đỏ ngay: `another goallens command is running; try again when it has finished`. Mart giữ nguyên |
| 14. Bỏ mọi biến Airflow khỏi `.env`, chạy `make up pipeline` | Chạy bình thường |
| 15. Trong container, bằng user của task (UID 50000 và 1000): thêm một DAG, sửa và xóa `transform.py` | Trước khi sửa: **làm được cả ba**, 225 trên 226 đường dẫn ghi được. Sau `a166ac2`: `Permission denied` cả ba |
| 16. `transform` có `skip_on_exit_code=1`; `build_marts` có `trigger_rule="all_done"`; `extract` có `SCOPE` riêng trong `env` | Trước `5536c8c`: 4 test DAG vẫn xanh ở cả ba. Nay `make test-dags` fail ở cả ba |

Reviewer cài thêm 7 lỗi mà 236 test lúc đó vẫn xanh. Nặng nhất: chỉ cần một giải thiếu trận là thứ hạng của
**mọi** giải không còn được so. Cả bảy nay đã có test (`17986af`).

## 7. Câu hỏi tự kiểm tra

**`make pipeline` đã đủ, thêm Airflow làm gì?**
Để thấy lịch sử, log từng bước và chạy tiếp từ bước hỏng. Nó cũng tốn thêm RAM và năm container, nên là phần tùy
chọn. Với một máy và dữ liệu đã ghim, `make` là đủ.

**Vì sao không viết mỗi model dbt thành một task Airflow?**
Khi đó phải ghi `dq_results` và giữ lock ở hai nơi. Kết quả từng model đã có trên trang Data Quality.

**Code trong image thuộc root, sao task vẫn sửa được?**
Vì quyền ghi còn đến từ nhóm. User của Airflow có UID nào cũng thuộc nhóm root, và file có quyền 664. Phải thử ghi
bằng chính user đó; nhìn chủ sở hữu thì không thấy lỗi.

**Vì sao không retry `transform`?**
Nó fail vì dữ liệu sai hoặc code sai. Chạy lại chỉ cho cùng lỗi, chậm hơn.

**Nếu ai đó chạy `make load` giữa `transform` và `score_shots` của DAG?**
Được phép, vì lock đã nhả. `score` chấm theo lần build core gần nhất, còn `marts` từ chối nếu mô hình chưa chấm lần
build đó. Dashboard báo rằng cần transform lại.

**Vì sao không so xG giữa các giải?**
Khác biệt có thể đến từ bóng đá hoặc từ mô hình chưa từng thấy giải đó. Chưa đo thì không kết luận được.

**Chọn ngưỡng incremental trước khi đo để làm gì?**
Để số đo quyết định. Chọn sau thì luôn tìm được ngưỡng ủng hộ điều mình muốn làm.
