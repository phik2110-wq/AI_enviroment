import './streamlit-theme.css';
import './globals.css';
import Shell from '@/components/Shell';

export const metadata = { title: 'Urban GreenEye AI', description: 'Báo cáo rác thải đô thị bằng ảnh, AI phân tích và đội dọn dẹp xử lý.', icons: { icon: '/logo.png' } };
export const viewport = { width: 'device-width', initialScale: 1, themeColor: '#27a745' };

export default function RootLayout({ children }) {
  return (<html lang="vi"><body><Shell>{children}</Shell></body></html>);
}
