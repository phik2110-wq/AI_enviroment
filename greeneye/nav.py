"""Tên các mục menu và nhóm điều hướng."""
MENU_REPORT = "📷  Gửi báo cáo"
MENU_TRACK = "🔎  Tra cứu báo cáo"
MENU_CHAT = "💬  Chat AI về rác"
MENU_FEEDBACK = "📝  Phản ánh & báo lỗi web"
MENU_CLEANUP = "🧹  Đội dọn dẹp nhận nhiệm vụ"
MENU_COMPLETED = "✅  Danh sách đã dọn"
MENU_HOTSPOTS = "🗺️  Bản đồ điểm nóng"
MENU_LEADERBOARD = "🏆  Bảng xếp hạng tích điểm"
MENU_STATS = "📈  Thống kê & xuất Excel"
MENU_SPAM = "🛡️  Báo cáo Spam & Xóa"
MENU_ADMIN = "⚙️  Reset & Cài đặt AI"

NAV_GROUPS = [
    ("👤 Dành cho người dân", [MENU_REPORT, MENU_TRACK, MENU_CHAT, MENU_FEEDBACK]),
    ("🧹 Đội dọn dẹp", [MENU_CLEANUP, MENU_COMPLETED]),
    ("📊 Theo dõi & thống kê", [MENU_HOTSPOTS, MENU_LEADERBOARD, MENU_STATS]),
    ("🛡️ Kiểm duyệt", [MENU_SPAM]),
]
