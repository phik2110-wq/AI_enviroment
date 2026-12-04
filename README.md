# Urban GreenEye AI

Chạy: `streamlit run app.py`

## Cấu trúc
- `app.py` — điểm vào: cấu hình trang, định tuyến menu
- `assets/style.css` — toàn bộ CSS (giữ nguyên giao diện cũ)
- `greeneye/config.py` — secrets, hằng số
- `greeneye/db.py` — Supabase Postgres + Storage
- `greeneye/security.py` — PIN, khóa khi sai, giới hạn tần suất, nhật ký
- `greeneye/ai_vision.py` — AI phân tích ảnh + lưới an toàn
- `greeneye/ai_chat.py`, `local_info.py` — chatbot và dữ liệu địa phương (tự điền)
- `greeneye/reports.py` — nghiệp vụ báo cáo, AI chạy nền, chống trùng, Telegram
- `greeneye/accounts.py` — đăng ký/đăng nhập (tên đăng nhập + mật khẩu, băm PBKDF2)
- `greeneye/version.py` — phiên bản, nhật ký cập nhật, bản quyền (sửa tại đây)
- `greeneye/pages/` — mỗi trang một file

## Cài đặt
1. Chạy `upgrade_schema.sql` trong Supabase SQL Editor (app vẫn chạy nếu chưa chạy, nhưng các tính năng mới sẽ tắt).
2. Điền Secrets theo `.streamlit/secrets.toml.example` (PIN không còn nằm trong code).
3. Lấy logo từ app cũ: `python tools/extract_logo.py duong_dan/app_cu.py` (tạo `logo.png`), hoặc tự đặt `logo.png` cạnh `app.py`. Không có logo thì sidebar hiện chữ UG.
4. Đẩy lên GitHub, trên Streamlit Cloud chọn Main file path là `app.py`.

## Phân quyền
Vai trò: Người dân < Đội dọn dẹp < Nhân viên kiểm duyệt < Quản trị viên.
1. Đăng ký tài khoản của bạn trong app.
2. Vào "Tài khoản & điểm của tôi" > "Dành cho chủ hệ thống", nhập `ADMIN_PIN` để thành quản trị viên.
3. Vào Quản trị > "Phân quyền nhân sự" để cấp vai trò cho người khác.
