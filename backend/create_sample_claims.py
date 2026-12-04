from pathlib import Path
import pymupdf
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
SAMPLE_DIR = ROOT / "data" / "sample_claims"

claims = [
    (
        "01_valid_claim",
        "POL-1001", "Aarav Sharma", "2026-11-20",
        "2026-11-25", "collision", "45000",
        "Valid vehicle collision claim."
    ),
    (
        "02_expired_policy",
        "POL-1002", "Meera Rao", "2026-11-20",
        "2026-11-25", "collision", "32000",
        "Policy status: EXPIRED. Claim is outside the policy period."
    ),
    (
        "03_waiting_period",
        "POL-1003", "Rohan Das", "2026-11-10",
        "2026-11-12", "medical", "18000",
        "Policy started on 2026-11-01. Waiting period: 30 days."
    ),
    (
        "04_excluded_damage",
        "POL-1004", "Ananya Sen", "2026-11-18",
        "2026-11-22", "water_damage", "27000",
        "Policy exclusion: damage caused by gradual water leakage."
    ),
    (
        "05_duplicate_claim",
        "POL-1005", "Kabir Mehta", "2026-11-15",
        "2026-11-20", "theft", "55000",
        "Duplicate scenario: same incident reference DUP-5001."
    ),
    (
        "06_blurry_scan_visual_mismatch",
        "POL-1006", "Diya Nair", "2026-11-21",
        "2026-11-26", "collision", "38000",
        "Claim describes collision damage. Attached evidence requires review."
    ),
]


def create_pdf(folder, claim):
    policy, name, incident, filing, damage, amount, note = claim

    pdf = pymupdf.open()
    page = pdf.new_page()

    content = f"""
INSURANCE CLAIM FORM

Policy Number: {policy}
Claimant Name: {name}
Incident Date: {incident}
Filing Date: {filing}
Damage Type: {damage}
Claimed Amount: {amount}

Item: Repair work | {amount}

Additional Information:
{note}
"""

    page.insert_text(
        (50, 60),
        content,
        fontsize=11,
        fontname="helv",
    )

    output = SAMPLE_DIR / folder / "claim.pdf"
    pdf.save(output)
    pdf.close()


for folder, policy, name, incident, filing, damage, amount, note in claims:
    create_pdf(
        folder,
        (policy, name, incident, filing, damage, amount, note),
    )


# Create a blurry scanned document for the final scenario.
scan_folder = SAMPLE_DIR / "06_blurry_scan_visual_mismatch"

image = Image.new("RGB", (500, 300), "white")
draw = ImageDraw.Draw(image)

draw.text(
    (20, 30),
    "INSURANCE CLAIM DOCUMENT",
    fill="black",
)

draw.text(
    (20, 90),
    "Policy Number: POL-1006",
    fill="black",
)

draw.text(
    (20, 130),
    "Damage Type: collision",
    fill="black",
)

draw.text(
    (20, 170),
    "Claimed Amount: 38000",
    fill="black",
)

image = image.resize((150, 90))
image = image.resize((500, 300))
image = image.filter(ImageFilter.GaussianBlur(radius=2))

scan_path = scan_folder / "blurry_scan.png"
image.save(scan_path)

print("Created six synthetic claim PDFs and one blurry scan.")