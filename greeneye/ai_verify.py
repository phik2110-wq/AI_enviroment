"""AI xác minh ảnh SAU khi dọn dẹp: khu vực đã sạch chưa, có vẻ đúng nơi không."""
import json

from .ai_vision import (
    _cloudflare_request, cloudflare_configured, extract_json_object, normalize_bool,
)

CLEANUP_PROMPT = """Bạn là AI kiểm tra kết quả dọn dẹp rác thải đô thị.
Ảnh này được chụp SAU KHI đội dọn dẹp báo là đã dọn xong.
Mô tả bằng chữ của ảnh gốc TRƯỚC khi dọn: __BEFORE__

Hãy nhìn trực tiếp vào ảnh và trả lời: khu vực đã sạch rác chưa, và cảnh có vẻ cùng một khu vực như mô tả không.
Chỉ trả lời is_clean=true khi nhìn thấy rõ khu vực không còn rác đáng kể.
Nếu không chắc chắn thì is_clean=false và confidence là "thấp".
Không suy đoán vật thể không nhìn thấy.

QUAN TRỌNG: Phản hồi phải là MỘT JSON OBJECT DUY NHẤT, dùng dấu ngoặc kép chuẩn JSON,
không markdown, ký tự đầu là { và ký tự cuối là }. Dùng đúng 5 khóa:

{
  "is_clean": false,
  "remaining_waste": "Rác còn lại nhìn thấy trong ảnh, nếu sạch thì chuỗi rỗng.",
  "same_place_likely": true,
  "confidence": "cao",
  "note": "Nhận xét ngắn bằng tiếng Việt."
}

confidence chỉ nhận một trong: "cao", "trung bình", "thấp".
"""


def _before_description(row):
    try:
        ai = json.loads(row.get("ai_raw_json") or "{}")
    except Exception:
        ai = {}
    parts = [ai.get("visual_evidence"), ai.get("waste_type"), row.get("description")]
    text = "; ".join(str(p).strip() for p in parts if p)
    return text[:600] or "không có mô tả"


def verify_cleanup(after_bytes: bytes, row: dict):
    """Trả dict {is_clean, remaining_waste, same_place_likely, confidence, note} hoặc {'error': ...}."""
    if not cloudflare_configured():
        return {"error": "chưa cấu hình AI"}
    prompt = CLEANUP_PROMPT.replace("__BEFORE__", _before_description(row))
    try:
        text, _raw = _cloudflare_request(prompt, after_bytes, max_tokens=400)
        data = extract_json_object(text)
    except Exception as exc:
        return {"error": str(exc)[:300]}
    confidence = str(data.get("confidence", "")).strip().lower()
    return {
        "is_clean": normalize_bool(data.get("is_clean")),
        "remaining_waste": str(data.get("remaining_waste", "") or "").strip(),
        "same_place_likely": normalize_bool(data.get("same_place_likely", True)),
        "confidence": confidence if confidence in ("cao", "trung bình", "thấp") else "thấp",
        "note": str(data.get("note", "") or "").strip(),
    }


def decide_cleanup(ai, flags):
    """Trả (trạng_thái_mới, nhãn_kiểm_tra, lý_do). Chỉ tự động xác nhận khi mọi thứ đều ổn."""
    reasons = list(flags or [])
    if not ai or ai.get("error"):
        reasons.append("AI chưa kiểm tra được ảnh sau dọn")
    else:
        if not ai["is_clean"]:
            extra = f" ({ai['remaining_waste']})" if ai.get("remaining_waste") else ""
            reasons.append("AI thấy khu vực có thể còn rác" + extra)
        if not ai["same_place_likely"]:
            reasons.append("AI nghi ảnh không cùng khu vực với ảnh gốc")
        if ai["confidence"] == "thấp":
            reasons.append("AI không chắc chắn")
    if reasons:
        return "Chờ xác minh dọn", "cho_xac_minh", reasons
    return "Đã dọn", "tu_dong_dat", []
