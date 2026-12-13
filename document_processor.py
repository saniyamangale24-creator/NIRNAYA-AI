
from io import BytesIO
import re

from pypdf import PdfReader
from langchain_text_splitters import RecursiveCharacterTextSplitter


def extract_field(text, patterns):
    """Extract a labelled field from PDF text."""
    for pattern in patterns:
        match = re.search(
            pattern,
            text,
            flags=re.IGNORECASE | re.MULTILINE
        )
        if match:
            value = match.group(1).strip()
            value = re.sub(r"\s+", " ", value)
            return value.strip(" :\t\n")
    return None


def extract_account_metadata(full_text):
    """Extract common bank statement and account details."""

    fields = {
        "account_holder": [
            r"Account holder(?:\s+name)?\s*[:\-]?\s*\n?\s*([^\n]+)",
            r"Customer name\s*[:\-]?\s*\n?\s*([^\n]+)"
        ],
        "bank_name": [
            r"Bank name\s*[:\-]?\s*\n?\s*([^\n]+)"
        ],
        "account_number": [
            r"Account number\s*[:\-]?\s*\n?\s*([^\n]+)",
            r"A/C number\s*[:\-]?\s*\n?\s*([^\n]+)"
        ],
        "account_type": [
            r"Account type\s*[:\-]?\s*\n?\s*([^\n]+)"
        ],
        "branch": [
            r"Branch\s*[:\-]?\s*\n?\s*([^\n]+)"
        ],
        "currency": [
            r"Currency\s*[:\-]?\s*\n?\s*([^\n]+)"
        ],
        "statement_period": [
            r"Statement period\s*[:\-]?\s*\n?\s*([^\n]+)"
        ],
        "opening_balance": [
            r"Opening balance\s*[:\-]?\s*(?:₹|Rs\.?\s*)?([0-9,]+(?:\.\d{1,2})?)"
        ],
        "closing_balance": [
            r"Closing balance\s*[:\-]?\s*(?:₹|Rs\.?\s*)?([0-9,]+(?:\.\d{1,2})?)"
        ],
        "total_credits": [
            r"Total credits\s*[:\-]?\s*(?:₹|Rs\.?\s*)?([0-9,]+(?:\.\d{1,2})?)"
        ],
        "total_debits": [
            r"Total debits\s*[:\-]?\s*(?:₹|Rs\.?\s*)?([0-9,]+(?:\.\d{1,2})?)"
        ]
    }

    extracted = {}

    for field, patterns in fields.items():
        extracted[field] = extract_field(full_text, patterns)

    return extracted


def process_pdf(pdf_file, chunk_size=1000, chunk_overlap=150):
    """Extract PDF text, metadata and page-aware chunks."""

    pdf_bytes = (
        pdf_file.getvalue()
        if hasattr(pdf_file, "getvalue")
        else pdf_file.read()
    )

    reader = PdfReader(BytesIO(pdf_bytes))

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", ". ", " ", ""]
    )

    pages_text = []
    chunks = []
    page_contents = {}
    unreadable_pages = []
    chunk_id = 1

    for page_number, page in enumerate(reader.pages, start=1):
        page_text = page.extract_text() or ""

        if not page_text.strip():
            unreadable_pages.append(page_number)
            continue

        page_text = page_text.strip()
        page_contents[page_number] = page_text

        pages_text.append(
            f"[Page {page_number}]\n{page_text}"
        )

        page_chunks = splitter.split_text(page_text)

        for chunk in page_chunks:
            chunks.append({
                "chunk_id": chunk_id,
                "page": page_number,
                "chunk_type": "page_content",
                "text": chunk
            })
            chunk_id += 1

    if not chunks:
        raise ValueError(
            "No readable text found. The PDF may be scanned or image-based."
        )

    full_text = "\n\n".join(pages_text)

    # Extract account information from the entire document.
    account_metadata = extract_account_metadata(full_text)

    # Record which pages contain the extracted values.
    metadata_sources = {}

    for field, value in account_metadata.items():
        if not value:
            continue

        matching_pages = []

        for page_number, page_text in page_contents.items():
            if value.lower() in page_text.lower():
                matching_pages.append(page_number)

        metadata_sources[field] = matching_pages

    account_metadata["source_pages"] = metadata_sources

    # Create a dedicated searchable metadata chunk.
    metadata_lines = []

    for field, value in account_metadata.items():
        if field == "source_pages":
            continue

        if value:
            pages = metadata_sources.get(field, [])
            metadata_lines.append(
                f"{field.replace('_', ' ').title()}: {value} "
                f"(Source pages: {pages})"
            )

    if metadata_lines:
        metadata_chunk = (
            "DOCUMENT ACCOUNT AND STATEMENT METADATA\n"
            + "\n".join(metadata_lines)
        )

        chunks.append({
            "chunk_id": chunk_id,
            "page": "Multiple",
            "chunk_type": "account_metadata",
            "text": metadata_chunk
        })

    return {
        "text": full_text,
        "chunks": chunks,
        "total_pages": len(reader.pages),
        "total_chunks": len(chunks),
        "unreadable_pages": unreadable_pages,
        "account_metadata": account_metadata,
        "page_contents": page_contents
    }


# Backward-compatible functions

def extract_text_from_pdf(pdf_file):
    return process_pdf(pdf_file)["text"]


def split_text_into_chunks(text, chunk_size=1000, chunk_overlap=150):
    if not text or not text.strip():
        return []

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", ". ", " ", ""]
    )

    return [
        {
            "chunk_id": i + 1,
            "page": "Unknown",
            "chunk_type": "page_content",
            "text": chunk
        }
        for i, chunk in enumerate(
            splitter.split_text(text)
        )
    ]
