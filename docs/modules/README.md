# Tài liệu theo module

Mục đích: đọc để hiểu lại dự án theo hướng reverse engineering, đi từ hệ thống đã chạy ngược về
lý do nó được xây như vậy. Mỗi milestone có một file, viết sau khi code của milestone đó đã chạy
và có test.

| File | Nội dung | Trạng thái |
|---|---|---|
| [00_foundation.md](00_foundation.md) | Môi trường, PostgreSQL, cấu hình, migration, test, CI | Xong |
| [01_extract_raw.md](01_extract_raw.md) | Tải dữ liệu theo commit, nạp raw theo trận, sổ sách run, drift | Xong |
| [02_staging_core.md](02_staging_core.md) | dbt staging và core, số phút thi đấu, gắn cờ dữ liệu, `dq_results` | Xong |
| [03_marts_dashboard.md](03_marts_dashboard.md) | Marts, đối chiếu bảng chính thức, khung của dashboard | Xong |
| [04_features_model.md](04_features_model.md) | Feature, mô hình xG, đánh giá trên tập test, registry, chấm điểm theo lô | Xong |
| [05_airflow_leagues.md](05_airflow_leagues.md) | Thêm bốn giải 2015/16, đo hiệu năng, Airflow | Xong |
| [06_delivery.md](06_delivery.md) | Giao diện tối, logo, README, quyết định thiết kế, bài phân tích | Xong |
| [07_dashboard_ui.md](07_dashboard_ui.md) | Giao diện sau M6: ô chọn, câu chữ sinh từ số, điện thoại | Xong |

## Cấu trúc chung của mỗi file

1. **Bài toán:** module giải quyết vấn đề gì, thiếu nó thì hỏng ở đâu.
2. **Bản đồ:** các file liên quan và luồng chạy.
3. **Công nghệ và phương pháp:** là gì, vì sao chọn, phương án đã loại, đánh đổi.
4. **Đọc code theo thứ tự:** nên mở file nào trước, chú ý điều gì.
5. **Tự phá để hiểu:** thí nghiệm nhỏ kèm kết quả mong đợi.
6. **Câu hỏi tự kiểm tra:** gồm câu có thể gặp khi phỏng vấn, có đáp án.

## Ảnh và nguồn dữ liệu

<img src="../../app/assets/statsbomb_logo.png" alt="StatsBomb" width="200">

Data: [StatsBomb Open Data](https://github.com/statsbomb/open-data). Ảnh trong `img/` chụp ở M3 và M4, trước M6,
nên chưa có logo, giao diện tối và còn giao diện tiếng Việt. Ảnh mới nằm ở [docs/img](../img).
