'use client';
import { useState } from 'react';
import dynamic from 'next/dynamic';
import useMe from '@/components/useMe';

const PickMap = dynamic(() => import('@/components/PickMap'), { ssr: false });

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
  const [pos, setPos] = useState(null); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState(null);
  if (!me) return null;

  function pickFile(e) { const f = e.target.files?.[0]; if (!f) return; setFile(f); setPreview(URL.createObjectURL(f)); }
  function gps() {
    if (!navigator.geolocation) return setMsg({ k: 'err', t: 'Trình duyệt không hỗ trợ GPS.' });
    navigator.geolocation.getCurrentPosition((p) => setPos([p.coords.latitude, p.coords.longitude]),
      () => setMsg({ k: 'err', t: 'Không lấy được vị trí. Hãy cho phép truy cập vị trí hoặc bấm bản đồ.' }), { enableHighAccuracy: true, timeout: 15000 });
  }
  async function submit(e) {
    e.preventDefault(); setMsg(null);
    if (!file) return setMsg({ k: 'err', t: '⚠️ Vui lòng chọn ảnh hiện trường.' });
    if (!pos) return setMsg({ k: 'err', t: '⚠️ Vui lòng chọn vị trí trên bản đồ.' });
    setBusy(true);
    try {
      const fd = new FormData();
      fd.set('image', await shrink(file), 'photo.jpg'); fd.set('description', desc); fd.set('location', loc);
      fd.set('latitude', pos[0]); fd.set('longitude', pos[1]);
      const d = await fetch('/api/reports', { method: 'POST', body: fd }).then((r) => r.json()).catch(() => ({}));
      if (d.ok) { setMsg({ k: 'ok', t: `✅ Đã nhận báo cáo #${d.code}! Hãy lưu mã này để tra cứu tiến độ ở mục 🔎 Tra cứu báo cáo. AI sẽ phân tích và chuyển cho đội dọn dẹp khi được duyệt.` }); setFile(null); setPreview(''); setDesc(''); setLoc(''); setPos(null); }
      else setMsg({ k: 'err', t: d.message || 'Không gửi được báo cáo.' });
    } catch { setMsg({ k: 'err', t: 'Không xử lý được ảnh này, hãy thử ảnh khác.' }); }
    setBusy(false);
  }
  return (
    <form className="box" onSubmit={submit}>
      <div className="page-sub">📷 Gửi báo cáo môi trường</div>
      <div className="muted">Vui lòng điền đầy đủ các mục có dấu * trước khi gửi.</div>
      <div className="alert info">👤 Đang đăng nhập: <b>{me.user.display_name}</b>. Báo cáo hợp lệ sẽ được cộng điểm vào tài khoản này.</div>
      <label>Ảnh hiện trường *<input type="file" accept="image/*" onChange={pickFile} /></label>
      {preview && <img src={preview} alt="" className="preview" />}
      <label>Mô tả *<textarea rows={3} value={desc} onChange={(e) => setDesc(e.target.value)} placeholder="Ví dụ: Có nhiều túi rác bên lề đường..." /></label>
      <h3>📍 Chọn vị trí trên bản đồ *</h3>
      <div className="muted">Bấm vào bản đồ để đánh dấu đúng vị trí có rác, hoặc dùng GPS điện thoại.</div>
      <button type="button" className="btn ghost" onClick={gps}>📡 Dùng GPS điện thoại của tôi</button>
      <PickMap value={pos} onPick={(a, b) => setPos([a, b])} />
      {pos && <div className="alert ok">📍 Đã chọn: {pos[0].toFixed(6)}, {pos[1].toFixed(6)}</div>}
      <label>Địa chỉ / ghi chú vị trí *<input value={loc} onChange={(e) => setLoc(e.target.value)} placeholder="Ví dụ: Đường..., phường..., TP..." /></label>
      {msg && <div className={'alert ' + msg.k}>{msg.t}</div>}
      <button className="btn primary" disabled={busy}>{busy ? 'Đang gửi...' : '🚀 Gửi báo cáo'}</button>
    </form>
  );
}
