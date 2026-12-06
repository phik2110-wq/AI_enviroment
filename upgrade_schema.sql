-- Chạy trong Supabase > SQL Editor (an toàn khi chạy lại nhiều lần)
alter table reports add column if not exists code text;
alter table reports add column if not exists image_hash text;
alter table reports add column if not exists waste_category text;
alter table reports add column if not exists urgency text;
alter table reports add column if not exists ai_feedback text;   -- 'dung' | 'sai'
alter table reports add column if not exists claimed_at timestamptz;

create index if not exists reports_code_idx on reports (code);
create index if not exists reports_hash_idx on reports (image_hash);

-- Nhật ký thao tác của quản trị/nhân viên/đội
create table if not exists audit_logs (
  id uuid primary key default gen_random_uuid(),
  created_at timestamptz not null default now(),
  actor text,
  action text,
  target text,
  detail text
);
alter table audit_logs enable row level security;  -- chỉ service key ghi/đọc được

-- Điền mã cho báo cáo cũ
update reports
set code = 'QL-' || upper(substr(replace(id::text, '-', ''), 1, 6))
where code is null;


-- ===== Tài khoản người dùng (đăng ký bằng tên đăng nhập + mật khẩu) =====
create table if not exists app_users (
  id uuid primary key,
  username text not null unique,          -- luôn chữ thường
  display_name text not null,
  pw_hash text not null,                  -- PBKDF2-SHA256, không lưu mật khẩu gốc
  is_active boolean not null default true,
  created_at timestamptz not null default now(),
  last_login_at timestamptz
);
alter table app_users enable row level security;  -- chỉ service/secret key truy cập được

alter table reports add column if not exists user_id uuid;
alter table reports add column if not exists reporter_username text;
create index if not exists reports_reporter_username_idx on reports (reporter_username);


-- ===== Phân quyền theo vai trò + giữ đăng nhập =====
alter table app_users add column if not exists role text not null default 'user';  -- user | cleaner | staff | admin

create table if not exists login_sessions (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null,
  token_hash text not null unique,        -- chỉ lưu bản băm SHA-256 của mã trong cookie
  created_at timestamptz not null default now(),
  expires_at timestamptz not null
);
alter table login_sessions enable row level security;
create index if not exists login_sessions_user_idx on login_sessions (user_id);


-- ===== AI xác minh dọn dẹp, làm mờ riêng tư, ảnh nghi vấn, ước lượng khối lượng =====
alter table reports add column if not exists photo_flags text;          -- cờ nghi vấn ảnh báo cáo (JSON)
alter table reports add column if not exists privacy_note text;         -- kết quả làm mờ mặt/biển số
alter table reports add column if not exists waste_volume text;         -- Ít | Vừa | Nhiều | Rất nhiều
alter table reports add column if not exists equipment text;            -- gợi ý dụng cụ, phương tiện
alter table reports add column if not exists cleanup_image_hash text;
alter table reports add column if not exists cleanup_ai_json text;
alter table reports add column if not exists cleanup_check text;        -- tu_dong_dat | nhan_vien_dat | cho_xac_minh | tu_choi
alter table reports add column if not exists cleanup_review_note text;
create index if not exists reports_cleanup_hash_idx on reports (cleanup_image_hash);

-- Trạng thái mới "Chờ xác minh dọn": nếu bảng có ràng buộc kiểm tra cũ thì gỡ để cho phép
alter table reports drop constraint if exists reports_status_check;
