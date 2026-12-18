'use client';
import { useEffect, useState } from 'react';
export default function useMe() {
  const [me, setMe] = useState(undefined); // undefined = đang tải, null = chưa đăng nhập
  useEffect(() => { fetch('/api/me').then((r) => r.json()).then((d) => setMe(d.user ? d : null)).catch(() => setMe(null)); }, []);
  return me;
}
