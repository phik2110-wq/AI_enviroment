"""Tên các mục menu và nhóm điều hướng."""
MENU_REPORT = "📷  Gửi báo cáo"
MENU_TRACK = "🔎  Tra cứu báo cáo"
MENU_PROFILE = "🏅  Tài khoản & điểm của tôi"
MENU_CHAT = "💬  Chat AI về rác"
MENU_FEEDBACK = "📝  Phản ánh & báo lỗi web"
MENU_CLEANUP = "🧹  Đội dọn dẹp nhận nhiệm vụ"
MENU_COMPLETED = "✅  Danh sách đã dọn"
MENU_HOTSPOTS = "🗺️  Bản đồ điểm nóng"
MENU_LEADERBOARD = "🏆  Bảng xếp hạng tích điểm"
MENU_STATS = "📈  Thống kê & xuất Excel"
MENU_SPAM = "🛡️  Báo cáo Spam & Xóa"
MENU_ADMIN = "⚙️  Reset & Cài đặt AI"

# (tiêu đề nhóm, mô tả ngắn, các mục, chỉ dành cho nhân viên, màu nhấn)
NAV_GROUPS = [
    ("👤 Người dân", "Gửi và theo dõi phản ánh",
     [MENU_REPORT, MENU_TRACK, MENU_PROFILE, MENU_CHAT, MENU_FEEDBACK], False, "green"),
    ("🧹 Đội dọn dẹp", "Nhận và hoàn thành nhiệm vụ",
     [MENU_CLEANUP, MENU_COMPLETED], False, "amber"),
    ("📊 Theo dõi", "Bản đồ, xếp hạng, số liệu",
     [MENU_HOTSPOTS, MENU_LEADERBOARD, MENU_STATS], False, "blue"),
    ("🛡️ Nhân viên", "Kiểm duyệt và quản trị",
     [MENU_SPAM, MENU_ADMIN], True, "gray"),
]

# Vai trò tối thiểu để thấy/dùng từng mục (mục không ghi = ai đã đăng nhập cũng dùng được)
MENU_MIN_ROLE = {
    MENU_CLEANUP: "cleaner",
    MENU_STATS: "cleaner",
    MENU_SPAM: "staff",
    MENU_ADMIN: "admin",
}
