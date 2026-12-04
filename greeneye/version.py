"""Thông tin phiên bản, nhật ký cập nhật và bản quyền (hiển thị cuối menu)."""

APP_NAME = "Urban GreenEye AI"
APP_VERSION = "2.1.0"
RELEASE_DATE = "04/12/2026"

COPYRIGHT_YEAR = "2026"
COPYRIGHT_OWNER = "Urban GreenEye AI"
COPYRIGHT_NOTE = "Bản quyền được sở hữu bởi một cá nhân."  # có thể ghi rõ tên chủ sở hữu

# (phiên bản, ngày, [các thay đổi]) — bản mới nhất ở trên cùng
CHANGELOG = [
    (
        "2.1.0",
        "04/12/2026",
        [
            "Phân quyền theo tài khoản: Đội dọn dẹp, Nhân viên kiểm duyệt, Quản trị viên (thay các mã PIN dùng chung)",
            "Giữ đăng nhập khi tải lại trang (tự hết hạn sau 30 ngày, có thể đăng xuất bất cứ lúc nào)",
            "Menu chỉ hiện các mục đúng với quyền của bạn",
            "Đổi mật khẩu hoặc khóa tài khoản sẽ đăng xuất các thiết bị khác",
        ],
    ),
    (
        "2.0.0",
        "02/12/2026",
        [
            "Đăng ký / đăng nhập bằng tên đăng nhập và mật khẩu; điểm gắn với tài khoản",
            "Trang Tài khoản & điểm của tôi, huy hiệu, đổi mật khẩu",
            "Giới hạn điểm mỗi ngày để chống gian lận",
            "Tra cứu tiến độ báo cáo theo mã, chống ảnh trùng và báo cáo trùng vị trí",
            "Dùng GPS điện thoại hoặc vị trí trong ảnh; hạn mức gửi báo cáo mỗi giờ",
            "Đội dọn dẹp: xếp theo mức khẩn cấp, chỉ đường, cảnh báo quá hạn 48 giờ",
            "Thống kê, biểu đồ, xuất Excel; thông báo Telegram; nhật ký thao tác",
            "PIN chỉ lưu trong Secrets, khóa khi nhập sai nhiều lần",
            "Menu chia nhóm theo nhiệm vụ",
        ],
    ),
    (
        "1.x",
        None,
        ["Bản đầu: gửi báo cáo, AI phân tích ảnh, đội dọn dẹp, bản đồ điểm nóng, bảng xếp hạng, chat AI về rác"],
    ),
]
