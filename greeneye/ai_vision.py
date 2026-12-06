"""Phân tích ảnh rác bằng Cloudflare Workers AI (Vision) + lưới an toàn."""
import ast
import json
import re
import time
from io import BytesIO

import requests
from PIL import Image

from . import config as cfg
from .config import CF_MODEL
from .images import image_to_data_uri
from .utils import fold

WASTE_CATEGORIES = [
    "Rác sinh hoạt", "Nhựa/Nilon", "Xây dựng", "Cồng kềnh",
    "Nguy hại", "Hữu cơ", "Rác nổi trên nước", "Khác",
]
URGENCY_LEVELS = ["Thấp", "Trung bình", "Cao", "Khẩn cấp"]
VOLUME_LEVELS = ["Ít", "Vừa", "Nhiều", "Rất nhiều"]


def cloudflare_configured():
    return bool(cfg.CF_ACCOUNT_ID and cfg.CF_AUTH_TOKEN)


def cloudflare_url():
    return f"https://api.cloudflare.com/client/v4/accounts/{cfg.CF_ACCOUNT_ID}/ai/run/{CF_MODEL}"


def cloudflare_headers():
    return {"Authorization": f"Bearer {cfg.CF_AUTH_TOKEN}", "Content-Type": "application/json"}


def cloudflare_agree():
    """Gửi yêu cầu agree một lần khi quản trị viên chủ động bấm nút."""
    if not cloudflare_configured():
        return False, "Thiếu CLOUDFLARE_ACCOUNT_ID hoặc CLOUDFLARE_AUTH_TOKEN/CLOUDFLARE_API_TOKEN."
    try:
        response = requests.post(
            cloudflare_url(), headers=cloudflare_headers(), json={"prompt": "agree"}, timeout=60
        )
        data = response.json()
        if response.ok and data.get("success"):
            return True, "Đã gửi xác nhận model thành công."
        return False, json.dumps(data, ensure_ascii=False)
    except Exception as exc:
        return False, str(exc)


def extract_json_object(text):
    """Đọc kết quả Vision kể cả khi model trả JSON chuẩn, Python dict hoặc có code fence."""
    if isinstance(text, dict):
        return text
    text = str(text or "").strip()
    if not text:
        raise ValueError("AI không trả về nội dung.")

    cleaned = re.sub(r"```(?:json|python)?\s*", "", text, flags=re.I).replace("```", "").strip()
    candidates = [cleaned]

    objects, depth, in_string, quote_char, escaped, start_pos = [], 0, False, None, False, None
    for i, ch in enumerate(cleaned):
        if in_string:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == quote_char:
                in_string, quote_char = False, None
            continue
        if ch in ("\"", "'"):
            in_string, quote_char = True, ch
        elif ch == "{":
            if depth == 0:
                start_pos = i
            depth += 1
        elif ch == "}" and depth:
            depth -= 1
            if depth == 0 and start_pos is not None:
                objects.append(cleaned[start_pos:i + 1])
                start_pos = None
    candidates.extend(objects)

    seen = set()
    for candidate in candidates:
        candidate = candidate.strip()
        if not candidate or candidate in seen:
            continue
        seen.add(candidate)
        for loader in (json.loads, ast.literal_eval):
            try:
                value = loader(candidate)
                if isinstance(value, dict):
                    return value
            except Exception:
                pass

    raise ValueError(
        "AI đã trả về nội dung nhưng không đúng JSON/Python dict. "
        f"Phản hồi nhận được: {text[:1200]}"
    )


def normalize_bool(value):
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        return value.strip().lower() in {"true", "1", "yes", "có", "co", "đúng", "true."}
    return False


def _cloudflare_request_once(prompt, image_bytes, max_tokens=700):
    payload = {
        "prompt": prompt,
        "image": image_to_data_uri(image_bytes),
        "max_tokens": max_tokens,
        "temperature": 0,
    }
    try:
        response = requests.post(
            cloudflare_url(), headers=cloudflare_headers(), json=payload, timeout=(10, 60)
        )
    except requests.RequestException as exc:
        raise RuntimeError(f"Không kết nối được Cloudflare: {exc}") from exc

    try:
        data = response.json()
    except Exception:
        data = {}

    if not response.ok or not data.get("success"):
        detail = json.dumps(data, ensure_ascii=False)[:2500] if data else response.text[:2500]
        raise RuntimeError(f"Cloudflare HTTP {response.status_code}: {detail}")

    result = data.get("result", {})
    if isinstance(result, dict):
        text = (
            result.get("response") or result.get("text")
            or result.get("output") or result.get("generated_text")
        )
        if text is None:
            text = json.dumps(result, ensure_ascii=False)
    else:
        text = str(result)
    return str(text), data


# Lỗi tạm thời (mạng, quá tải, giới hạn tốc độ) thì tự thử lại; lỗi vĩnh viễn thì báo ngay.
_CF_RETRY_MARKERS = (
    "không kết nối được cloudflare", "http 408", "http 409", "http 425", "http 429",
    "http 500", "http 502", "http 503", "http 504", "capacity", "overloaded",
    "temporarily", "timeout", "timed out",
)


def _cloudflare_request(prompt, image_bytes, max_tokens=700, attempts=2):
    last_error = None
    for attempt in range(attempts):
        try:
            return _cloudflare_request_once(prompt, image_bytes, max_tokens)
        except RuntimeError as exc:
            last_error = exc
            retryable = any(marker in str(exc).lower() for marker in _CF_RETRY_MARKERS)
            if attempt == attempts - 1 or not retryable:
                raise
            time.sleep(2.0 * (attempt + 1))
    raise last_error


AI_WASTE_PROMPT = """
Bạn là AI kiểm duyệt ảnh rác thải đô thị.

Hãy nhìn trực tiếp vào ảnh và quyết định có rác thải nhìn thấy rõ hay không.
Chân dung, selfie, ảnh người, ảnh nhóm, ảnh thẻ hoặc khuôn mặt KHÔNG phải rác.
Ảnh chụp màn hình điện thoại/máy tính, giao diện ứng dụng, tin nhắn, tài liệu, poster, meme, logo KHÔNG phải rác: khi đó trả contains_waste=false và ghi rõ trong spam_reason đây là ảnh chụp màn hình hoặc đồ họa.
Phao nổi, dây phao, cầu, tàu thuyền, nhà cửa, cây cối, cỏ, lục bình hoặc bèo đang sống, mây, nước, đá, cát, bùn KHÔNG phải rác.
Rác nổi trên sông, kênh, rạch, rác lẫn trong bèo hoặc cỏ, đống rác ven đường vẫn LÀ rác dù ảnh tối hoặc bẩn.
Nếu không thấy rác rõ ràng hoặc không chắc chắn thì trả contains_waste=false.
Không được suy đoán vật thể không nhìn thấy.

QUAN TRỌNG: Phản hồi phải là MỘT JSON OBJECT DUY NHẤT.
Không markdown, không ```json, không lời mở đầu, không lời kết.
Dùng dấu ngoặc kép chuẩn JSON, KHÔNG dùng dấu nháy đơn kiểu Python.
Ký tự đầu tiên phải là { và ký tự cuối cùng phải là }.
Dùng đúng 12 khóa dưới đây.

{
  "contains_waste": false,
  "is_waste_amount_sufficient": false,
  "natural_report": "Nhận xét tự nhiên bằng tiếng Việt.",
  "waste_type": "Loại rác nếu có, nếu không thì chuỗi rỗng.",
  "severity": "Mức độ nếu có, nếu không thì chuỗi rỗng.",
  "visual_evidence": "Những gì thực sự nhìn thấy trong ảnh.",
  "spam_reason": "Lý do không hợp lệ nếu không có rác, nếu hợp lệ thì chuỗi rỗng.",
  "dispatch_plan": "Phương án xử lý do AI tự đề xuất nếu có rác, nếu không thì chuỗi rỗng.",
  "waste_category": "Một trong: Rác sinh hoạt, Nhựa/Nilon, Xây dựng, Cồng kềnh, Nguy hại, Hữu cơ, Rác nổi trên nước, Khác. Không có rác thì chuỗi rỗng.",
  "urgency": "Một trong: Thấp, Trung bình, Cao, Khẩn cấp (khẩn cấp khi cản trở giao thông, chất nguy hại, sát sông hoặc nhà dân). Không có rác thì chuỗi rỗng.",
  "volume_level": "Ước lượng khối lượng, một trong: Ít (vài túi, một người dọn được), Vừa (đống nhỏ, cần xe đẩy hoặc xe ba gác nhỏ), Nhiều (cần xe ba gác hoặc nhiều người), Rất nhiều (cần xe tải). Không có rác thì chuỗi rỗng.",
  "needed_equipment": "Gợi ý ngắn dụng cụ, phương tiện, số người cần mang theo. Không có rác thì chuỗi rỗng."
}

Không dùng câu xử lý cố định. dispatch_plan phải dựa trên đúng những gì nhìn thấy.
"""

# Chữ đã bỏ dấu để so khớp. Cố ý không dùng "lon" đơn lẻ vì trùng "lớn".
_UI_TEXT_RE = re.compile(
    r"(anh chup man hinh|man hinh dien thoai|man hinh may tinh|giao dien|ung dung|tin nhan|thanh trang thai|"
    r"nut bam|trinh duyet|screenshot|chatbot|poster|meme|\blogo\b|tai lieu)"
)
_WASTE_WORD_RE = re.compile(
    r"(\brac\b|\bchai\b|nilon|ni lon|bao bi|hop xop|\bxop\b|ly nhua|hop com|giay vun|bao tai|tui rac|"
    r"vo chai|vo lon|\blon (nuoc|bia|nhom|thiec|ngot)|ve chai|phe lieu|gach vun|xa ban|quan ao cu|"
    r"giay dep cu|bua bai|vat bi vut|thung carton|mieng nhua|tui nhua|chai nhua|dong do)"
)
_STRONG_WASTE_RE = re.compile(
    r"((nhieu|dong|dam|bai|lop|ngap|day)\s*(la\s*)?rac|rac\s*(thai\s*)?(troi noi|chat dong|ngap|bua bai|chat day))"
)
_NEGATED_WASTE_RE = re.compile(r"\bkhong\s*(co|thay|nhin thay|phat hien|ghi nhan)\b.{0,25}\brac")
_BIN_RE = re.compile(r"\b(thung rac|xe rac|xe thu gom|xe cho rac)\b")


def _canonical(value, options, default):
    """Trả về giá trị chuẩn trong `options` (so khớp không phân biệt hoa thường), không có thì `default`."""
    key = str(value or "").strip().casefold()
    for option in options:
        if option.casefold() == key:
            return option
    return default


def normalize_ai_result(parsed):
    if not isinstance(parsed, dict):
        raise ValueError("Kết quả AI không phải object JSON.")

    parsed["contains_waste"] = normalize_bool(parsed.get("contains_waste"))
    parsed["is_waste_amount_sufficient"] = normalize_bool(parsed.get("is_waste_amount_sufficient"))

    for key in ["natural_report", "waste_type", "severity", "visual_evidence",
                "spam_reason", "dispatch_plan", "waste_category", "urgency",
                "volume_level", "needed_equipment"]:
        parsed[key] = str(parsed.get(key, "") or "").strip()

    # Khớp không phân biệt hoa thường ("khẩn cấp" -> "Khẩn cấp"); không có rác thì để trống hết
    contains = parsed["contains_waste"]
    parsed["waste_category"] = _canonical(parsed["waste_category"], WASTE_CATEGORIES, "Khác") if contains else ""
    parsed["urgency"] = _canonical(parsed["urgency"], URGENCY_LEVELS, "Trung bình") if contains else ""
    parsed["volume_level"] = _canonical(parsed["volume_level"], VOLUME_LEVELS, "Vừa") if contains else ""
    parsed["needed_equipment"] = parsed["needed_equipment"][:200] if contains else ""
    return parsed


def looks_like_screenshot(image_bytes):
    """Ảnh chụp màn hình/đồ họa có nhiều mảng màu phẳng. Chỉ là tín hiệu phụ (đưa về 'Cần xem lại')."""
    try:
        image = Image.open(BytesIO(image_bytes)).convert("RGB")
        image.thumbnail((160, 160))
        pixels = list(image.getdata())
        if not pixels:
            return False, 0.0
        counts = {}
        for r, g, b in pixels:
            key = (r >> 3, g >> 3, b >> 3)
            counts[key] = counts.get(key, 0) + 1
        top = max(counts.values()) / len(pixels)
        return top >= 0.40, round(top, 2)
    except Exception:
        return False, 0.0


def _waste_evidence(text):
    folded = fold(text)
    if _NEGATED_WASTE_RE.search(folded):
        return 0, False
    cleaned = _BIN_RE.sub(" ", folded)
    hits = len({m.group(0) for m in _WASTE_WORD_RE.finditer(cleaned)})
    return hits, bool(_STRONG_WASTE_RE.search(cleaned))


def apply_safety_net(parsed, image_bytes):
    """Đối chiếu quyết định của AI với mô tả của chính nó. Nghi ngờ -> 'Cần xem lại', không tự bỏ sót."""
    description = " ".join([parsed["visual_evidence"], parsed["natural_report"]])
    ui_text = bool(_UI_TEXT_RE.search(fold(description)))
    hits, strong = _waste_evidence(" ".join([description, parsed["waste_type"]]))
    flat, flat_ratio = looks_like_screenshot(image_bytes)

    contains = parsed["contains_waste"]
    enough = parsed["is_waste_amount_sufficient"]
    parsed["needs_review"] = False
    notes = [f"bằng chứng rác trong mô tả: {hits}{' (mạnh)' if strong else ''}", f"mảng màu phẳng: {flat_ratio}"]
    review_reason = ""

    if contains and ui_text and not strong:
        parsed["contains_waste"] = False
        parsed["is_waste_amount_sufficient"] = False
        parsed["spam_reason"] = "Ảnh chụp màn hình/đồ họa, không phải ảnh hiện trường."
        parsed["natural_report"] = parsed["spam_reason"] + (
            f" {parsed['visual_evidence']}" if parsed["visual_evidence"] else ""
        )
        parsed["waste_type"] = parsed["severity"] = parsed["dispatch_plan"] = ""
        parsed["waste_category"] = parsed["urgency"] = parsed["volume_level"] = parsed["needed_equipment"] = ""
        notes.append("loại: ảnh màn hình/đồ họa")
    elif contains and flat and hits < 3 and not strong:
        review_reason = "ảnh giống ảnh chụp màn hình/đồ họa nhưng AI báo có rác"
    elif contains and enough and hits == 0 and not strong:
        review_reason = "AI báo có rác nhưng phần mô tả không nêu vật rác nào"
    elif contains and not enough and (strong or hits >= 3):
        review_reason = "AI báo rác quá ít nhưng phần mô tả cho thấy nhiều rác"
    elif not contains and not ui_text and (strong or hits >= 3):
        review_reason = "AI báo không có rác nhưng phần mô tả nhắc tới nhiều rác"

    if review_reason:
        parsed["needs_review"] = True
        parsed["contains_waste"] = True
        parsed["is_waste_amount_sufficient"] = True
        parsed["spam_reason"] = review_reason[0].upper() + review_reason[1:] + "."
        parsed["natural_report"] = (
            "⚠️ AI chưa chắc chắn, cần nhân viên xem lại ảnh (" + review_reason + "). "
            + parsed["natural_report"]
        ).strip()
        if not parsed["waste_category"]:
            parsed["waste_category"] = "Khác"
        if not parsed["urgency"]:
            parsed["urgency"] = "Trung bình"
        notes.append("cần xem lại")

    parsed["decision_note"] = "; ".join(notes)
    return parsed


def analyze_image_with_cloudflare(image_bytes):
    if not cloudflare_configured():
        raise RuntimeError(
            "Chưa cấu hình CLOUDFLARE_ACCOUNT_ID và CLOUDFLARE_AUTH_TOKEN/CLOUDFLARE_API_TOKEN."
        )

    text, raw_data = _cloudflare_request(AI_WASTE_PROMPT, image_bytes, max_tokens=700)

    try:
        parsed = normalize_ai_result(extract_json_object(text))
    except Exception as first_error:
        repair_prompt = f"""
Hãy phân tích lại chính ảnh này. Chỉ trả về JSON object hợp lệ, không markdown.
Dùng dấu ngoặc kép chuẩn JSON, KHÔNG dùng dấu nháy đơn kiểu Python.
Không thấy rác rõ ràng hoặc không chắc chắn => contains_waste=false.
Người/chân dung/selfie/ảnh chụp màn hình không phải rác.

JSON bắt buộc có đúng các khóa:
contains_waste, is_waste_amount_sufficient, natural_report, waste_type, severity, visual_evidence, spam_reason, dispatch_plan, waste_category, urgency, volume_level, needed_equipment.

Lần trả lời trước (chỉ để tham khảo, không tin tuyệt đối):
{text[:1200]}
"""
        try:
            repaired_text, raw_data = _cloudflare_request(repair_prompt, image_bytes, max_tokens=700)
            parsed = normalize_ai_result(extract_json_object(repaired_text))
        except Exception as second_error:
            raise RuntimeError(
                "AI đã nhận được ảnh nhưng không trả về JSON hợp lệ sau 2 lần thử. "
                f"Lần 1: {first_error}; Lần 2: {second_error}"
            ) from second_error

    return apply_safety_net(parsed, image_bytes), raw_data
