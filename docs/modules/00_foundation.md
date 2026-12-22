# M0: Nền tảng dự án

## 1. Bài toán

Trước khi có dữ liệu, dự án cần trả lời được: *người khác clone về có chạy được giống hệt không?*
Thiếu phần này, lỗi "chạy được trên máy tôi" sẽ lẫn với lỗi thật của pipeline.

M0 đảm bảo bốn điều: cùng phiên bản thư viện, cùng phiên bản database, cùng cấu trúc database, và
một cách tự động để kiểm tra cả ba.

## 2. Bản đồ

```text
.env ──► Docker Compose ──► PostgreSQL 16
  │                              ▲
  └────► config.py ──► engine.py ┤
                           ▲     │
              migrations/env.py ─┘ tạo schema meta, raw, ml
                           ▲
              tests/integration/conftest.py (dùng database riêng: goallens_test)
```

| File | Vai trò |
|---|---|
| `pyproject.toml`, `uv.lock` | Khai báo thư viện và khóa phiên bản chính xác |
| `docker-compose.yml` | Chạy PostgreSQL |
| `.env.example` | Mẫu cấu hình, không chứa bí mật thật |
| `src/goallens/config.py` | Đọc và kiểm tra cấu hình |
| `src/goallens/db/engine.py` | Tạo kết nối database |
| `migrations/` | Lịch sử thay đổi cấu trúc database |
| `Makefile` | Tên ngắn cho các lệnh hay dùng |
| `.github/workflows/ci.yml` | Tự chạy lint, migration và test trên GitHub |

## 3. Công nghệ và phương pháp

### uv và lock file
- **Là gì:** công cụ quản lý thư viện Python. `pyproject.toml` ghi khoảng phiên bản chấp nhận được,
  `uv.lock` ghi phiên bản chính xác của mọi thư viện, kể cả thư viện gián tiếp.
- **Vì sao chọn:** `uv sync --locked` báo lỗi nếu lock file lệch với `pyproject.toml`, nên máy bạn và
  CI luôn cài giống nhau.
- **Phương án khác:** `pip` với `requirements.txt` quen thuộc hơn nhưng không tự khóa thư viện gián
  tiếp. Poetry làm được việc tương tự.

### Docker Compose
- **Là gì:** mô tả các dịch vụ cần chạy bằng một file YAML.
- **Vì sao chọn:** không phải cài PostgreSQL vào máy, và ai cũng dùng đúng bản 16.
- **Chi tiết đáng chú ý:**
  - `127.0.0.1:` trước số cổng: chỉ máy bạn truy cập được database.
  - `healthcheck` cùng `--wait`: container "đã chạy" chưa có nghĩa PostgreSQL "đã sẵn sàng". Thiếu
    bước này, `make migrate` ngay sau `make up` có thể lỗi ngẫu nhiên.
  - `volumes`: dữ liệu còn nguyên sau `make down`.

### Cấu hình qua biến môi trường (pydantic-settings)
- **Phương pháp:** cùng một code chạy ở mọi nơi, chỉ biến môi trường khác nhau.
- **Fail fast:** cấu hình sai thì dừng ngay lúc khởi động, không đợi đến giữa pipeline.
  - Mật khẩu không có giá trị mặc định.
  - Commit SHA phải đủ 40 ký tự. Tên nhánh như `master` bị từ chối, vì nội dung nhánh thay đổi theo
    thời gian và làm mất khả năng tái lập.
- **`SecretStr`:** mật khẩu không hiện ra khi in hoặc ghi log đối tượng cấu hình.
- **`CompetitionSeason`:** luôn đi theo cặp, vì StatsBomb dùng chung `season_id` cho nhiều giải.

### Alembic (migration)
- **Là gì:** quản lý phiên bản cho cấu trúc database, giống Git cho code. Bảng `alembic_version` ghi
  database đang ở phiên bản nào.
- **Vì sao dùng từ đầu:** schema chắc chắn sẽ thay đổi. Sửa tay trong database thì người khác không
  thể làm lại.
- **Phân quyền:** Alembic chỉ tạo `meta`, `raw`, `ml`. dbt sẽ tự tạo `staging`, `core`, `features`,
  `marts`. Hai công cụ cùng sửa một bảng sẽ ghi đè lẫn nhau.

### Test hai tầng
- **Unit test:** không cần database, chạy trong chưa đến một giây.
- **Integration test:** dùng PostgreSQL thật, vì sau này dự án phụ thuộc vào JSONB, COPY và
  transaction. SQLite không mô phỏng đúng những thứ này.
- **Database riêng:** test tạo `goallens_test` rồi xóa khi xong, nên không bao giờ đụng dữ liệu thật.

### Ruff, pre-commit và CI
- Ruff kiểm tra lỗi và định dạng code. Pre-commit chạy ruff trước mỗi commit.
- CI chạy lại mọi thứ trên máy sạch của GitHub, vì pre-commit có thể bị bỏ qua.

## 4. Đọc code theo thứ tự

1. `Makefile`: xem có những lệnh nào.
2. `docker-compose.yml`: lệnh `make up` tạo ra gì.
3. `src/goallens/config.py`: giá trị trong `.env` thành đối tượng Python thế nào.
4. `migrations/env.py` rồi `migrations/versions/0001_create_schemas.py`.
5. `tests/integration/conftest.py`: vòng đời của database test.

## 5. Tự phá để hiểu

| Thử | Kết quả mong đợi | Bài học |
|---|---|---|
| `SCOPE=27 make migrate` | Lỗi yêu cầu dạng `competition_id:season_id` | Fail fast |
| `STATSBOMB_COMMIT_SHA=master make migrate` | Lỗi định dạng SHA | Ghim phiên bản dữ liệu |
| Chạy `make migrate` hai lần | Lần hai không làm gì | Migration được ghi nhớ |
| `make down`, `make up`, rồi `make test` | Vẫn pass, database vẫn còn | Volume giữ dữ liệu |

## 6. Câu hỏi tự kiểm tra

**Vì sao cần cả `pyproject.toml` lẫn `uv.lock`?**
File đầu nói dự án *chấp nhận* gì, file sau nói đã *dùng chính xác* gì.

**Healthcheck giải quyết lỗi gì?**
Race condition: chương trình kết nối trước khi PostgreSQL sẵn sàng.

**Vì sao không gọi `create_all()` của SQLAlchemy cho nhanh?**
Nó chỉ tạo bảng còn thiếu. Nó không sửa bảng đã có và không lưu lịch sử thay đổi.

**Vì sao `downgrade` không dùng `CASCADE`?**
Để database từ chối xóa schema còn dữ liệu, thay vì xóa sạch trong im lặng.

**Vì sao integration test không dùng database chính?**
Test phải được phép xóa và tạo lại mọi thứ mà không gây mất dữ liệu.
