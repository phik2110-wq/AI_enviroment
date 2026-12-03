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

# (tiêu đề nhóm, mô tả ngắn, các mục, chỉ dành cho nhân viên)
NAV_GROUPS = [
    ("👤 Dành cho người dân", "Gửi và theo dõi phản ánh của bạn",
     [MENU_REPORT, MENU_TRACK, MENU_PROFILE, MENU_CHAT, MENU_FEEDBACK], False),
    ("🧹 Đội dọn dẹp", "Nhận và hoàn thành nhiệm vụ",
     [MENU_CLEANUP, MENU_COMPLETED], False),
    ("📊 Theo dõi & thống kê", "Bản đồ, xếp hạng, báo cáo số liệu",
     [MENU_HOTSPOTS, MENU_LEADERBOARD, MENU_STATS], False),
    ("🛡️ Kiểm duyệt & quản trị", "Chỉ dành cho nhân viên, cần mã PIN",
     [MENU_SPAM, MENU_ADMIN], True),
]
