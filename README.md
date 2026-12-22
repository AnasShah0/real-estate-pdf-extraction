# Real Estate PDF Extraction

FastAPI service that turns multi-page commercial real-estate flyers (PDF) into structured JSON per property using OpenAI models.

> In the author's production use: an LLM-based extraction pipeline reaching 97% accuracy on structured data extraction from multi-page real estate documents, processing 5–6 documents daily with automated page selection and contextual image filtering.

## Features

- Upload a PDF to `POST /upload-pdf/` and receive structured JSON for every property found in it.
- Per-page text extraction and conversion to markdown (PyMuPDF + `gpt-4o-mini`).
- Detects genuine property listings and excludes broker/office addresses, headers and footers.
- Automated page selection: maps each property to the pages that describe it.
- Chunked extraction (2 pages per chunk by default) and merging of the partial results into one record per property.
- Extracted fields include address, property type, price, rent, lease type, available sq ft, zoning, clear height and power, among others (see `pdf_to_json.py`).
- Image helpers (library code, not yet exposed by the API): `img_to_json.py` finds the image closest to a property's text on a PDF page and `image_description.py` adds GPT-4o vision descriptions to property JSON.

## How it works

1. The uploaded PDF is saved temporarily and split into single-page PDFs.
2. Each page's text is converted to markdown by the LLM and written to `output/extracted_text_per_page.md`.
3. The LLM extracts the list of valid property names from the document.
4. The LLM maps each property to its page numbers.
5. Each property's pages are grouped into chunks; every chunk is sent to the LLM with a JSON field schema, and the chunk results are merged.
6. Results are written to `output/extracted_property_data_chunked.json` and returned in the API response. The temporary upload is deleted.

## Tech stack

Python 3.10, FastAPI, Uvicorn, OpenAI API (`gpt-4o-mini`, GPT-4o vision), PyMuPDF, pdfplumber, Pillow, python-dotenv, Docker.

## Setup & run

```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env            # then fill in the values
uvicorn app:app --host 0.0.0.0 --port 8000
```

Environment variables:

- `OPENAI_API_KEY` – required; read by `app.py`.
- `MISTRAL_API_KEY` – listed in `.env.example`, but not used by the current code.

Example request:

```bash
curl -F "file=@flyer.pdf" http://localhost:8000/upload-pdf/
```

Docker:

```bash
docker build -t real-estate-pdf-extraction .
docker run -p 8000:8000 -e OPENAI_API_KEY=your_key real-estate-pdf-extraction
```

## Project structure

```
app.py                # FastAPI app, POST /upload-pdf/
pdf_to_json.py        # PropertyDataExtractor: page -> markdown, property detection, page mapping, chunked extraction
img_to_json.py        # PDFImageDistanceVisualizer: locate text and nearest image in a PDF
image_description.py  # PropertyImageProcessor: GPT-4o vision descriptions matched to properties
Dockerfile
requirements.txt
.env.example
```

## Limitations / Notes

- Pages are processed sequentially, one LLM call per page with a 1-second pause, so large PDFs take time.
- Processing is synchronous inside the request handler.
- Output files in `output/` are overwritten on each request; there is no per-request isolation.
- Only the author's quoted figure above is a measured result; no benchmark or dataset is included in this repository.
