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
