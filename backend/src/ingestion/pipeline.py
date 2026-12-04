from pathlib import Path

from src.ingestion.schemas import ExtractedClaim
import pymupdf
from datetime import datetime
import re
import pytesseract
import asyncio
from PIL import Image
import pdfplumber
import shutil

# Location of the Tesseract OCR engine on Windows
import shutil

tesseract_path = shutil.which("tesseract")

if tesseract_path:
    pytesseract.pytesseract.tesseract_cmd = tesseract_path

def ensure_tesseract_available() -> None:
    """
    Check whether Tesseract OCR is available.
    """
    if not shutil.which("tesseract"):
        raise RuntimeError(
            "Tesseract OCR is not installed or could not be found. "
            "Please install Tesseract and add it to your system PATH."
        )
# Supported file formats
SUPPORTED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".webp"}

# Maximum allowed file size: 15 MB
MAX_FILE_SIZE = 15 * 1024 * 1024

# Maximum number of pages in a PDF
MAX_PDF_PAGES = 30

def detect_file_type(file_path: Path) -> str:
    """
    Identify the actual file type using its signature.
    """

    with open(file_path, "rb") as file:
        header = file.read(16)

    # PDF signature
    if header.startswith(b"%PDF-"):
        return "pdf"

    # PNG signature
    if header.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"

    # JPEG signature
    if header.startswith(b"\xff\xd8\xff"):
        return "jpeg"

    # WEBP signature: RIFF....WEBP
    if (
        header.startswith(b"RIFF")
        and header[8:12] == b"WEBP"
    ):
        return "webp"

    raise ValueError("File contents do not match a supported format.")


def validate_file(file_path: str) -> Path:
    """
    Check whether an uploaded file is valid and supported.
    """

    path = Path(file_path)

    if not path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    if not path.is_file():
        raise ValueError("The supplied path is not a file.")

    if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
        raise ValueError("Unsupported file format.")

    actual_type = detect_file_type(path)

    extension_to_type = {
        ".pdf": "pdf",
        ".png": "png",
        ".jpg": "jpeg",
        ".jpeg": "jpeg",
        ".webp": "webp",
    }

    if extension_to_type[path.suffix.lower()] != actual_type:
        raise ValueError(
            "File extension does not match its actual content."
        )

    if path.stat().st_size > MAX_FILE_SIZE:
        raise ValueError("File exceeds the 15 MB size limit.")

    return path

def extract_text_from_pdf(file_path: str) -> str:
    """
    Extract text from a PDF.
    Automatically use OCR if a page has very little selectable text.
    """

    path = validate_file(file_path)

    if path.suffix.lower() != ".pdf":
        raise ValueError("This function only accepts PDF files.")

    extracted_pages = []

    with pymupdf.open(path) as pdf:

        if len(pdf) > MAX_PDF_PAGES:
            raise ValueError("PDF exceeds the 30-page limit.")

        for page_number, page in enumerate(pdf, start=1):

            page_text = page.get_text("text").strip()

            # If the page has very little text, use OCR
            if len(page_text) < 50:
                ensure_tesseract_available()
                pixmap = page.get_pixmap(dpi=200)

                image = Image.frombytes(
                    "RGB",
                    [pixmap.width, pixmap.height],
                    pixmap.samples
                )

                page_text = pytesseract.image_to_string(
                    image,
                    lang="eng"
                ).strip()

            extracted_pages.append(
                f"--- Page {page_number} ---\n{page_text}"
            )

    return "\n\n".join(extracted_pages)

def extract_pdf_pages(file_path: str) -> list[dict]:
    """
    Extract PDF text while preserving individual page numbers.
    Uses OCR when a page has very little selectable text.
    """
    path = validate_file(file_path)

    if path.suffix.lower() != ".pdf":
        raise ValueError("This function only accepts PDF files.")

    extracted_pages = []

    with pymupdf.open(path) as pdf:

        if len(pdf) > MAX_PDF_PAGES:
            raise ValueError("PDF exceeds the 30-page limit.")

        for page_number, page in enumerate(pdf, start=1):

            page_text = page.get_text("text").strip()
            extraction_method = "text"

            if len(page_text) < 50:
                extraction_method = "ocr"
                ensure_tesseract_available()
                pixmap = page.get_pixmap(dpi=200)

                image = Image.frombytes(
                    "RGB",
                    [pixmap.width, pixmap.height],
                    pixmap.samples
                )

                page_text = pytesseract.image_to_string(
                    image,
                    lang="eng"
                ).strip()

            extracted_pages.append({
                "page_number": page_number,
                "text": page_text,
                "extraction_method": extraction_method,
            })

    return extracted_pages

def extract_tables_from_pdf(file_path: str) -> list[dict]:
    """
    Extract tables from every page of a PDF.

    Returns each table with its source page number.
    """
    path = validate_file(file_path)

    if detect_file_type(path) != "pdf":
        raise ValueError("Table extraction requires a PDF file.")

    extracted_tables = []

    with pdfplumber.open(path) as pdf:
        if len(pdf.pages) > MAX_PDF_PAGES:
            raise ValueError(
                f"PDF exceeds the maximum limit of {MAX_PDF_PAGES} pages."
            )

        for page_number, page in enumerate(pdf.pages, start=1):
            tables = page.extract_tables()

            for table in tables:
                if not table:
                    continue

                extracted_tables.append({
                    "page_number": page_number,
                    "rows": table,
                })

    return extracted_tables

def extract_document_pages(file_path: str) -> list[dict]:
    """
    Extract a document into structured pages.

    PDF files retain page numbers, extraction methods,
    and detected tables. Images are treated as one OCR page.
    """
    path = validate_file(file_path)
    actual_type = detect_file_type(path)

    if actual_type == "pdf":
        pages = extract_pdf_pages(str(path))
        tables = extract_tables_from_pdf(str(path))

        for page in pages:
            page["tables"] = [
                table["rows"]
                for table in tables
                if table["page_number"] == page["page_number"]
            ]

        return pages

    ensure_tesseract_available()

    try:
      with Image.open(path) as image:
        text = pytesseract.image_to_string(
            image,
            lang="eng"
        ).strip()

    except Exception as error:
      raise ValueError(
        f"Could not perform OCR on image '{path.name}': {error}"
      ) from error

    return [{
        "page_number": 1,
        "text": text,
        "extraction_method": "ocr",
        "tables": [],
    }]

def extract_text_from_image(file_path: str) -> str:
    """
    Extract text from an image using Tesseract OCR.
    """

    path = validate_file(file_path)
    ensure_tesseract_available()

    if path.suffix.lower() == ".pdf":
        raise ValueError("This function only accepts image files.")

    try:
        with Image.open(path) as image:
            text = pytesseract.image_to_string(
                image,
                lang="eng"
            )

        return text.strip()

    except Exception as error:
        raise ValueError(
            f"Could not process image: {error}"
        ) from error


def extract_text_from_file(file_path: str) -> str:
    """
    Automatically extract text from a supported document.
    """

    path = validate_file(file_path)

    actual_type = detect_file_type(path)

    if actual_type == "pdf":
        return extract_text_from_pdf(str(path))

    return extract_text_from_image(str(path))

def extract_multiple_files(file_paths: list[str]) -> dict[str, str]:
    """
    Extract text from multiple claim documents.
    """

    extracted_documents = {}

    for file_path in file_paths:
        path = validate_file(file_path)

        extracted_text = extract_text_from_file(str(path))

        extracted_documents[path.name] = extracted_text

    return extracted_documents

async def extract_multiple_files_async(
    file_paths: list[str]
) -> dict[str, str]:
    """
    Process multiple documents asynchronously.
    Preserve successful results if individual files fail.
    """

    tasks = [
        asyncio.to_thread(extract_text_from_file, file_path)
        for file_path in file_paths
    ]

    results = await asyncio.gather(
        *tasks,
        return_exceptions=True
    )

    extracted_documents = {}

    for file_path, result in zip(file_paths, results):

        filename = Path(file_path).name

        if isinstance(result, Exception):
            print(f"WARNING: Could not process {filename}: {result}")
            continue

        extracted_documents[filename] = result

    return extracted_documents

async def extract_multiple_documents_async(
    file_paths: list[str]
) -> tuple[dict[str, list[dict]], dict[str, str]]:
    """
    Extract multiple documents asynchronously while preserving
    page numbers and extraction methods.
    """

    tasks = [
        asyncio.to_thread(extract_document_pages, file_path)
        for file_path in file_paths
    ]

    results = await asyncio.gather(
        *tasks,
        return_exceptions=True
    )

    extracted_documents = {}
    extraction_errors = {}

    for file_path, result in zip(file_paths, results):
        filename = Path(file_path).name

        if isinstance(result, Exception):
            extraction_errors[filename] = str(result)
            print(
                f"WARNING: Could not process {filename}: {result}"
            )
            continue

        extracted_documents[filename] = result

    return extracted_documents, extraction_errors

def normalize_date(date_text: str) -> str | None:
    """
    Convert supported date formats into YYYY-MM-DD.
    """

    formats = [
        "%Y-%m-%d",
        "%d/%m/%Y",
        "%d-%m-%Y",
    ]

    for date_format in formats:
        try:
            parsed_date = datetime.strptime(
                date_text.strip(),
                date_format
            )

            return parsed_date.strftime("%Y-%m-%d")

        except ValueError:
            continue

    return None

def extract_line_items(text: str) -> list[dict]:
    line_items = []

    pattern = re.compile(
        r"^\s*Item\s*:\s*(.+?)\s*\|\s*(?:₹|Rs\.?|INR)?\s*([\d,]+(?:\.\d{1,2})?)\s*$",
        re.IGNORECASE | re.MULTILINE
    )

    matches = pattern.finditer(text)

    for match in matches:
        description = match.group(1).strip()
        amount = float(match.group(2).replace(",", ""))

        line_items.append({
            "description": description,
            "amount": amount,
        })

    return line_items

def extract_line_items_from_tables(
    documents: dict
) -> list[dict]:
    """
    Extract invoice line items from detected PDF tables.
    Identify the correct amount column using table headers.
    """

    line_items = []

    amount_headers = {
        "total",
        "line total",
        "amount",
        "total amount",
        "line amount",
        "net amount",
    }

    description_headers = {
        "description",
        "item",
        "particulars",
        "service",
    }

    summary_headers = {
        "total",
        "subtotal",
        "sub total",
        "grand total",
        "tax",
        "gst",
        "vat",
    }

    for document in documents.values():

        if not isinstance(document, list):
            continue

        for page in document:

            for table in page.get("tables", []):

                if not table:
                    continue

                # Assume the first row contains column headers.
                header_row = [
                    str(cell or "").strip().lower()
                    for cell in table[0]
                ]

                # Find the description column.
                description_index = 0

                for index, header in enumerate(header_row):
                    if header in description_headers:
                        description_index = index
                        break

                # Find the correct amount column.
                amount_index = len(header_row) - 1

                for index, header in enumerate(header_row):
                    if header in amount_headers:
                        amount_index = index
                        break

                # Process the remaining rows.
                for row in table[1:]:

                    if not row:
                        continue

                    if (
                        description_index >= len(row)
                        or amount_index >= len(row)
                    ):
                        continue

                    description = str(
                        row[description_index] or ""
                    ).strip()

                    amount_text = str(
                        row[amount_index] or ""
                    ).strip()

                    if not description or not amount_text:
                        continue

                    if description.lower() in summary_headers:
                        continue

                    cleaned_amount = re.sub(
                        r"[₹$,\s]|Rs\.?|INR",
                        "",
                        amount_text,
                        flags=re.IGNORECASE,
                    )

                    try:
                        amount = float(cleaned_amount)
                    except ValueError:
                        continue

                    line_items.append({
                        "description": description,
                        "amount": amount,
                    })

    return line_items

def reconcile_amounts(
    line_items: list[dict],
    claimed_amount: float | None
) -> dict:

    if claimed_amount is None:
        return {
            "line_items_total": None,
            "difference": None,
            "amounts_match": False,
            "warning": "CLAIMED_AMOUNT_MISSING",
        }

    line_items_total = round(
        sum(item["amount"] for item in line_items),
        2
    )

    difference = round(claimed_amount - line_items_total, 2)

    return {
        "line_items_total": line_items_total,
        "difference": difference,
        "amounts_match": difference == 0,
        "warning": None if difference == 0 else "AMOUNT_MISMATCH",
    }

def extract_claim_fields(documents: dict[str, str]) -> dict:
    combined_text = "\n".join(
        "\n".join(page["text"] for page in document)
        if isinstance(document, list)
        else document
        for document in documents.values()
    )

    policy_match = re.search(
        r"Policy\s*(?:Number|No\.?)\s*[:#-]?\s*([A-Z0-9-]+)",
        combined_text,
        re.IGNORECASE
    )

    claimant_match = re.search(
        r"Claimant(?:\s+Name)?\s*[:#-]?\s*([A-Za-z ]+)",
        combined_text,
        re.IGNORECASE
    )

    amount_match = re.search(
        r"Claimed\s*Amount\s*[:₹$]?\s*([\d,]+(?:\.\d{1,2})?)",
        combined_text,
        re.IGNORECASE
    )

    incident_match = re.search(
        r"Incident\s*Date\s*[:#-]?\s*(\d{4}-\d{2}-\d{2}|\d{2}[/-]\d{2}[/-]\d{4})",
        combined_text,
        re.IGNORECASE
    )

    filing_match = re.search(
        r"Filing\s*Date\s*[:#-]?\s*(\d{4}-\d{2}-\d{2}|\d{2}[/-]\d{2}[/-]\d{4})",
        combined_text,
        re.IGNORECASE
    )

    damage_match = re.search(
        r"Damage\s*Type\s*[:#-]?\s*([A-Za-z_ ]+)",
        combined_text,
        re.IGNORECASE
    )

    damage_type = None
    field_provenance = {}

    if damage_match:
        raw_damage_type = damage_match.group(1).strip().lower()

        damage_type_mapping = {
            "collision": "collision",
            "water damage": "water_damage",
            "water_damage": "water_damage",
            "medical": "medical",
            "theft": "theft",
            "fire": "fire",
            "other": "other",
        }

        damage_type = damage_type_mapping.get(raw_damage_type)

    fields_to_track = {
        "policy_number": policy_match,
        "claimant_name": claimant_match,
        "claimed_amount": amount_match,
        "incident_date": incident_match,
        "filing_date": filing_match,
        "damage_type": damage_match,
    }

    for field_name, match in fields_to_track.items():

      if not match:
        continue

      source = find_field_source(
        documents,
        match.group(1)
      )

      if source is None:
        continue

      extraction_method = source.get(
        "extraction_method",
        "unknown"
      )

      if extraction_method == "text":
        confidence = 0.95
      elif extraction_method == "ocr":
        confidence = 0.80
      else:
        confidence = 0.90

      field_provenance[field_name] = create_field_provenance(
        source_file=source["source_file"],
        field_confidence=confidence,
        page_number=source["page_number"],
      )
    
    extraction_warnings = []

    if not policy_match:
        extraction_warnings.append("POLICY_NUMBER_MISSING")

    if not claimant_match:
        extraction_warnings.append("CLAIMANT_NAME_MISSING")

    if not amount_match:
        extraction_warnings.append("CLAIMED_AMOUNT_MISSING")

    if not incident_match:
        extraction_warnings.append("INCIDENT_DATE_MISSING")
    elif not normalize_date(incident_match.group(1)):
        extraction_warnings.append("INCIDENT_DATE_INVALID")

    if not filing_match:
        extraction_warnings.append("FILING_DATE_MISSING")
    elif not normalize_date(filing_match.group(1)):
        extraction_warnings.append("FILING_DATE_INVALID")

    if not damage_match:
        extraction_warnings.append("DAMAGE_TYPE_MISSING")
    elif damage_type is None:
        extraction_warnings.append("DAMAGE_TYPE_UNRECOGNIZED")

    line_items = extract_line_items_from_tables(documents)

    if not line_items:
      line_items = extract_line_items(combined_text)

    if not line_items:
      extraction_warnings.append("LINE_ITEMS_MISSING")

    validated_fields = [
      policy_match is not None,
      claimant_match is not None,
      amount_match is not None,
      normalize_date(incident_match.group(1)) is not None
      if incident_match else False,
      normalize_date(filing_match.group(1)) is not None
      if filing_match else False,
      damage_type is not None,
    ]

    successful_fields = sum(validated_fields)
    extraction_confidence = successful_fields / len(validated_fields)

    
    return {
        "policy_number": policy_match.group(1).strip() if policy_match else None,
        "claimant_name": claimant_match.group(1).strip() if claimant_match else None,
        "claimed_amount": (
            float(amount_match.group(1).replace(",", ""))
            if amount_match else None
        ),
        "incident_date": (
            normalize_date(incident_match.group(1))
            if incident_match else None
        ),
        "filing_date": (
            normalize_date(filing_match.group(1))
            if filing_match else None
        ),
        "damage_type": damage_type,
        "line_items": line_items,
        "field_provenance": field_provenance,
        "extraction_warnings": extraction_warnings,
        "extraction_confidence": extraction_confidence,
        "amount_reconciliation": reconcile_amounts(
            line_items,
            float(amount_match.group(1).replace(",", "")) if amount_match else None
),
    }

def create_field_provenance(
    source_file: str,
    field_confidence: float,
    page_number: int | None = None,
) -> dict:
    """
    Create provenance information for an extracted claim field.
    """
    return {
        "source_file": source_file,
        "page_number": page_number,
        "field_confidence": field_confidence,
    }

def find_source_file(
    documents: dict[str, str],
    search_text: str
) -> str | None:

    for filename, document_text in documents.items():
        if search_text.lower() in document_text.lower():
            return filename

    return None

def find_field_source(
    documents: dict,
    search_text: str,
) -> dict | None:
    """
    Find the source document, page number, and extraction method
    for an extracted field.
    """

    for source_file, document in documents.items():

        # Handle the new structured page format.
        if isinstance(document, list):

            for page in document:
                page_text = page["text"]

                if search_text.lower() in page_text.lower():
                    return {
                        "source_file": source_file,
                        "page_number": page["page_number"],
                        "extraction_method": page["extraction_method"],
                    }

        # Preserve compatibility with the existing text format.
        elif isinstance(document, str):

            if search_text.lower() not in document.lower():
                continue

            page_pattern = r"--- Page (\d+) ---"
            pages = re.split(page_pattern, document)

            for index in range(1, len(pages), 2):
                page_number = int(pages[index])
                page_text = pages[index + 1]

                if search_text.lower() in page_text.lower():
                    return {
                        "source_file": source_file,
                        "page_number": page_number,
                        "extraction_method": "unknown",
                    }

            return {
                "source_file": source_file,
                "page_number": None,
                "extraction_method": "unknown",
            }

    return None

def validate_extracted_claim(claim_data: dict) -> ExtractedClaim:
    """
    Convert extracted claim data into a validated Pydantic model.
    """
    return ExtractedClaim.model_validate(claim_data)

def build_extracted_claim(claim_data: dict) -> ExtractedClaim:
    """
    Convert extracted claim fields into a validated Pydantic model.
    """
    claim_data = claim_data.copy()

    amount_reconciliation = claim_data.pop(
        "amount_reconciliation", None
    )

    if amount_reconciliation:
        reconciliation_warning = amount_reconciliation.get("warning")

        if reconciliation_warning:
            warnings = claim_data.setdefault("extraction_warnings", [])

            if reconciliation_warning not in warnings:
                warnings.append(reconciliation_warning)

    return validate_extracted_claim(claim_data)

async def extract_claim_data(
    file_paths: list[str],
    form_notes: str = ""
) -> ExtractedClaim:
    """
    Main entry point for insurance claim document extraction.

    Extracts structured page information, preserves provenance,
    processes form notes, and validates the final claim.
    """

    documents, extraction_errors = await extract_multiple_documents_async(file_paths)

    if form_notes.strip():
        documents["form_notes"] = form_notes
    extraction_error_warnings = [
        f"DOCUMENT_PROCESSING_FAILED: {filename}: {error}"
        for filename, error in extraction_errors.items()
    ]
    claim_data = extract_claim_fields(documents)

    claim_data["extraction_warnings"].extend(
        extraction_error_warnings
    )
    return build_extracted_claim(claim_data)