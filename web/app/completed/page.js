'use client';
import dynamic from 'next/dynamic';
import Banner from '@/components/Banner';
import useReports from '@/components/useReports';
import RoleGate from '@/components/RoleGate';
import { fmtVN } from '@/lib/util';

const TaskMap = dynamic(() => import('@/components/TaskMap'), { ssr: false });
const CHECK = { tu_dong_dat: '🤖 AI xác minh tự động', nhan_vien_dat: '👮 Nhân viên xác minh' };

function Page() {
  const [rows] = useReports('Đã dọn');
  return (
    <>
      <Banner icon="✅" title="Danh sách đã dọn" sub="Các khu vực đã được làm sạch" />
      {rows === null ? <p>Đang tải...</p> : rows.length === 0 ? <div className="alert info">Chưa có nhiệm vụ nào hoàn thành.</div> : rows.map((r) => (
        <div className="cleanup-report-card" key={r.id}>
          <div className="cleanup-report-head"><span>✅ BÁO CÁO #{r.code}</span><span className="cleanup-status-pill active">ĐÃ DỌN</span></div>
          <div className="cols2">
            <div><b>Ảnh trước khi dọn</b><img className="preview" src={r.image_url} alt="" /></div>
            <div><b>Ảnh sau khi dọn</b>{r.cleanup_image_path ? <img className="preview" src={r.cleanup_image_url} alt="" /> : <div className="muted">Không có ảnh.</div>}</div>
          </div>
          <div>🕒 <b>Gửi lúc:</b> {fmtVN(r.created_at)}</div>
          {r.cleaned_at && <div>✅ <b>Dọn xong lúc:</b> {fmtVN(r.cleaned_at)}</div>}
          <div>📍 <b>Vị trí:</b> {r.location || 'Chưa có'}</div>
          <div>🧹 <b>Đội:</b> {r.assigned_team || 'Chưa có'}</div>
          {CHECK[r.cleanup_check] && <div>🔍 <b>Xác minh:</b> {CHECK[r.cleanup_check]}</div>}
          <div>📝 <b>Ghi chú:</b> {r.cleanup_note || 'Không có'}</div>
          <TaskMap lat={r.latitude} lng={r.longitude} />
        </div>
      ))}
    </>
  );
}
export default function Completed() { return <RoleGate min="cleaner" area="đội dọn dẹp"><Page /></RoleGate>; }
