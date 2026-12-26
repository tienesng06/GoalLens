# Kế hoạch public repository

Owner chốt ngày 2026-12-24. **Đã xong: repo public ngày 2026-12-26**, sau khi reviewer duyệt ở `a8f4e08`.

- Làm một lần, sau khi xong UI, ngay trước khi public.
- Không force-push, không sửa lịch sử repo cũ. Repo cũ đổi tên thành `goallens-private` và luôn private.
- Lịch sử sạch nằm ở một repo mới tên `goallens`. Lý do: force-push lên cùng repo vẫn có thể để lại commit cũ trên GitHub.

## Đã làm

1. **Viết lại lịch sử** bằng `git filter-repo` trên một bản `git clone --mirror`, chỉ giữ `main` và tag `v1.0`:
   - email cá nhân của owner và tác giả "Claude" đều thành tên của owner với địa chỉ noreply của GitHub;
   - xóa dòng `Co-Authored-By: Claude` và `Claude-Session:` ở hai commit `81acede` và `6c54ca6`.
2. **So với bản gốc:** 85 commit; tree, ngày, thứ tự và tiêu đề của từng commit giống hệt. Lời nhắn chỉ khác ở hai commit
   trên và ở bốn commit có nhắc mã commit khác, do filter-repo tự đổi mã.
3. **Quét mọi object**, kể cả tag và object không còn nhánh nào trỏ tới:

   | | Bản gốc | Bản sạch |
   |---|---|---|
   | Dòng chứa email cá nhân trong commit và tag | 141 | 0 |
   | Link phiên Claude | 2 | 0 |
   | Email cá nhân trong nội dung file | 0 | 0 |
   | Người ghi trong commit và tag | 3 | 1 |

4. **Sửa tài liệu** trong một commit: 35 mã commit cũ ở 11 file đổi sang mã mới, và các câu nói lịch sử còn giữ email.
   Commit nguồn của `feedback_UI.md` nằm ở nhánh không chuyển sang, nên thay bằng bản cherry-pick của nó, `8af819c`.
5. **Bảo mật:** `gitleaks` trên cả lịch sử mới ra 0 secret; cài một token giả vào repo khác thì nó báo. Đọc lại toàn bộ code
   ứng dụng, không thấy lỗ hổng khai thác được. `make lint` đạt, `make test` đạt 429 test.
6. **Push** đúng `main` và tag `v1.0` lên repo mới khi repo còn private.
7. **Tạo lại release `v1.0`** với đúng file `dbt_docs.html` cũ, sha256 khớp (`dd05ee5e…ab92e`).
8. **CI xanh** ở `a8f4e08`. Clone mới từ GitHub có 86 commit (85 commit cũ và commit sửa tài liệu ở bước 4), quét lại:
   0 email cá nhân, 0 link phiên Claude, một người ghi duy nhất.
9. **Reviewer duyệt** repo mới ở `a8f4e08`. Owner chuyển repo sang public ngày 2026-12-26; `goallens-private` vẫn private.
