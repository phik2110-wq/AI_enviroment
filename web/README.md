# Urban GreenEye AI — bản Vercel (Next.js)

Dùng chung database Supabase với bản Streamlit: tài khoản, mật khẩu (PBKDF2), báo cáo và điểm đều tương thích.

## Đã có (giai đoạn 1 và 2)
Đăng ký/đăng nhập (giữ đăng nhập 30 ngày), gửi báo cáo kèm bản đồ/GPS, kiểm tra trùng ảnh và trùng vị trí (30 m),
AI Cloudflare phân tích chạy nền, tra cứu theo mã, bản đồ điểm nóng, bảng xếp hạng, hồ sơ và kích hoạt quản trị bằng ADMIN_PIN.

## Chưa có (giai đoạn 3 và 4)
Đội dọn dẹp nhận nhiệm vụ và AI xác minh ảnh sau dọn, thống kê/xuất Excel, kiểm duyệt spam, trang quản trị, chat AI, phản hồi.
Cũng chưa có: làm mờ mặt/biển số và cờ nghi vấn EXIF (cần xử lý ảnh nâng cao).

## Triển khai
1. Đẩy cả repo lên GitHub (thư mục này nằm trong `web/`).
2. Vercel > Add New Project > chọn repo > **Root Directory = `web`** > Framework: Next.js.
3. Settings > Environment Variables: điền theo `.env.example`.
4. Bấm Deploy. Supabase đã chạy `upgrade_schema.sql` từ trước nên không cần làm lại.

Chạy thử trên máy: `cd web && npm install && cp .env.example .env.local && npm run dev`.

## Lưu ý
- Hàm gửi báo cáo cần `maxDuration = 60`: gói Hobby của Vercel cho tối đa 60 giây, đủ cho AI.
- Ảnh được nén ngay trên trình duyệt (tối đa 1400 px) vì Vercel giới hạn ~4,5 MB mỗi yêu cầu.
- Giới hạn tần suất lưu trong bảng `audit_logs` vì serverless không giữ bộ nhớ.
