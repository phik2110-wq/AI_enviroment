-- Bảng phản ánh & báo lỗi (chạy trong Supabase > SQL Editor; chạy lại nhiều lần cũng không sao)
create table if not exists feedbacks (
  id uuid primary key,
  created_at timestamptz default now(),
  sender_name text,
  contact text,
  category text,
  page_name text,
  message text,
  image_path text,
  status text default 'Mới'
);
alter table feedbacks enable row level security;
