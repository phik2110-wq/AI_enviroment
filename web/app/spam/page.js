'use client';
import { useState } from 'react';
import Banner from '@/components/Banner';
import RoleGate from '@/components/RoleGate';
import useReports from '@/components/useReports';
import { api } from '@/lib/client';
import { fmtVN, parseJson } from '@/lib/util';

function Verify({ r, act }) {
  const d = parseJson(r.cleanup_ai_json); const [reason, setReason] = useState('');
  return (
    <div className="cleanup-report-card">
      <b>#{r.code}</b> • 👷 {r.assigned_team || 'Chưa rõ'} • 📍 {r.location || ''}
      <div className="cols2">
        <div><div className="small">Ảnh trước khi dọn</div><img className="preview" src={r.image_url} alt="" /></div>
        <div><div className="small">Ảnh sau khi dọn</div>{r.cleanup_image_path ? <img className="preview" src={r.cleanup_image_url} alt="" /> : <div className="muted">Không tải được ảnh sau dọn.</div>}</div>
      </div>
      {(d.reasons?.length ? d.reasons : ['Cần nhân viên xem lại']).map((x) => <div className="alert info" key={x}>{x}</div>)}
      {d.ai?.note && <div className="small">🤖 AI: {d.ai.note}</div>}
      {r.cleanup_note && <div className="small">📝 Ghi chú của đội: {r.cleanup_note}</div>}
      <label>Lý do (nếu trả về)<input value={reason} onChange={(e) => setReason(e.target.value)} placeholder="Ví dụ: Vẫn còn túi rác bên trái" /></label>
      <div className="cols2">
        <button className="btn primary" onClick={() => act({ action: 'verify_ok', id: r.id })}>✅ Đã sạch, xác nhận</button>
        <button className="btn ghost" onClick={() => act({ action: 'verify_no', id: r.id, reason })}>↩️ Chưa sạch, trả về đội</button>
      </div>
    </div>
  );
}

function Page() {
  const [verify, lv] = useReports('Chờ xác minh dọn'), [review, lr] = useReports('Cần xem lại'), [spam, ls] = useReports('Spam/Từ chối');
  const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false);
  async function act(body) { setBusy(true); const d = await api('/api/manage/action', body); setMsg(d.message || ''); await Promise.all([lv(), lr(), ls()]); setBusy(false); }
  return (
    <>
      <Banner icon="🛡️" title="Báo cáo Spam & Xóa" sub="Xác minh, xem lại và xử lý báo cáo bị từ chối" />
      {msg && <div className="alert info">{msg}</div>}
      {busy && <div className="muted">Đang xử lý...</div>}

      {verify && verify.length > 0 && (
        <>
          <h2>🧐 Xác minh dọn dẹp</h2>
          <div className="muted">Đội báo đã dọn nhưng AI hoặc kiểm tra ảnh chưa thể tự xác nhận. So sánh ảnh trước và sau rồi quyết định.</div>
          {verify.map((r) => <Verify key={r.id} r={r} act={act} />)}
        </>
      )}

      {review && review.length > 0 && (
        <>
          <h2>🔎 Cần nhân viên xem lại</h2>
          <div className="muted">AI chưa chắc chắn về các ảnh này. Hãy xem ảnh rồi quyết định.</div>
          {review.map((r) => (
            <div className="cleanup-report-card" key={r.id}>
              <div><b>Mã:</b> #{r.code} • 🕒 {fmtVN(r.created_at)}</div>
              <div><b>Người gửi:</b> {r.reporter_name}</div>
              {r.ai_result && <div>🤖 {r.ai_result}</div>}
              <img className="preview" src={r.image_url} alt="" />
              <button className="btn primary" onClick={() => act({ action: 'review_ok', id: r.id })}>✅ Đây là rác, duyệt</button>
              <button className="btn ghost" onClick={() => act({ action: 'review_no', id: r.id })}>🚫 Không phải rác, từ chối</button>
              <button className="btn ghost" onClick={() => confirm('Xóa báo cáo này?') && act({ action: 'delete', id: r.id })}>🗑️ Xóa báo cáo này</button>
            </div>
          ))}
        </>
      )}

      <h2>🚫 Spam / Từ chối</h2>
      <div className="muted">Báo cáo Spam/Từ chối nên được xóa sau 7 ngày, gồm cả ảnh và dữ liệu.</div>
      {spam === null ? <p>Đang tải...</p> : spam.length === 0 ? <div className="alert ok">Không có báo cáo Spam.</div> : (
        <>
          <button className="btn ghost" onClick={() => confirm(`Xóa toàn bộ ${spam.length} báo cáo Spam?`) && act({ action: 'spam_delete_all' })}>🗑️ Xóa toàn bộ Spam ngay</button>
          <button className="btn ghost" onClick={() => act({ action: 'reanalyze', from: 'Spam/Từ chối' })}>🤖 Cho AI phân tích lại các báo cáo này (tối đa 5)</button>
          {spam.map((r) => {
            const ai = parseJson(r.ai_raw_json);
            return (
              <div className="cleanup-report-card" key={r.id}>
                <div><b>Mã:</b> #{r.code}</div>
                <div><b>Người gửi:</b> {r.reporter_name}</div>
                <div><b>Gửi lúc:</b> {fmtVN(r.created_at)}</div>
                {r.ai_result && <div>🤖 {r.ai_result}</div>}
                {ai.spam_reason && <div className="alert info"><b>Lý do AI:</b> {ai.spam_reason}</div>}
                <img className="preview" src={r.image_url} alt="" />
                <div className="cols2">
                  <button className="btn primary" onClick={() => act({ action: 'spam_approve', id: r.id })}>✅ Đây là rác thật, duyệt lại</button>
                  <button className="btn ghost" onClick={() => confirm('Xóa báo cáo này?') && act({ action: 'delete', id: r.id })}>🗑️ Xóa báo cáo này</button>
                </div>
              </div>
            );
          })}
        </>
      )}
    </>
  );
}
export default function SpamPage() { return <RoleGate min="staff" area="kiểm duyệt"><Page /></RoleGate>; }
