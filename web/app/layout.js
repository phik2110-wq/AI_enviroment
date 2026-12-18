import './globals.css';
import Nav from '@/components/Nav';

export const metadata = { title: 'Urban GreenEye AI', description: 'Báo cáo rác thải đô thị bằng ảnh, AI phân tích và đội dọn dẹp xử lý.' };
export const viewport = { width: 'device-width', initialScale: 1, themeColor: '#27a745' };

export default function RootLayout({ children }) {
  return (
    <html lang="vi">
      <body>
        <Nav />
        <main className="container">{children}</main>
        <footer className="foot">🌱 Urban GreenEye AI</footer>
      </body>
    </html>
  );
}
