'use client';
import { useState } from 'react';
import Link from 'next/link';
import dynamic from 'next/dynamic';
import useMe from '@/components/useMe';

const PickMap = dynamic(() => import('@/components/PickMap'), { ssr: false });

// Nén ảnh ngay trên trình duyệt (Vercel giới hạn ~4.5MB mỗi yêu cầu)
async function shrink(file, max = 1400) {
  const bmp = await createImageBitmap(file, { imageOrientation: 'from-image' });
  const scale = Math.min(1, max / Math.max(bmp.width, bmp.height));
  const c = document.createElement('canvas');
  c.width = Math.round(bmp.width * scale); c.height = Math.round(bmp.height * scale);
  c.getContext('2d').drawImage(bmp, 0, 0, c.width, c.height);
  return new Promise((res) => c.toBlob(res, 'image/jpeg', 0.85));
}

export default function ReportPage() {
  const me = useMe();
  const [file, setFile] = useState(null); const [preview, setPreview] = useState('');
  const [desc, setDesc] = useState(''); const [loc, setLoc] = useState('');
  const [pos, setPos] = useState(null); const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState(null);

  if (me === undefined) return <p className="muted">Đang tải...</p>;
  if (!me) return <div className="card"><p>Bạn cần đăng nhập để gửi báo cáo.</p><Link className="btn" href="/login">Đăng nhập / Đăng ký</Link></div>;

  function pickFile(e) { const f = e.target.files?.[0]; if (!f) return; setFile(f); setPreview(URL.createObjectURL(f)); }
  function gps() {
    if (!navigator.geolocation) return setMsg({ ok: false, text: 'Trình duyệt không hỗ trợ GPS.' });
    navigator.geolocation.getCurrentPosition((p) => setPos([p.coords.latitude, p.coords.longitude]),
      () => setMsg({ ok: false, text: 'Không lấy được vị trí. Hãy cho phép truy cập vị trí hoặc bấm bản đồ.' }), { enableHighAccuracy: true, timeout: 15000 });
  }
  async function submit(e) {
    e.preventDefault(); setMsg(null);
    if (!file) return setMsg({ ok: false, text: 'Vui lòng chọn ảnh hiện trường.' });
    if (!pos) return setMsg({ ok: false, text: 'Vui lòng chọn vị trí trên bản đồ.' });
    setBusy(true);
    try {
      const blob = await shrink(file);
      const fd = new FormData();
      fd.set('image', blob, 'photo.jpg'); fd.set('description', desc); fd.set('location', loc);
      fd.set('latitude', pos[0]); fd.set('longitude', pos[1]);
      const res = await fetch('/api/reports', { method: 'POST', body: fd });
      const d = await res.json().catch(() => ({}));
      if (d.ok) { setMsg({ ok: true, text: `✅ Đã nhận báo cáo #${d.code}! Hãy lưu mã này để tra cứu tiến độ.` }); setFile(null); setPreview(''); setDesc(''); setLoc(''); setPos(null); }
      else setMsg({ ok: false, text: d.message || 'Không gửi được báo cáo.' });
    } catch { setMsg({ ok: false, text: 'Không xử lý được ảnh này, hãy thử ảnh khác.' }); }
    setBusy(false);
  }
  return (
    <form className="card" onSubmit={submit}>
      <h2>📷 Gửi báo cáo môi trường</h2>
      <p className="info">👤 Đang đăng nhập: <b>{me.user.display_name}</b>. Báo cáo hợp lệ sẽ được cộng điểm.</p>
      <label>Ảnh hiện trường *<input type="file" accept="image/*" onChange={pickFile} /></label>
      {preview && <img src={preview} alt="" className="preview" />}
      <label>Mô tả *<textarea rows={3} value={desc} onChange={(e) => setDesc(e.target.value)} placeholder="Ví dụ: Có nhiều túi rác bên lề đường..." /></label>
      <h3>📍 Chọn vị trí trên bản đồ *</h3>
      <button type="button" className="btn ghost" onClick={gps}>📡 Dùng GPS của tôi</button>
      <PickMap value={pos} onPick={(a, b) => setPos([a, b])} />
      {pos && <p className="ok">📍 Đã chọn: {pos[0].toFixed(6)}, {pos[1].toFixed(6)}</p>}
      <label>Địa chỉ / ghi chú vị trí *<input value={loc} onChange={(e) => setLoc(e.target.value)} placeholder="Ví dụ: Đường..., phường..., TP..." /></label>
      {msg && <p className={msg.ok ? 'ok' : 'err'}>{msg.text}</p>}
      <button className="btn" disabled={busy}>{busy ? 'Đang gửi...' : '🚀 Gửi báo cáo'}</button>
    </form>
  );
}
