'use client';
import Link from 'next/link';
import { usePathname } from 'next/navigation';

const ITEMS = [
  ['/report', '📷', 'Gửi báo cáo'], ['/track', '🔎', 'Tra cứu'], ['/hotspots', '🗺️', 'Điểm nóng'],
  ['/leaderboard', '🏆', 'Xếp hạng'], ['/profile', '🏅', 'Tài khoản'],
];
export default function Nav() {
  const path = usePathname();
  return (
    <header className="nav">
      <div className="brand">🌿 Urban GreenEye AI</div>
      <nav>
        {ITEMS.map(([href, icon, label]) => (
          <Link key={href} href={href} className={path === href ? 'active' : ''}><span>{icon}</span><small>{label}</small></Link>
        ))}
      </nav>
    </header>
  );
}
