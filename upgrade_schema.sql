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
