# Kế hoạch public repository

Owner chốt ngày 2026-12-24. **Chưa thực hiện.**

- Làm một lần, sau khi xong UI, ngay trước khi public.
- Không force-push repo hiện tại.

## Kế hoạch public

Chuẩn bị public repo. Không sửa hay force-push repo hiện tại. Dừng chờ owner trước khi đổi tên, tạo repo và public.

1. Clone --mirror đầy đủ (không shallow) ra thư mục tạm, dùng git filter-repo trên bản đó:
   - mailmap: email thật của owner và noreply@anthropic.com đều thành địa chỉ noreply GitHub của owner;
   - xóa các dòng "Co-Authored-By: Claude" và "Claude-Session:" trong lời nhắn commit.
2. Kiểm: số commit và tree của từng commit giống bản gốc; quét mọi object, kể cả tag: 0 email thật, 0 link phiên.
   Chạy cùng phép quét trên bản gốc, phải ra lớn hơn 0.
3. Dùng commit-map của filter-repo để sửa mã commit cũ trong docs/ và reports/evaluation.md, trong một commit mới.
   Sửa câu trong handoff nói lịch sử còn email và link phiên.
   Sửa cả hai chỗ ghi quyết định cũ là giữ nguyên lịch sử: docs/plans/m6.md (hai câu ở phần bảo mật và phần quyết định
   của owner) và docs/modules/06_delivery.md (dòng 'Email và link phiên Claude trong lịch sử'). Tìm theo nội dung, vì số
   dòng có thể đã đổi.
4. Owner đổi tên repo cũ thành goallens-private (vẫn private), rồi tạo repo goallens mới, private. Push main và tag,
   tạo lại release với đúng file dbt_docs.html cũ (so sha256). CI phải xanh.
5. Reviewer quét repo mới. Đạt thì owner tự chuyển public.
