"""
IntelliClaim - Forensic Demonstration & Verification Script
===========================================================
Executes Error Level Analysis (ELA) and Metadata Inspection on:
1. Genuine Apollo Hospital Bill
2. Tampered Apollo Hospital Bill (Spliced Total Amount: Rs. 95,000)

Produces side-by-side visual comparison proof in:
`tests/sample_bills/forensic_comparison_output.png`
"""

import os
import sys
from PIL import Image, ImageDraw

# Add project root to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.app.services.forensics.ela_analyzer import ELAAnalyzer
from backend.app.services.forensics.metadata_inspector import MetadataInspector
from tests.generate_test_bills import generate_bills


def run_forensic_test():
    print("=" * 75)
    print("  INTELLICLAIM FORENSIC ENGINE: VERIFICATION & DEMONSTRATION")
    print("=" * 75)

    sample_dir = os.path.join("tests", "sample_bills")
    genuine_path = os.path.join(sample_dir, "apollo_bill_genuine.jpg")
    tampered_path = os.path.join(sample_dir, "apollo_bill_tampered.jpg")

    # 1. Regenerate fresh test bills to ensure EXIF and tamper artifacts are up-to-date
    print("\n[*] Generating sample hospital bills (genuine vs. tampered)...")
    generate_bills(sample_dir)

    ela = ELAAnalyzer(resave_quality=90, scale_factor=20.0)
    meta = MetadataInspector()

    # 2. Analyze Genuine Bill
    print("\n[+] ANALYZING CASE 1: Genuine Apollo Hospital Discharge Bill...")
    res_gen = ela.analyze(genuine_path)
    meta_gen = meta.analyze(genuine_path)

    print(f"    - Tamper Detected    : {res_gen['tamper_detected']}")
    print(f"    - Tamper Confidence  : {res_gen['tamper_confidence'] * 100:.1f}%")
    print(f"    - Mean Error / Std   : {res_gen['mean_error']} / {res_gen['std_error']}")
    print(f"    - Max Error          : {res_gen['max_error']}")
    print(f"    - Suspicious Regions : {len(res_gen['suspicious_regions'])}")
    print(f"    - Metadata Software  : {meta_gen.get('software') or 'Clean / Billing Export'}")
    print(f"    - Forensic Status    : {'CLEAN (PASS)' if not res_gen['tamper_detected'] else 'FLAGGED'}")

    # 3. Analyze Tampered Bill
    print("\n[+] ANALYZING CASE 2: Digitally Tampered Apollo Hospital Bill...")
    res_tamp = ela.analyze(tampered_path)
    meta_tamp = meta.analyze(tampered_path)

    print(f"    - Tamper Detected    : {res_tamp['tamper_detected']}")
    print(f"    - Tamper Confidence  : {res_tamp['tamper_confidence'] * 100:.1f}%")
    print(f"    - Mean Error / Std   : {res_tamp['mean_error']} / {res_tamp['std_error']}")
    print(f"    - Max Error          : {res_tamp['max_error']}")
    print(f"    - Suspicious Regions : {len(res_tamp['suspicious_regions'])}")
    print(f"    - Metadata Software  : {meta_tamp.get('software') or 'Unknown'}")
    print(f"    - Editor Detected    : {meta_tamp.get('suspicious_editor_detected')}")
    print(f"    - Forensic Status    : {'TAMPERING CONFIRMED (FLAGGED)' if res_tamp['tamper_detected'] else 'MISSED'}")

    # 4. Generate Side-by-Side Visual Proof Image
    print("\n[*] Generating side-by-side visual forensic comparison proof...")
    create_comparison_image(
        orig_gen=res_gen["original_image"],
        ela_gen=res_gen["heatmap_image"],
        orig_tamp=res_tamp["original_image"],
        ela_tamp=res_tamp["heatmap_image"],
        suspicious_boxes=res_tamp["suspicious_regions"],
        output_path=os.path.join(sample_dir, "forensic_comparison_output.png")
    )

    print("=" * 75)
    print("  VERIFICATION SUMMARY:")
    print(f"  • Genuine Bill Result  : {'[PASS] Verified Authentic' if not res_gen['tamper_detected'] else '[FAIL]'}")
    print(f"  • Tampered Bill Result : {'[PASS] Tampering Successfully Detected' if res_tamp['tamper_detected'] else '[FAIL]'}")
    print(f"  • Visual Proof Saved At: {os.path.join(sample_dir, 'forensic_comparison_output.png')}")
    print("=" * 75)


def create_comparison_image(orig_gen, ela_gen, orig_tamp, ela_tamp, suspicious_boxes, output_path: str):
    """Creates a 2x2 grid showing genuine vs tampered original and ELA heatmaps."""
    w, h = orig_gen.size
    thumb_w, thumb_h = 450, 600

    # Draw bounding boxes on tampered original copy
    tamp_annotated = orig_tamp.copy()
    draw = ImageDraw.Draw(tamp_annotated)
    for reg in suspicious_boxes:
        bx = (reg["x"], reg["y"], reg["x"] + reg["width"], reg["y"] + reg["height"])
        draw.rectangle(bx, outline=(255, 0, 0), width=4)
        draw.text((reg["x"], max(0, reg["y"] - 18)), f"TAMPER CLUSTER (Intensity: {reg['peak_intensity']})", fill=(255, 0, 0))

    # Resize all for side-by-side presentation
    img1 = orig_gen.resize((thumb_w, thumb_h), Image.Resampling.LANCZOS)
    img2 = ela_gen.resize((thumb_w, thumb_h), Image.Resampling.LANCZOS)
    img3 = tamp_annotated.resize((thumb_w, thumb_h), Image.Resampling.LANCZOS)
    img4 = ela_tamp.resize((thumb_w, thumb_h), Image.Resampling.LANCZOS)

    # 2x2 Canvas with Header Banners
    banner_h = 40
    canvas_w = thumb_w * 2 + 30
    canvas_h = (thumb_h + banner_h) * 2 + 40
    canvas = Image.new("RGB", (canvas_w, canvas_h), color=(240, 242, 245))
    c_draw = ImageDraw.Draw(canvas)

    # Row 1: Genuine Bill
    c_draw.rectangle([(10, 10), (thumb_w + 10, 10 + banner_h)], fill=(30, 120, 60))
    c_draw.text((20, 20), "CASE 1: GENUINE BILL (Rs. 50,000) - ORIGINAL", fill=(255, 255, 255))
    canvas.paste(img1, (10, 10 + banner_h))

    c_draw.rectangle([(thumb_w + 20, 10), (canvas_w - 10, 10 + banner_h)], fill=(30, 120, 60))
    c_draw.text((thumb_w + 30, 20), "CASE 1: ELA HEATMAP (UNIFORM COMPRESSION NOISE)", fill=(255, 255, 255))
    canvas.paste(img2, (thumb_w + 20, 10 + banner_h))

    # Row 2: Tampered Bill
    row2_y = thumb_h + banner_h + 20
    c_draw.rectangle([(10, row2_y), (thumb_w + 10, row2_y + banner_h)], fill=(180, 40, 40))
    c_draw.text((20, row2_y + 10), "CASE 2: TAMPERED BILL (SPLICED TO Rs. 95,000) - FLAGGED", fill=(255, 255, 255))
    canvas.paste(img3, (10, row2_y + banner_h))

    c_draw.rectangle([(thumb_w + 20, row2_y), (canvas_w - 10, row2_y + banner_h)], fill=(180, 40, 40))
    c_draw.text((thumb_w + 30, row2_y + 10), "CASE 2: ELA HEATMAP (SPLICED AMOUNTS GLOW BRIGHT)", fill=(255, 255, 255))
    canvas.paste(img4, (thumb_w + 20, row2_y + banner_h))

    canvas.save(output_path)


if __name__ == "__main__":
    run_forensic_test()
