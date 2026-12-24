import fs from 'node:fs';
// Lấy logo cũ (logo.png ở gốc repo) đưa vào public/ khi build. Không có thì bỏ qua, giao diện tự dùng ảnh dự phòng.
for (const from of ['../logo.png', '../assets/logo.png', './logo.png']) {
  try { if (fs.existsSync(from)) { fs.mkdirSync('public', { recursive: true }); fs.copyFileSync(from, 'public/logo.png'); console.log('Đã sao chép logo từ', from); break; } } catch {}
}
