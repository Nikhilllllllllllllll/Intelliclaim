"""
IntelliClaim - Structural Graphic & Edge Masking Engine
======================================================
Identifies legitimate document structural elements (table borders,
ruling lines, barcodes, and solid logos) to suppress false positive
compression error spikes on high-contrast physical boundaries.
"""

import cv2
import numpy as np
from typing import Tuple, Dict, Any


class StructuralMasker:
    """
    Analyzes document layout to segment legitimate structural lines and high-contrast
    geometric graphics from textual data fields.
    """

    def __init__(self, line_min_length: int = 25):
        self.line_min_length = line_min_length

    def generate_mask(self, image_np: np.ndarray) -> np.ndarray:
        """
        Generate a binary mask where structural elements (table borders, solid lines,
        dense barcodes) are marked with 255, and data fields are 0.
        
        :param image_np: RGB or Grayscale image as NumPy array.
        :return: Binary mask (uint8) of structural graphics.
        """
        if image_np is None or not isinstance(image_np, np.ndarray) or image_np.ndim < 2 or image_np.shape[0] < 1 or image_np.shape[1] < 1:
            return np.zeros((1, 1), dtype=np.uint8)

        if image_np.ndim == 3:
            if image_np.shape[2] == 4:
                gray = cv2.cvtColor(image_np, cv2.COLOR_RGBA2GRAY)
            elif image_np.shape[2] >= 3:
                gray = cv2.cvtColor(image_np[:, :, :3], cv2.COLOR_RGB2GRAY)
            else:
                gray = image_np[:, :, 0].copy()
        else:
            gray = image_np.copy()

        # 1. Morphological Table Line Extraction (Horizontal & Vertical)
        # Invert so lines and dark text are white on black
        _, thresh = cv2.threshold(gray, 200, 255, cv2.THRESH_BINARY_INV)

        k_len = max(1, int(self.line_min_length))
        # Horizontal lines kernel
        h_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (k_len, 1))
        h_lines = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, h_kernel)

        # Vertical lines kernel
        v_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (1, k_len))
        v_lines = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, v_kernel)

        # Combine table borders
        table_grid = cv2.bitwise_or(h_lines, v_lines)

        # 2. Canny Edge Detection for solid high-contrast borders
        edges = cv2.Canny(gray, 100, 200)

        # 3. Barcode / QR Code / Dense Graphic Detection (thresholded above bold numeric text density)
        edge_density = cv2.boxFilter(edges.astype(np.float32), -1, (16, 16))
        barcode_mask = (edge_density > 72.0).astype(np.uint8) * 255

        # 4. Dilate structural lines to cover the 8x8 DCT ringing boundary
        dilate_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
        dilated_grid = cv2.dilate(table_grid, dilate_kernel, iterations=2)

        # Combined structural mask
        structural_mask = cv2.bitwise_or(dilated_grid, barcode_mask)

        return structural_mask

    def calculate_structural_overlap(self, box: Tuple[int, int, int, int], mask: np.ndarray) -> float:
        """
        Calculate the percentage of a bounding box that overlaps with structural lines.
        
        :param box: (x, y, width, height)
        :param mask: Binary structural mask
        :return: Overlap ratio (0.0 to 1.0)
        """
        if mask is None or mask.ndim < 2 or not box or len(box) < 4:
            return 0.0
        x, y, w, h = int(box[0]), int(box[1]), int(box[2]), int(box[3])
        if w <= 0 or h <= 0:
            return 0.0

        h_img, w_img = mask.shape[:2]
        x1 = max(0, x)
        y1 = max(0, y)
        x2 = min(x + w, w_img)
        y2 = min(y + h, h_img)

        if x1 >= w_img or y1 >= h_img or x2 <= x1 or y2 <= y1:
            return 0.0

        sub_mask = mask[y1:y2, x1:x2]
        overlap_pixels = np.count_nonzero(sub_mask)
        total_pixels = sub_mask.size

        return float(overlap_pixels) / float(total_pixels + 1e-5)
