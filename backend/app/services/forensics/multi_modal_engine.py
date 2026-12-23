"""
IntelliClaim - Multi-Modal Forensic Engine
==========================================
Unified forensic pipeline fusing:
1. Vectorized Error Level Analysis (ELA) with Structural Masking
2. High-Frequency Noise Inconsistency Analysis (Sensor & Paper Grain)
3. Digital Software Signature & EXIF Metadata Inspection

Provides complete legal explainability and defense against JPEG flattening attacks.
"""

import os
from typing import Dict, Any, List, Optional
from PIL import Image, ImageDraw
import numpy as np

from .ela_analyzer import ELAAnalyzer
from .noise_analyzer import NoiseInconsistencyAnalyzer
from .metadata_inspector import MetadataInspector


class MultiModalForensicEngine:
    """
    Orchestrates the multi-layer document forensics verification suite.
    """

    def __init__(self):
        self.ela = ELAAnalyzer()
        self.noise = NoiseInconsistencyAnalyzer()
        self.metadata = MetadataInspector()

    def analyze(self, image_input: Any, extra_metadata: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Accepts a file path string, raw image bytes, or a PIL Image instance and executes
        the complete multi-modal forensic inspection suite directly in memory (no temp PNG
        re-encoding, preserving original JPEG compression tables, EXIF metadata, and PHI privacy).
        """
        if isinstance(image_input, (str, bytes, bytearray, os.PathLike)) or hasattr(image_input, "save"):
            return self.analyze_document(image_input, extra_metadata=extra_metadata)
        raise ValueError("image_input must be an image path string, PathLike, bytes, or a PIL Image")

    def analyze_document(self, image_path: Any, extra_metadata: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Run the complete multi-modal forensic analysis on a document image.
        Decodes the image pixels once via ELAAnalyzer and reuses the white-composited
        RGB image for NoiseInconsistencyAnalyzer while inspecting raw EXIF/container headers.
        """
        # 1. Run metadata header inspection on original input + pixel forensics sharing decoded RGB image
        meta_res = self.metadata.analyze(image_path, extra_metadata=extra_metadata)
        ela_res = self.ela.analyze(image_path)
        noise_res = self.noise.analyze(ela_res["original_image"])

        flagged_reasons = []
        is_tampered = False

        # 2. Evaluate ELA Signals
        if ela_res["tamper_detected"]:
            is_tampered = True
            flagged_reasons.append(
                f"ELA Compression Anomaly: Detected {len(ela_res['suspicious_regions'])} digitally altered "
                f"block(s) with peak compression error {ela_res['max_error']} (Confidence: {ela_res['tamper_confidence']*100:.1f}%)."
            )

        # 3. Evaluate High-Frequency Noise Residual Signals (Anti-Flattening)
        if noise_res["noise_tamper_detected"]:
            is_tampered = True
            flagged_reasons.append(
                f"Sensor Noise Discontinuity: Detected {len(noise_res['anomalous_regions'])} anomalous noise region(s) "
                f"indicating digital whiteout or spliced synthetic text (Confidence: {noise_res['noise_confidence']*100:.1f}%)."
            )

        # 4. Evaluate Metadata Software Signatures
        if meta_res.get("suspicious_editor_detected"):
            is_tampered = True
            flagged_reasons.append(
                f"Software Signature Mismatch: Document created or modified in '{meta_res['matched_editor']}', "
                f"rather than official hospital billing software."
            )

        # 5. Composite Confidence & Risk Classification
        # Multi-signal ensemble weighting
        w_ela = 0.50
        w_noise = 0.35
        w_meta = 0.15

        meta_score = 0.90 if meta_res.get("suspicious_editor_detected") else 0.0
        weighted_average = (
            (ela_res["tamper_confidence"] * w_ela) +
            (noise_res["noise_confidence"] * w_noise) +
            (meta_score * w_meta)
        )

        # Max individual signal prevents a strong single detector (e.g. noise on flattened bill)
        # from being dragged down by a zero in another detector
        max_single_signal = max(ela_res["tamper_confidence"], noise_res["noise_confidence"], meta_score)
        
        # Boost confidence when multiple independent signals agree
        signals_agreed = sum([
            1 if ela_res["tamper_detected"] else 0,
            1 if noise_res["noise_tamper_detected"] else 0,
            1 if meta_res.get("suspicious_editor_detected") else 0
        ])

        only_metadata_hit = (
            signals_agreed == 1
            and bool(meta_res.get("suspicious_editor_detected"))
            and not ela_res["tamper_detected"]
            and not noise_res["noise_tamper_detected"]
        )

        if signals_agreed >= 2:
            composite_score = min(max(weighted_average * 1.35, 0.88), 0.99)
        elif only_metadata_hit:
            # Metadata alone without pixel/noise corroboration warrants SIU review, not confirmed forgery
            composite_score = min(max(weighted_average, 0.48), 0.58)
        elif signals_agreed == 1:
            # Single pixel-level detector strong alert (e.g. Noise shield catching flattened edit)
            composite_score = max(weighted_average, max_single_signal * 0.82)
        else:
            composite_score = weighted_average

        composite_score = round(composite_score, 3)

        if composite_score >= 0.65:
            overall_risk = "TAMPERING_CONFIRMED"
            is_tampered = True
        elif composite_score >= 0.35:
            overall_risk = "SUSPICIOUS_REQUIRES_REVIEW"
            is_tampered = True
        else:
            overall_risk = "AUTHENTIC_CLEAN"
            is_tampered = False

        # 6. Generate Annotated Visual Evidence (Drawing all flagged boxes)
        annotated_image = ela_res["original_image"].copy()
        draw = ImageDraw.Draw(annotated_image)

        # Draw ELA boxes in Red
        for reg in ela_res["suspicious_regions"]:
            bx = (reg["x"], reg["y"], reg["x"] + reg["width"], reg["y"] + reg["height"])
            draw.rectangle(bx, outline=(220, 20, 60), width=4)
            draw.text((reg["x"], max(0, reg["y"] - 18)), "FLAGGED: ELA Compression Splice", fill=(220, 20, 60))

        # Draw Noise Discontinuity boxes in Orange
        for n_reg in noise_res.get("anomalous_regions", []):
            if "box" in n_reg:
                bx, by, bw, bh = n_reg["box"]
                nbx = (bx, by, bx + bw, by + bh)
            elif "x" in n_reg:
                nbx = (n_reg["x"], n_reg["y"], n_reg["x"] + n_reg["width"], n_reg["y"] + n_reg["height"])
            else:
                continue
            draw.rectangle(nbx, outline=(255, 140, 0), width=2)

        return {
            "tamper_detected": is_tampered,
            "overall_fraud_risk": overall_risk,
            "composite_confidence": composite_score,
            "flagged_reasons": flagged_reasons,
            "ela_metrics": {
                "confidence": ela_res["tamper_confidence"],
                "max_error": ela_res["max_error"],
                "paper_baseline_noise": ela_res["paper_baseline_noise"],
                "suspicious_regions_count": len(ela_res["suspicious_regions"]),
                "dqt_estimated_quality": ela_res.get("estimated_primary_quality"),
                "effective_quality": ela_res.get("effective_quality"),
            },
            "noise_metrics": {
                "confidence": noise_res["noise_confidence"],
                "baseline_sensor_noise": noise_res["baseline_paper_noise"],
                "anomalous_regions_count": len(noise_res["anomalous_regions"])
            },
            "metadata_metrics": {
                "software": meta_res.get("software"),
                "suspicious_editor": meta_res.get("suspicious_editor_detected"),
                "is_trusted_billing": meta_res.get("is_trusted_billing_system")
            },
            "visual_evidence": {
                "annotated_image": annotated_image,
                "ela_heatmap": ela_res["heatmap_image"],
                "noise_heatmap": noise_res["noise_heatmap"]
            }
        }
