'use client';
import { useState } from 'react';
import Banner from '@/components/Banner';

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
    <>
      <Banner icon="🔎" title="Tra cứu tiến độ báo cáo" sub="Nhập mã báo cáo bạn nhận được sau khi gửi" />
      <form className="box" onSubmit={go}>
        <label>Mã báo cáo<input value={code} onChange={(e) => setCode(e.target.value.toUpperCase())} placeholder="Ví dụ: QL-A1B2C3" /></label>
        <button className="btn primary" disabled={busy || !code}>🔍 Tra cứu</button>
      </form>
      {err && <div className="alert err">{err}</div>}
      {!r && !err && (
        <div className="profile-card"><div className="profile-card-title">💡 Mã báo cáo ở đâu?</div>
          <ul className="rule-list"><li>Mã có dạng <b>QL-A1B2C3</b>, hiện ngay sau khi bạn gửi báo cáo</li><li>Xem lại các mã của bạn ở mục <b>🏅 Tài khoản &amp; điểm của tôi</b></li></ul></div>
      )}
      {r && (
        <>
          <div className="profile-card">
            <div className="profile-card-title">📋 Báo cáo #{r.code}</div>
            <div className="info-row"><span>🕒 Gửi lúc</span><b>{fmt(r.created_at)}</b></div>
            <div className="info-row"><span>📍 Vị trí</span><b>{r.location || 'Chưa có'}</b></div>
            <div className="info-row"><span>📌 Trạng thái</span><b>{r.status}</b></div>
          </div>
          {step !== undefined ? (
            <div className="profile-card"><div className="profile-card-title">🚦 Tiến độ xử lý</div>
              <div className="steps">{STEPS.map(([i, l], k) => <div key={l} className={'step ' + (k < step ? 'done' : k === step ? 'current' : '')}><div className="step-dot">{i}</div>{l}</div>)}</div></div>
          ) : <div className="alert info">{NOTE[r.status] || r.status}</div>}
          {r.status === 'Đã dọn' && (
            <div className="profile-card"><div className="alert ok">✅ Đã dọn xong lúc {fmt(r.cleaned_at)}</div>
              {r.cleanup_image && <img className="preview" src={r.cleanup_image} alt="Ảnh sau khi dọn" />}</div>
          )}
        </>
      )}
    </>
  );
}
