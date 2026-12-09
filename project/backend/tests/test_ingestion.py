from src.ingestion.pipeline import (
    normalize_date,
    build_extracted_claim,
    extract_claim_fields,
    validate_extracted_claim,
    extract_line_items,
    reconcile_amounts,
    validate_file,
    extract_text_from_pdf,
    extract_multiple_files_async,
    extract_text_from_image,
    extract_document_pages,
    extract_multiple_documents_async,
    extract_pdf_pages,
    extract_tables_from_pdf,
    extract_line_items_from_tables,
)

import pymupdf
from pathlib import Path
from PIL import Image, ImageDraw
import pytest
from pydantic import ValidationError

def test_normalize_date():
    result = normalize_date("20/11/2026")

    assert result == "2026-11-20"

def test_normalize_invalid_date():
    result = normalize_date("not-a-date")

    assert result is None

def test_extract_damage_type():
    documents = {
        "claim.pdf": "Damage Type: Water Damage"
    }

    result = extract_claim_fields(documents)

    assert result["damage_type"] == "water_damage"

def test_missing_claim_fields():
    documents = {
        "incomplete.pdf": "Claimant: Rahul Sharma"
    }

    result = extract_claim_fields(documents)

    assert result["policy_number"] is None
    assert result["claimed_amount"] is None
    assert "POLICY_NUMBER_MISSING" in result["extraction_warnings"]

def test_invalid_damage_type_rejected():
    claim_data = {
        "damage_type": "earthquake",
        "extraction_confidence": 0.5
    }

    with pytest.raises(ValidationError):
        validate_extracted_claim(claim_data)

def test_invalid_extraction_confidence_rejected():
    claim_data = {
        "extraction_confidence": 1.5
    }

    with pytest.raises(ValidationError):
        validate_extracted_claim(claim_data)

def test_extract_line_items():
    text = """
    Item: Front bumper | 150000
    Item: Headlight | 70000
    Item: Labour charges | 30000
    """

    result = extract_line_items(text)

    assert len(result) == 3
    assert result[0]["description"] == "Front bumper"
    assert result[0]["amount"] == 150000.0
    assert result[1]["amount"] == 70000.0
    assert result[2]["amount"] == 30000.0

def test_amount_reconciliation():
    line_items = [
        {"description": "Front bumper", "amount": 150000},
        {"description": "Headlight", "amount": 70000},
        {"description": "Labour charges", "amount": 30000},
    ]

    result = reconcile_amounts(line_items, 250000)

    assert result["line_items_total"] == 250000
    assert result["amounts_match"] is True
    assert result["warning"] is None

def test_amount_mismatch_detected():
    line_items = [
        {"description": "Front bumper", "amount": 150000},
        {"description": "Headlight", "amount": 70000},
        {"description": "Labour charges", "amount": 30000},
    ]

    result = reconcile_amounts(line_items, 260000)

    assert result["line_items_total"] == 250000
    assert result["difference"] == 10000
    assert result["amounts_match"] is False
    assert result["warning"] == "AMOUNT_MISMATCH"

def test_missing_claimed_amount():
    line_items = [
        {"description": "Front bumper", "amount": 150000},
        {"description": "Headlight", "amount": 70000},
    ]

    result = reconcile_amounts(line_items, None)

    assert result["line_items_total"] is None
    assert result["difference"] is None
    assert result["amounts_match"] is False
    assert result["warning"] == "CLAIMED_AMOUNT_MISSING"

def test_unsupported_file_rejected(tmp_path):
    fake_file = tmp_path / "document.txt"
    fake_file.write_text("This is not a supported claim document.")

    with pytest.raises(ValueError):
        validate_file(str(fake_file))

def test_valid_pdf_accepted(tmp_path):
    pdf_file = tmp_path / "claim.pdf"

    pdf_file.write_bytes(b"%PDF-1.4\n")

    result = validate_file(str(pdf_file))

    assert result == pdf_file

def test_extract_text_from_pdf():
    pdf_path = "test_invoice.pdf"

    result = extract_text_from_pdf(pdf_path)

    assert isinstance(result, str)
    assert result.strip() != ""

def test_extract_text_from_image(tmp_path):
    image_path = tmp_path / "sample.png"

    image = Image.new("RGB", (800, 200), color="white")
    draw = ImageDraw.Draw(image)
    draw.text((30, 70), "Sample document text", fill="black")
    image.save(image_path)

    result = extract_text_from_image(str(image_path))

    assert isinstance(result, str)
    assert result.strip() != ""

@pytest.mark.asyncio
async def test_extract_multiple_files_async(tmp_path):
    image_paths = []

    for index in range(2):
        image_path = tmp_path / f"document_{index}.png"

        image = Image.new("RGB", (800, 200), color="white")
        draw = ImageDraw.Draw(image)
        draw.text((30, 70), f"Document number {index}", fill="black")
        image.save(image_path)

        image_paths.append(str(image_path))

    results = await extract_multiple_files_async(image_paths)

    assert isinstance(results, dict)
    assert len(results) == len(image_paths)

    for path in image_paths:

        filename = Path(path).name
        assert filename in results
        assert isinstance(results[filename], str)
        assert results[filename].strip() != ""

def test_amount_mismatch_warning_in_final_claim():
    claim_data = {
        "policy_number": None,
        "claimant_name": None,
        "incident_date": None,
        "filing_date": None,
        "damage_type": None,
        "claimed_amount": 1000.0,
        "line_items": [],
        "field_provenance": {},
        "extraction_confidence": 0.0,
        "extraction_warnings": [],
        "amount_reconciliation": {
            "line_items_total": 900.0,
            "difference": 100.0,
            "amounts_match": False,
            "warning": "AMOUNT_MISMATCH",
        },
    }

    claim = build_extracted_claim(claim_data)

    assert "AMOUNT_MISMATCH" in claim.extraction_warnings
    assert "amount_reconciliation" not in claim.model_dump()

def test_invalid_dates_do_not_increase_confidence():
    documents = {
        "claim.pdf": """
        Policy Number: ABC123
        Claimant Name: Test Claimant
        Claimed Amount: 1000
        Incident Date: 2026-15-45
        Filing Date: 2026-13-40
        Damage Type: Collision
        """
    }

    result = extract_claim_fields(documents)

    assert result["incident_date"] is None
    assert result["filing_date"] is None
    assert "INCIDENT_DATE_INVALID" in result["extraction_warnings"]
    assert "FILING_DATE_INVALID" in result["extraction_warnings"]

    # Four valid fields out of six.
    assert result["extraction_confidence"] == 4 / 6

def test_extract_pdf_pages_preserves_page_numbers(tmp_path):
    pdf_path = tmp_path / "multi_page.pdf"

    document = pymupdf.open()

    first_page = document.new_page()
    first_page.insert_text(
        (72, 72),
        "This is sample text on the first page of the document."
    )

    second_page = document.new_page()
    second_page.insert_text(
        (72, 72),
        "This is sample text on the second page of the document."
    )

    document.save(pdf_path)
    document.close()

    pages = extract_pdf_pages(str(pdf_path))

    assert len(pages) == 2
    assert pages[0]["page_number"] == 1
    assert pages[1]["page_number"] == 2
    assert isinstance(pages[0]["text"], str)
    assert isinstance(pages[1]["text"], str)
    assert pages[0]["text"]
    assert pages[1]["text"]
    assert pages[0]["extraction_method"] == "text"
    assert pages[1]["extraction_method"] == "text"

def test_field_provenance_tracks_correct_pdf_page(tmp_path):
    pdf_path = tmp_path / "provenance_test.pdf"

    document = pymupdf.open()

    # Page 1 contains unrelated text.
    first_page = document.new_page()
    first_page.insert_text(
        (72, 72),
        "This page contains general document information "
        "and does not contain the policy number."
    )

    # Page 2 contains the policy number.
    second_page = document.new_page()
    second_page.insert_text(
        (72, 72),
        "Policy Number: SAMPLE-POLICY-123\n"
        "This page contains the policy information "
        "and additional details about the insurance claim."
    )

    document.save(pdf_path)
    document.close()

    extracted_text = extract_text_from_pdf(str(pdf_path))

    documents = {
        pdf_path.name: extracted_text
    }

    claim_data = extract_claim_fields(documents)

    provenance = claim_data["field_provenance"]["policy_number"]

    assert provenance["source_file"] == pdf_path.name
    assert provenance["page_number"] == 2
    assert 0.0 <= provenance["field_confidence"] <= 1.0

def test_missing_field_source_does_not_crash(monkeypatch):

    import src.ingestion.pipeline as pipeline

    documents = {
        "claim.pdf": [
            {
                "page_number": 1,
                "text": "Policy Number: SAMPLE-POLICY-456",
                "extraction_method": "text",
            }
        ]
    }

    monkeypatch.setattr(
        pipeline,
        "find_field_source",
        lambda documents, search_text: None
    )

    claim_data = extract_claim_fields(documents)

    assert claim_data["policy_number"] == "SAMPLE-POLICY-456"
    assert "policy_number" not in claim_data["field_provenance"]

def test_extract_document_pages_from_image(tmp_path):
    image_path = tmp_path / "sample.png"

    image = Image.new("RGB", (600, 200), "white")
    draw = ImageDraw.Draw(image)
    draw.text(
        (20, 50),
        "Claim Number: 12345",
        fill="black"
    )
    image.save(image_path)

    pages = extract_document_pages(str(image_path))

    assert len(pages) == 1
    assert pages[0]["page_number"] == 1
    assert pages[0]["extraction_method"] == "ocr"
    assert isinstance(pages[0]["text"], str)

@pytest.mark.asyncio
async def test_extract_multiple_documents_async(tmp_path):
    image_paths = []

    for index in range(2):
        image_path = tmp_path / f"document_{index}.png"

        image = Image.new("RGB", (600, 200), "white")
        draw = ImageDraw.Draw(image)
        draw.text(
            (20, 50),
            f"Document {index}",
            fill="black"
        )
        image.save(image_path)

        image_paths.append(str(image_path))

    documents, errors = await extract_multiple_documents_async(image_paths)

    assert len(documents) == 2
    assert errors == {}

    for pages in documents.values():
        assert len(pages) == 1
        assert pages[0]["page_number"] == 1
        assert pages[0]["extraction_method"] == "ocr"
        assert isinstance(pages[0]["text"], str)

def test_extract_tables_from_pdf(tmp_path):
    pdf_path = tmp_path / "invoice.pdf"

    document = pymupdf.open()
    page = document.new_page()

    rows = [
        ["Description", "Amount"],
        ["Repair", "15000"],
        ["Labour", "5000"],
    ]

    x_start = 50
    y_start = 50
    cell_width = 200
    cell_height = 40

    for row_index, row in enumerate(rows):
        for column_index, value in enumerate(row):
            x0 = x_start + column_index * cell_width
            y0 = y_start + row_index * cell_height

            rectangle = pymupdf.Rect(
                x0, y0,
                x0 + cell_width,
                y0 + cell_height
            )

            page.draw_rect(rectangle)
            page.insert_text(
                (x0 + 10, y0 + 25),
                value
            )

    document.save(pdf_path)
    document.close()

    tables = extract_tables_from_pdf(str(pdf_path))

    assert len(tables) >= 1
    assert tables[0]["page_number"] == 1
    assert len(tables[0]["rows"]) >= 2

def test_extract_document_pages_includes_tables(tmp_path):
    pdf_path = tmp_path / "invoice.pdf"

    document = pymupdf.open()
    page = document.new_page()

    rows = [
        ["Description", "Amount"],
        ["Repair", "15000"],
        ["Labour", "5000"],
    ]

    x_start = 50
    y_start = 50
    cell_width = 200
    cell_height = 40

    for row_index, row in enumerate(rows):
        for column_index, value in enumerate(row):
            x0 = x_start + column_index * cell_width
            y0 = y_start + row_index * cell_height

            rectangle = pymupdf.Rect(
                x0, y0,
                x0 + cell_width,
                y0 + cell_height
            )

            page.draw_rect(rectangle)
            page.insert_text((x0 + 10, y0 + 25), value)

    document.save(pdf_path)
    document.close()

    pages = extract_document_pages(str(pdf_path))

    assert len(pages) == 1
    assert pages[0]["page_number"] == 1
    assert "tables" in pages[0]
    assert len(pages[0]["tables"]) >= 1

def test_extract_line_items_from_tables():
    documents = {
        "invoice.pdf": [
            {
                "page_number": 1,
                "text": "",
                "extraction_method": "text",
                "tables": [
                    [
                        ["Description", "Amount"],
                        ["Repair", "15000"],
                        ["Labour", "5000"],
                        ["Painting", "8000"],
                    ]
                ],
            }
        ]
    }

    line_items = extract_line_items_from_tables(documents)

    assert len(line_items) == 3

    for item in line_items:
        assert "description" in item
        assert "amount" in item
        assert isinstance(item["amount"], float)

    # Test an invoice with separate Unit Price and Total columns.

    documents_with_multiple_columns = {
        "detailed_invoice.pdf": [
            {
                "page_number": 1,
                "text": "",
                "extraction_method": "text",
                "tables": [
                    [
                        ["Description", "Quantity", "Unit Price", "Total"],
                        ["Front Bumper", "2", "6000", "12000"],
                        ["Headlight", "1", "5000", "5000"],
                    ]
                ],
            }
        ]
    }

    line_items = extract_line_items_from_tables(
        documents_with_multiple_columns
    )

    assert len(line_items) == 2

    assert line_items[0]["description"] == "Front Bumper"
    assert line_items[0]["amount"] == 12000.0

    assert line_items[1]["description"] == "Headlight"
    assert line_items[1]["amount"] == 5000.0

def test_missing_tesseract_raises_clear_error(tmp_path, monkeypatch):

    import src.ingestion.pipeline as pipeline

    image_path = tmp_path / "test_image.png"

    image = Image.new("RGB", (100, 100), color="white")
    image.save(image_path)

    monkeypatch.setattr(
        pipeline.shutil,
        "which",
        lambda executable: None
    )

    with pytest.raises(
        RuntimeError,
        match="Tesseract OCR is not installed"
    ):
        pipeline.extract_text_from_image(str(image_path))

@pytest.mark.asyncio
async def test_extract_multiple_documents_records_failures(
    tmp_path, monkeypatch
):
    import src.ingestion.pipeline as pipeline

    good_path = tmp_path / "good.pdf"
    bad_path = tmp_path / "bad.pdf"

    good_path.write_bytes(b"%PDF-1.4\n")
    bad_path.write_bytes(b"%PDF-1.4\n")

    def fake_extract_document_pages(file_path):
        if Path(file_path).name == "bad.pdf":
            raise ValueError("Simulated corrupted document")

        return [
            {
                "page_number": 1,
                "text": "Sample claim document",
                "extraction_method": "text",
            }
        ]

    monkeypatch.setattr(
        pipeline,
        "extract_document_pages",
        fake_extract_document_pages
    )

    documents, errors = await pipeline.extract_multiple_documents_async(
        [str(good_path), str(bad_path)]
    )

    assert "good.pdf" in documents
    assert "bad.pdf" not in documents
    assert "bad.pdf" in errors
    assert "Simulated corrupted document" in errors["bad.pdf"]

@pytest.mark.asyncio
async def test_document_failure_appears_in_claim_warnings(monkeypatch):

    import src.ingestion.pipeline as pipeline

    async def fake_extract_multiple_documents_async(file_paths):
        return {}, {"broken.pdf": "Simulated extraction failure"}

    monkeypatch.setattr(
        pipeline,
        "extract_multiple_documents_async",
        fake_extract_multiple_documents_async
    )

    claim = await pipeline.extract_claim_data(
        ["broken.pdf"]
    )

    assert any(
        "DOCUMENT_PROCESSING_FAILED" in warning
        and "broken.pdf" in warning
        for warning in claim.extraction_warnings
    )