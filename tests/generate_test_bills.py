"""
IntelliClaim - Test Medical Bill Generator
==========================================
Generates realistic Indian hospital invoice scans:
1. Genuine Apollo Hospitals Bill (Original ₹50,000)
2. Tampered Apollo Hospitals Bill (Spliced to ₹95,000 with Photoshop artifacts)
"""

import os
from PIL import Image, ImageDraw, ImageFont, ImageFilter

try:
    import piexif
except ImportError:
    piexif = None


def create_base_hospital_bill(total_amount_str: str = "Rs. 50,000.00", room_days: int = 2, room_rent: str = "Rs. 8,000.00") -> Image.Image:
    """Creates a realistic hospital bill canvas using PIL."""
    width, height = 900, 1200
    img = Image.new("RGB", (width, height), color=(252, 252, 250)) # Realistic paper tone
    draw = ImageDraw.Draw(img)

    # 1. Hospital Header
    header_color = (15, 60, 120)
    text_color = (30, 30, 30)
    line_color = (200, 200, 200)

    # Outer document border
    draw.rectangle([(20, 20), (width - 20, height - 20)], outline=(180, 180, 180), width=1)

    # Header section
    draw.rectangle([(40, 40), (width - 40, 150)], fill=(240, 245, 252), outline=header_color, width=2)
    draw.text((60, 55), "APOLLO HOSPITALS ENTERPRISE LTD.", fill=header_color)
    draw.text((60, 75), "21 Greams Lane, Thousand Lights, Chennai, Tamil Nadu - 600006", fill=(80, 80, 80))
    draw.text((60, 95), "ROHINI HOSPITAL CODE: 8900012345678 | GSTIN: 33AAAAA0000A1Z5", fill=(100, 100, 100))
    draw.text((60, 115), "NABH ACCREDITED TERTIARY CARE FACILITY", fill=(20, 120, 40))

    # Document Title
    draw.text((320, 170), "INPATIENT FINAL DISCHARGE BILL", fill=header_color)
    draw.line([(320, 190), (580, 190)], fill=header_color, width=2)

    # 2. Patient & Policy Details
    draw.rectangle([(40, 210), (width - 40, 320)], outline=line_color, width=1)
    draw.text((60, 225), "Patient Name  : AMIT KUMAR", fill=text_color)
    draw.text((60, 245), "Age / Gender  : 42 Yrs / Male", fill=text_color)
    draw.text((60, 265), "IP Number     : IP-2026-8921", fill=text_color)
    draw.text((60, 285), "Treating Doc  : Dr. S. K. Narayanan (NMC: 48921-TN)", fill=text_color)

    draw.text((480, 225), "Policy No     : STAR-HLT-9821482", fill=text_color)
    draw.text((480, 245), "TPA Ref No    : MEDI-AST-772910", fill=text_color)
    draw.text((480, 265), "Admission Dt  : 12-Nov-2026 10:30 AM", fill=text_color)
    draw.text((480, 285), "Discharge Dt  : 14-Nov-2026 04:15 PM", fill=text_color)

    # 3. Itemized Medical Billing Table
    table_top = 350
    draw.rectangle([(40, table_top), (width - 40, table_top + 35)], fill=(230, 235, 245), outline=header_color)
    draw.text((50, table_top + 10), "S.No", fill=header_color)
    draw.text((110, table_top + 10), "Particulars / Medical Services", fill=header_color)
    draw.text((500, table_top + 10), "Category", fill=header_color)
    draw.text((660, table_top + 10), "Qty/Days", fill=header_color)
    draw.text((770, table_top + 10), "Amount (INR)", fill=header_color)

    items = [
        ("1", f"Twin Sharing Room Bed Charges ({room_days} Days)", "ROOM_RENT", str(room_days), room_rent),
        ("2", "Laparoscopic Appendectomy Procedure Charge", "SURGERY", "1", "Rs. 32,000.00"),
        ("3", "Operation Theatre & Anesthesia Charges", "OT_CHARGES", "1", "Rs.  5,000.00"),
        ("4", "Routine Inpatient Diagnostics (CBC, USG)", "INVESTIGATION", "1", "Rs.  2,000.00"),
        ("5", "Post-Op Antibiotics & IV Fluids (Hospital Supply)", "PHARMACY", "Lot", "Rs.  5,000.00"),
        ("6", "Duty Medical Officer & Nursing Charges", "NURSING", "1", "Rs.  3,000.00"),
    ]

    current_y = table_top + 45
    for item in items:
        draw.line([(40, current_y - 5), (width - 40, current_y - 5)], fill=line_color, width=1)
        draw.text((55, current_y), item[0], fill=text_color)
        draw.text((110, current_y), item[1], fill=text_color)
        draw.text((500, current_y), item[2], fill=(80, 80, 80))
        draw.text((680, current_y), item[3], fill=text_color)
        draw.text((760, current_y), item[4], fill=text_color)
        current_y += 35

    draw.line([(40, current_y), (width - 40, current_y)], fill=header_color, width=2)

    # 4. Total Amount Block
    current_y += 20
    draw.rectangle([(520, current_y), (width - 40, current_y + 50)], fill=(245, 248, 255), outline=header_color, width=2)
    draw.text((535, current_y + 15), "TOTAL ADMISSIBLE CLAIM:", fill=header_color)
    draw.text((740, current_y + 15), total_amount_str, fill=(180, 20, 20))

    # 5. Signatures and Stamp Footer
    footer_y = 1000
    draw.line([(40, footer_y), (width - 40, footer_y)], fill=line_color, width=1)
    draw.text((60, footer_y + 20), "Prepared by: S. Revathi (Billing Desk)", fill=(100, 100, 100))
    draw.text((60, footer_y + 40), "Authorized Signatory: Apollo Hospitals Ltd.", fill=(100, 100, 100))

    # Draw simulated circular hospital stamp
    stamp_center = (750, footer_y + 50)
    draw.ellipse([(stamp_center[0] - 45, stamp_center[1] - 45), (stamp_center[0] + 45, stamp_center[1] + 45)], outline=(160, 40, 40), width=2)
    draw.text((stamp_center[0] - 30, stamp_center[1] - 15), "APOLLO HOSPITALS", fill=(160, 40, 40))
    draw.text((stamp_center[0] - 22, stamp_center[1] + 5), "* CHENNAI *", fill=(160, 40, 40))

    return img


def generate_bills(output_dir: str = "tests/sample_bills"):
    """Generates both the genuine bill and the digitally tampered bill."""
    os.makedirs(output_dir, exist_ok=True)

    genuine_path = os.path.join(output_dir, "apollo_bill_genuine.jpg")
    tampered_path = os.path.join(output_dir, "apollo_bill_tampered.jpg")

    # --- 1. GENERATE GENUINE BILL ---
    img_genuine = create_base_hospital_bill(
        total_amount_str="Rs. 50,000.00",
        room_days=2,
        room_rent="Rs.  8,000.00"
    )
    # Save as uniform first-generation JPEG
    img_genuine.save(genuine_path, format="JPEG", quality=88)
    print(f"[+] Genuine bill created: {genuine_path} (Original Total: Rs. 50,000.00)")

    # --- 2. GENERATE DIGITALLY TAMPERED BILL ---
    # Load genuine image to simulate a fraudster opening it in an editor
    tampered = Image.open(genuine_path).convert("RGB")
    tamper_draw = ImageDraw.Draw(tampered)

    # Fraudster splices a white box over the total amount and overwrites it with 95,000
    # Coordinates of Total Amount: X: ~735 to 870, Y: ~580 to 625
    # Also alters room rent to 45,000
    tamper_draw.rectangle([(735, 580), (875, 625)], fill=(255, 255, 255))
    tamper_draw.text((740, 595), "Rs. 95,000.00", fill=(210, 0, 0))

    # Also splice room rent from Rs. 8,000 to Rs. 48,000
    tamper_draw.rectangle([(755, 385), (860, 415)], fill=(255, 255, 255))
    tamper_draw.text((760, 395), "Rs. 48,000.00", fill=(30, 30, 30))

    # Splice room days from 2 to 7
    tamper_draw.rectangle([(670, 385), (710, 415)], fill=(255, 255, 255))
    tamper_draw.text((680, 395), "7", fill=(30, 30, 30))

    # Add suspicious EXIF metadata indicating Adobe Photoshop if piexif is available
    if piexif is not None:
        try:
            zeroth_ifd = {
                piexif.ImageIFD.Software: "Adobe Photoshop 2024 (Windows)",
                piexif.ImageIFD.Make: "HP ScanJet Pro 3000",
                piexif.ImageIFD.Model: "s3 Sheet-feed Scanner"
            }
            exif_dict = {"0th": zeroth_ifd}
            exif_bytes = piexif.dump(exif_dict)
            tampered.save(tampered_path, format="JPEG", quality=95, exif=exif_bytes)
        except Exception:
            tampered.save(tampered_path, format="JPEG", quality=95)
    else:
        tampered.save(tampered_path, format="JPEG", quality=95)

    print(f"[+] Tampered bill created: {tampered_path} (Spliced Total: Rs. 95,000.00 + Photoshop Signature)")


if __name__ == "__main__":
    generate_bills()
