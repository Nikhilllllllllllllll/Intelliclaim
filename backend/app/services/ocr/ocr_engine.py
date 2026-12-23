"""
IntelliClaim - Local Offline OCR Engine (RapidOCR ONNX Runtime)
===============================================================
Provides zero-cloud, privacy-preserving optical character recognition
for hospital bills, receipts, and scanned PDFs using ONNXRuntime + OpenCV.
"""

import io
import os
import time
import threading
from typing import Any, Dict, List, Optional, Tuple
import cv2
import numpy as np
from PIL import Image, ImageOps

MAX_OCR_PIXELS = 24_000_000
if Image.MAX_IMAGE_PIXELS is None or Image.MAX_IMAGE_PIXELS > MAX_OCR_PIXELS:
    Image.MAX_IMAGE_PIXELS = MAX_OCR_PIXELS

try:
    from rapidocr_onnxruntime import RapidOCR
    RAPIDOCR_AVAILABLE = True
except Exception:
    RapidOCR = None
    RAPIDOCR_AVAILABLE = False


def _prepare_pil_rgb(img: Image.Image) -> np.ndarray:
    w, h = img.size
    if (w * h) > MAX_OCR_PIXELS:
        raise ValueError(
            f"Image dimensions ({w}x{h} = {w * h:,} px) exceed maximum OCR cap ({MAX_OCR_PIXELS:,} px)."
        )
    try:
        img = ImageOps.exif_transpose(img)
    except Exception:
        pass
    if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
        rgba = img.convert("RGBA")
        bg = Image.new("RGB", rgba.size, (255, 255, 255))
        bg.paste(rgba, mask=rgba.split()[3])
        return np.array(bg)
    return np.array(img.convert("RGB"))


def _pil_to_rgb_array(image_input: Any) -> np.ndarray:
    """Normalizes file path, PathLike, bytes, PIL Image, or numpy array into RGB uint8 ndarray."""
    if isinstance(image_input, np.ndarray):
        if image_input.ndim < 2 or (image_input.shape[0] * image_input.shape[1]) > MAX_OCR_PIXELS:
            raise ValueError(f"Array dimensions exceed maximum OCR cap ({MAX_OCR_PIXELS:,} px).")
        arr = image_input
        if len(arr.shape) == 2:
            return cv2.cvtColor(arr, cv2.COLOR_GRAY2RGB)
        if arr.shape[2] == 4:
            return cv2.cvtColor(arr, cv2.COLOR_BGRA2RGB)
        return arr
    if isinstance(image_input, Image.Image):
        return _prepare_pil_rgb(image_input)
    if isinstance(image_input, (bytes, bytearray)):
        with io.BytesIO(image_input) as bio:
            with Image.open(bio) as opened:
                return _prepare_pil_rgb(opened)
    if isinstance(image_input, (str, os.PathLike)):
        with Image.open(image_input) as opened:
            return _prepare_pil_rgb(opened)
    raise ValueError(f"Unsupported image input type for OCR: {type(image_input)}")


class LocalOCREngine:
    """Thread-safe lazy singleton wrapper around RapidOCR ONNXRuntime."""

    def __init__(self):
        self._lock = threading.Lock()
        self._engine: Optional[Any] = None

    def _get_engine(self) -> Optional[Any]:
        if not RAPIDOCR_AVAILABLE:
            return None
        if self._engine is None:
            with self._lock:
                if self._engine is None:
                    self._engine = RapidOCR()
        return self._engine

    @property
    def is_available(self) -> bool:
        return RAPIDOCR_AVAILABLE

    def extract_boxes(self, image_input: Any) -> Dict[str, Any]:
        """
        Runs offline OCR and returns word/phrase boxes normalized back to
        the original image pixel coordinates, plus clustered horizontal lines.
        """
        t0 = time.time()
        rgb_np = _pil_to_rgb_array(image_input)
        h, w = rgb_np.shape[:2]

        if h < 16 or w < 16:
            return {
                "available": RAPIDOCR_AVAILABLE,
                "engine": "rapidocr_onnxruntime",
                "boxes": [],
                "lines": [],
                "full_text": "",
                "latency_ms": 0.0
            }

        engine = self._get_engine()
        if engine is None:
            return {
                "available": False,
                "engine": "unavailable",
                "boxes": [],
                "lines": [],
                "full_text": "",
                "latency_ms": 0.0
            }

        # Upscale smaller/bitmap-font scans while strictly staying within the 24 MP safety ceiling
        scale = 2.0 if max(h, w) < 1500 else 1.0
        if scale > 1.0 and (h * w * scale * scale) > MAX_OCR_PIXELS:
            scale = max(1.0, (MAX_OCR_PIXELS / float(h * w)) ** 0.5)
        bgr_np = cv2.cvtColor(rgb_np, cv2.COLOR_RGB2BGR)
        ocr_img = (
            cv2.resize(bgr_np, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
            if scale > 1.01 else bgr_np
        )

        ocr_out = engine(ocr_img)
        if ocr_out is None:
            raw_result = None
        elif isinstance(ocr_out, tuple):
            raw_result = ocr_out[0] if len(ocr_out) > 0 else None
        else:
            raw_result = ocr_out

        normalized_boxes: List[Dict[str, Any]] = []

        for item in (raw_result or []):
            if not item or len(item) < 3:
                continue
            poly, text, conf = item[0], item[1], item[2]
            if not poly or text is None:
                continue
            xs = [pt[0] / scale for pt in poly]
            ys = [pt[1] / scale for pt in poly]
            x1, y1 = int(round(min(xs))), int(round(min(ys)))
            x2, y2 = int(round(max(xs))), int(round(max(ys)))
            cy = (y1 + y2) / 2.0
            normalized_boxes.append({
                "text": str(text).strip(),
                "confidence": round(float(conf), 4) if conf is not None else 0.0,
                "x": max(0, x1),
                "y": max(0, y1),
                "width": max(1, x2 - x1),
                "height": max(1, y2 - y1),
                "cx": (x1 + x2) / 2.0,
                "cy": cy
            })

        lines = self.cluster_into_lines(normalized_boxes)
        full_text = "\n".join(line["text"] for line in lines)

        return {
            "available": True,
            "engine": "rapidocr_onnxruntime",
            "image_width": w,
            "image_height": h,
            "scale_used": scale,
            "boxes": normalized_boxes,
            "lines": lines,
            "full_text": full_text,
            "latency_ms": round((time.time() - t0) * 1000.0, 2)
        }

    @staticmethod
    def cluster_into_lines(
        boxes: List[Dict[str, Any]],
        y_tolerance: Optional[float] = None
    ) -> List[Dict[str, Any]]:
        """Groups OCR bounding boxes into top-to-bottom reading rows ordered left-to-right."""
        if not boxes:
            return []

        heights = [b["height"] for b in boxes if b.get("height", 0) > 0]
        median_h = float(np.median(heights)) if heights else 16.0
        tol = y_tolerance if y_tolerance is not None else max(10.0, median_h * 0.65)

        sorted_boxes = sorted(boxes, key=lambda b: (b["cy"], b["x"]))
        rows: List[List[Dict[str, Any]]] = []

        for b in sorted_boxes:
            placed = False
            for row in rows:
                row_cy = sum(t["cy"] for t in row) / len(row)
                if abs(b["cy"] - row_cy) <= tol:
                    row.append(b)
                    placed = True
                    break
            if not placed:
                rows.append([b])

        clustered_lines: List[Dict[str, Any]] = []
        for row in rows:
            row_sorted = sorted(row, key=lambda t: t["x"])
            x1 = min(t["x"] for t in row_sorted)
            y1 = min(t["y"] for t in row_sorted)
            x2 = max(t["x"] + t["width"] for t in row_sorted)
            y2 = max(t["y"] + t["height"] for t in row_sorted)
            clustered_lines.append({
                "text": " ".join(t["text"] for t in row_sorted if t["text"]),
                "tokens": row_sorted,
                "box": {
                    "x": int(x1),
                    "y": int(y1),
                    "width": max(1, int(x2 - x1)),
                    "height": max(1, int(y2 - y1))
                }
            })

        return clustered_lines

    def extract_document_text(self, image_input: Any) -> str:
        """Convenience method returning plain extracted reading-order text."""
        return self.extract_boxes(image_input).get("full_text", "")


local_ocr_engine = LocalOCREngine()
