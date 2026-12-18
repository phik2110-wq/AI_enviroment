'use client';
import { useState } from 'react';

const STEPS = [['📨', 'Đã gửi'], ['🤖', 'AI duyệt'], ['🚧', 'Đang dọn'], ['🧹', 'Đã dọn']];
const STEP_OF = { 'Đang xử lý': 0, 'Lỗi AI': 0, 'Đã duyệt': 1, 'Đang dọn': 2, 'Chờ xác minh dọn': 2, 'Đã dọn': 3 };
const NOTE = { 'Spam/Từ chối': 'Báo cáo chưa được chấp nhận (chưa thấy rác rõ ràng trong ảnh).', 'Cần xem lại': 'Nhân viên đang xem lại ảnh của bạn.' };
const fmt = (s) => (s ? new Date(s).toLocaleString('vi-VN', { timeZone: 'Asia/Ho_Chi_Minh' }) : 'Chưa rõ');

export default function TrackPage() {
  const [code, setCode] = useState(''); const [r, setR] = useState(null); const [err, setErr] = useState(''); const [busy, setBusy] = useState(false);
  async function go(e) {
    e.preventDefault(); setErr(''); setR(null); setBusy(true);
    const d = await fetch('/api/track?code=' + encodeURIComponent(code)).then((x) => x.json()).catch(() => ({}));
    if (d.ok) setR(d); else setErr(d.message || 'Có lỗi xảy ra.');
    setBusy(false);
  }
  const step = r ? STEP_OF[r.status] : undefined;
  return (
    <div className="card">
      <h2>🔎 Tra cứu tiến độ báo cáo</h2>
      <form onSubmit={go}>
        <label>Mã báo cáo<input value={code} onChange={(e) => setCode(e.target.value.toUpperCase())} placeholder="Ví dụ: QL-A1B2C3" /></label>
        <button className="btn" disabled={busy || !code}>🔍 Tra cứu</button>
      </form>
      {err && <p className="err">{err}</p>}
      {r && (
        <div className="result">
          <h3>📋 Báo cáo #{r.code}</h3>
          <div className="row"><span>🕒 Gửi lúc</span><b>{fmt(r.created_at)}</b></div>
          <div className="row"><span>📍 Vị trí</span><b>{r.location || 'Chưa có'}</b></div>
          <div className="row"><span>📌 Trạng thái</span><b>{r.status}</b></div>
          {step !== undefined ? (
            <div className="steps">{STEPS.map(([i, l], k) => <div key={l} className={'step ' + (k < step ? 'done' : k === step ? 'current' : '')}><div className="dot">{i}</div>{l}</div>)}</div>
          ) : <p className="info">{NOTE[r.status] || r.status}</p>}
          {r.status === 'Đã dọn' && r.cleanup_image && <><p className="ok">✅ Đã dọn xong lúc {fmt(r.cleaned_at)}</p><img className="preview" src={r.cleanup_image} alt="Ảnh sau khi dọn" /></>}
        </div>
      )}
    </div>
  );
}
