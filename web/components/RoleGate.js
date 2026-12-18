'use client';
import useMe from './useMe';
import { ROLE_ORDER, ROLE_LABELS } from '@/lib/util';

export default function RoleGate({ min, area, children }) {
  const me = useMe();
  if (!me) return null;
  if (ROLE_ORDER[me.user.role] >= ROLE_ORDER[min]) return children;
  return <div className="alert info">🔒 Khu vực {area} chỉ dành cho <b>{ROLE_LABELS[min]}</b> trở lên. Tài khoản của bạn hiện là <b>{ROLE_LABELS[me.user.role]}</b>. Hãy liên hệ quản trị viên để được cấp quyền.</div>;
}
