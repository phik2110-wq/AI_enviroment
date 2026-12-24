'use client';
import { useState } from 'react';
import Banner from '@/components/Banner';
import useMe from '@/components/useMe';
import { shrink } from '@/lib/client';

const CATS = ['🐞 Báo lỗi trang web', '💡 Góp ý cải thiện', '📢 Phản ánh khác'];
const PAGES = ['Không rõ / toàn trang', '📷 Gửi báo cáo', '🔎 Tra cứu báo cáo', '🏅 Tài khoản & điểm của tôi', '💬 Chat với AI về các loại rác', '📝 Phản ánh & báo lỗi', '🧹 Đội dọn dẹp nhận nhiệm vụ', '✅ Danh sách đã dọn', '🗺️ Bản đồ điểm nóng', '🏆 Bảng xếp hạng tích điểm', '📈 Thống kê & xuất Excel', '🛡️ Báo cáo Spam & Xóa', '⚙️ Reset & Cài đặt AI'];

export default function FeedbackPage() {
  const me = useMe();
  const [f, setF] = useState({ name: me?.user?.display_name || '', category: CATS[0], page: PAGES[0], message: '', contact: '' });
  const [file, setFile] = useState(null); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState(null);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  async function submit(e) {
    e.preventDefault(); setMsg(null); setBusy(true);
    const fd = new FormData(); Object.entries(f).forEach(([k, v]) => fd.set(k, v));
    try { if (file) fd.set('image', await shrink(file), 'screenshot.jpg'); } catch { setBusy(false); return setMsg({ k: 'err', t: 'Không xử lý được ảnh này, hãy thử ảnh khác.' }); }
    const d = await fetch('/api/feedback', { method: 'POST', body: fd }).then((r) => r.json()).catch(() => ({}));
    if (d.ok) { setMsg({ k: 'ok', t: '✅ Cảm ơn bạn! Phản ánh đã được gửi tới quản trị viên.' }); setF({ ...f, message: '', contact: '' }); setFile(null); e.target.reset?.(); }
    else setMsg({ k: 'err', t: d.message || 'Chưa gửi được phản ánh.' });
    setBusy(false);
  }
  return (
    <>
      <Banner icon="📝" title="Phản ánh & báo lỗi trang web" sub="Gặp lỗi hoặc có góp ý để ứng dụng tốt hơn? Hãy gửi cho chúng mình" />
      <form className="box" onSubmit={submit}>
        <div className="muted">Các mục có dấu * là bắt buộc.</div>
        <label>Tên của bạn *<input value={f.name} onChange={set('name')} placeholder="Nhập tên hoặc biệt danh" /></label>
        <label>Loại phản ánh *<select value={f.category} onChange={set('category')}>{CATS.map((c) => <option key={c}>{c}</option>)}</select></label>
        <label>Lỗi xảy ra ở mục nào?<select value={f.page} onChange={set('page')}>{PAGES.map((c) => <option key={c}>{c}</option>)}</select></label>
        <label>Nội dung *<textarea rows={6} maxLength={1500} value={f.message} onChange={set('message')} placeholder="Mô tả bạn đã làm gì, điều gì xảy ra và bạn mong muốn điều gì..." /></label>
        <label>Số điện thoại / email (không bắt buộc)<input value={f.contact} onChange={set('contact')} placeholder="Để chúng mình liên hệ lại nếu cần" /></label>
        <label>Ảnh chụp màn hình (không bắt buộc)<input type="file" accept="image/*" onChange={(e) => setFile(e.target.files?.[0] || null)} /></label>
        {msg && <div className={'alert ' + msg.k}>{msg.t}</div>}
        <button className="btn primary" disabled={busy}>{busy ? 'Đang gửi...' : '📨 Gửi phản ánh'}</button>
      </form>
    </>
  );
}
