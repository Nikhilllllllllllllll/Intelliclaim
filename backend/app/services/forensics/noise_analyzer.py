"""
IntelliClaim - High-Frequency Noise & Spliced Patch Analyzer (Upgraded)
======================================================================
Detects digital splicing, whiteout pasteovers, and synthetic text edits
by analyzing discrepancies in paper texture residuals and rectangular whiteout patches.
Features:
1. CLAHE (Contrast Limited Adaptive Histogram Equalization) for scanner lighting invariance
2. High-Frequency Noise Residual (Median filter baseline)
3. Rectangular Zero-Noise Whiteout Patch Clustering
4. Adaptive Resolution-Aware Sensor Noise Floor Calibration
"""

from typing import Dict, Any, List, Tuple
from PIL import Image
import io
import os
import cv2
import numpy as np

from .ela_analyzer import MAX_FORENSIC_PIXELS, _check_pixel_ceiling, _safe_to_white_rgb


class NoiseInconsistencyAnalyzer:
    """
    Examines paper texture residuals and detects rectangular digital whiteout patches.
    """

    def __init__(self, block_size: int = 16):
        self.block_size = block_size

    def analyze(self, image_input: Any) -> Dict[str, Any]:
        """
        Analyze noise residual and spliced patch boundaries.
        
        :param image_input: File path (str/PathLike), bytes, PIL Image, or ndarray.
        :return: Forensic noise analysis report with confidence and anomalous regions.
        """
        if isinstance(image_input, (str, os.PathLike)):
            with Image.open(image_input) as probe:
                _check_pixel_ceiling(probe.size)
                orig_pil = _safe_to_white_rgb(probe)
        elif isinstance(image_input, (bytes, bytearray)):
            with io.BytesIO(image_input) as bio:
                with Image.open(bio) as probe:
                    _check_pixel_ceiling(probe.size)
                    orig_pil = _safe_to_white_rgb(probe)
        elif isinstance(image_input, Image.Image):
            _check_pixel_ceiling(image_input.size)
            orig_pil = _safe_to_white_rgb(image_input)
        elif isinstance(image_input, np.ndarray):
            if image_input.ndim < 2 or (image_input.shape[0] * image_input.shape[1]) > MAX_FORENSIC_PIXELS:
                raise ValueError(f"Image dimensions exceed safe cap ({MAX_FORENSIC_PIXELS:,} px).")
            orig_pil = _safe_to_white_rgb(Image.fromarray(image_input))
        else:
            raise ValueError(f"Unsupported image input type: {type(image_input)}")

        orig_np = np.array(orig_pil)
        gray = cv2.cvtColor(orig_np, cv2.COLOR_RGB2GRAY)
        h, w = gray.shape

        # Guard tiny images (< 32px) cleanly
        if h < 32 or w < 32:
            return {
                "noise_tamper_detected": False,
                "noise_confidence": 0.0,
                "baseline_paper_noise": 0.0,
                "mean_paper_luminance": 255.0,
                "anomalous_regions": [],
                "noise_heatmap": orig_pil
            }

        # 1. Build CLAHE per analyze() call for thread safety across concurrent workers
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        norm_gray = clahe.apply(gray)

        # 2. Edge segmentation to separate text boundaries from paper background
        edges = cv2.Canny(norm_gray, 50, 150)
        dilated_edges = cv2.dilate(edges, np.ones((5, 5), np.uint8))

        # Paper background pixels (bright areas excluding text edges)
        paper_mask = (gray > 200) & (dilated_edges == 0)

        if np.count_nonzero(paper_mask) > 1000:
            doc_paper_std = float(np.std(gray[paper_mask]))
            doc_paper_mean = float(np.mean(gray[paper_mask]))
        else:
            doc_paper_std = float(np.std(gray))
            doc_paper_mean = float(np.mean(gray))

        # 3. High-frequency residual (Median filter removes sensor noise)
        denoised = cv2.medianBlur(gray, 3)
        noise_residual = cv2.absdiff(gray, denoised).astype(np.float32)

        # 4. Vectorized block analysis
        b = self.block_size
        h_trim = (h // b) * b
        w_trim = (w // b) * b

        cropped_noise = noise_residual[:h_trim, :w_trim]
        blocks = cropped_noise.reshape(h_trim // b, b, w_trim // b, b).transpose(0, 2, 1, 3)
        block_noise_std = blocks.std(axis=(2, 3))
        block_noise_mean = blocks.mean(axis=(2, 3))

        cropped_gray = gray[:h_trim, :w_trim]
        gray_blocks = cropped_gray.reshape(h_trim // b, b, w_trim // b, b).transpose(0, 2, 1, 3)
        block_gray_mean = gray_blocks.mean(axis=(2, 3))
        block_gray_min = gray_blocks.min(axis=(2, 3))

        edge_blocks = edges[:h_trim, :w_trim].reshape(h_trim // b, b, w_trim // b, b).transpose(0, 2, 1, 3)
        block_edge_mean = edge_blocks.mean(axis=(2, 3))
        pure_bg_blocks = (block_gray_mean > 195.0) & (block_edge_mean < 4.0)
        med_bg_noise = float(np.median(block_noise_mean[pure_bg_blocks])) if np.any(pure_bg_blocks) else 0.0

        # 5. Spliced Whiteout Box Detection (Pure White + Off-White Grain-Drop Shield):
        spliced_boxes = []
        anomalous_mask = np.zeros_like(block_gray_mean, dtype=bool)

        # A. Pure white spliced blocks in noisy scans (standard whiteout attack)
        if doc_paper_std >= 1.8:
            anomalous_mask |= (block_gray_mean >= 253.5) & (block_gray_min >= 250)

        # B. Tinted/off-white (#F4F4F0 etc.) smooth whiteout patches over grainy paper (even post Q=68 recompression)
        if med_bg_noise >= 0.12:
            grain_drop_tiles = (
                (block_gray_mean >= 185.0)
                & (block_gray_min >= 175)
                & (block_edge_mean < 4.0)
                & (block_noise_mean <= max(0.03, med_bg_noise * 0.20))
            )
            anomalous_mask |= grain_drop_tiles

        if np.any(anomalous_mask):
            y_pts, x_pts = np.where(anomalous_mask)
            white_tile_coords = [
                {"box": [int(x * b), int(y * b), b, b]}
                for y, x in zip(y_pts, x_pts)
            ]
            merged_white_patches = self._merge_blocks(white_tile_coords, distance_threshold=20)

            # Spliced whiteout box must be an isolated patch (not an entire document margin)
            for patch in merged_white_patches:
                if (40 <= patch["width"] <= 350) and (15 <= patch["height"] <= 350):
                    spliced_boxes.append(patch)

        # 6. Calculate Noise / Splice Detection Score
        if len(spliced_boxes) > 0:
            tamper_detected = True
            confidence = 0.85 + min(len(spliced_boxes) * 0.05, 0.10)
        else:
            tamper_detected = False
            confidence = 0.05

        # 7. Generate Visual Noise Residual Heatmap
        scaled_residual = np.clip(noise_residual * 15.0, 0, 255).astype(np.uint8)
        color_heatmap = cv2.applyColorMap(scaled_residual, cv2.COLORMAP_VIRIDIS)
        color_heatmap_rgb = cv2.cvtColor(color_heatmap, cv2.COLOR_BGR2RGB)

        # Overlay detected whiteout boxes in bright yellow on the heatmap
        for sbox in spliced_boxes:
            bx, by, bw, bh = sbox["box"]
            cv2.rectangle(color_heatmap_rgb, (bx, by), (bx + bw, by + bh), (255, 220, 0), 2)

        return {
            "noise_tamper_detected": tamper_detected,
            "noise_confidence": float(confidence),
            "baseline_paper_noise": round(doc_paper_std, 2),
            "mean_paper_luminance": round(doc_paper_mean, 1),
            "anomalous_regions": spliced_boxes,
            "noise_heatmap": Image.fromarray(color_heatmap_rgb)
        }

    def _merge_blocks(self, blocks: List[Dict[str, Any]], distance_threshold: int = 16) -> List[Dict[str, Any]]:
        """Merges adjacent bounding boxes cleanly using connected-component grid grouping (avoids O(N^3) blowup)."""
        if not blocks:
            return []

        n = len(blocks)
        if n > 12000:
            # Uniformly stride across the full page so lower-half whiteout patches are never dropped
            step = max(1, (n + 11999) // 12000)
            blocks = blocks[::step]
            n = len(blocks)

        parent = list(range(n))

        def find(i: int) -> int:
            while parent[i] != i:
                parent[i] = parent[parent[i]]
                i = parent[i]
            return i

        def union(a: int, b: int) -> None:
            ra, rb = find(a), find(b)
            if ra != rb:
                parent[rb] = ra

        # Spatial hash bucket by expanded cell size so neighbor checks stay fast even on thousands of blocks
        cell = max(16, int(distance_threshold) + 16)
        boxes = [(b["box"][0], b["box"][1], b["box"][0] + b["box"][2], b["box"][1] + b["box"][3]) for b in blocks]
        buckets: Dict[Tuple[int, int], List[int]] = {}
        for idx, (x1, y1, x2, y2) in enumerate(boxes):
            gx1, gy1 = x1 // cell, y1 // cell
            gx2, gy2 = x2 // cell, y2 // cell
            for gx in range(gx1 - 1, gx2 + 2):
                for gy in range(gy1 - 1, gy2 + 2):
                    for other in buckets.get((gx, gy), ()):
                        ox1, oy1, ox2, oy2 = boxes[other]
                        if (
                            x1 - distance_threshold <= ox2
                            and x2 + distance_threshold >= ox1
                            and y1 - distance_threshold <= oy2
                            and y2 + distance_threshold >= oy1
                        ):
                            union(idx, other)
            for gx in range(gx1, gx2 + 1):
                for gy in range(gy1, gy2 + 1):
                    buckets.setdefault((gx, gy), []).append(idx)

        groups: Dict[int, List[int]] = {}
        for idx in range(n):
            r = find(idx)
            if r not in groups:
                x1, y1, x2, y2 = boxes[idx]
                groups[r] = [x1, y1, x2, y2]
            else:
                g = groups[r]
                x1, y1, x2, y2 = boxes[idx]
                g[0] = min(g[0], x1)
                g[1] = min(g[1], y1)
                g[2] = max(g[2], x2)
                g[3] = max(g[3], y2)

        return [
            {
                "box": [g[0], g[1], g[2] - g[0], g[3] - g[1]],
                "width": g[2] - g[0],
                "height": g[3] - g[1],
            }
            for g in groups.values()
        ]
