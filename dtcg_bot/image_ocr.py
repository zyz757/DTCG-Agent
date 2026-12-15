"""Image decoding and optional offline OCR for DTCG card/rule screenshots."""

from __future__ import annotations

import base64
import io
from typing import Any

MAX_IMAGE_BYTES = 10 * 1024 * 1024  # 10 MB


def decode_data_url(data_url: str) -> tuple[bytes, str]:
    """Decode a data URL (data:image/png;base64,...) into raw bytes and mime type."""
    if "," not in data_url:
        raise ValueError("无效的图片数据格式")
    header, b64_data = data_url.split(",", 1)
    mime = "image/png"
    if header.startswith("data:") and ";" in header:
        mime = header[5:].split(";", 1)[0] or mime
    raw = base64.b64decode(b64_data)
    if len(raw) > MAX_IMAGE_BYTES:
        raise ValueError("图片大小不能超过 10MB")
    return raw, mime


def inspect_and_ocr_image(data_url: str) -> dict[str, Any]:
    """Inspect image metadata and run local OCR if an OCR backend is installed."""
    raw, mime = decode_data_url(data_url)
    info: dict[str, Any] = {
        "mime": mime,
        "size_bytes": len(raw),
        "width": None,
        "height": None,
        "ocr_engine": None,
        "ocr_text": "",
    }

    try:
        from PIL import Image

        with Image.open(io.BytesIO(raw)) as img:
            info["width"], info["height"] = img.size
            if img.format:
                info["format"] = img.format
    except Exception:
        pass

    # Optional offline OCR: rapidocr_onnxruntime
    try:
        from rapidocr_onnxruntime import RapidOCR  # type: ignore

        ocr = RapidOCR()
        result, _ = ocr(raw)
        if result:
            lines = [item[1] for item in result if len(item) >= 2 and item[1]]
            info["ocr_engine"] = "rapidocr_onnxruntime"
            info["ocr_text"] = " ".join(lines).strip()
            return info
    except Exception:
        pass

    # Optional offline OCR: pytesseract
    try:
        import pytesseract  # type: ignore
        from PIL import Image

        with Image.open(io.BytesIO(raw)) as img:
            text = pytesseract.image_to_string(img, lang="chi_sim+eng").strip()
            info["ocr_engine"] = "pytesseract"
            info["ocr_text"] = text
            return info
    except Exception:
        pass

    return info
