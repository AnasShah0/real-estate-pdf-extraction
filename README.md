# Real Estate PDF Extraction API

A FastAPI application that extracts property information from editable PDF files using OpenAI's GPT-4o models and Mistral AI.

## Features

- Extract property information from editable PDF files
- Uses GPT-4o to parse and extract structured data from text
- Uses GPT-4o Vision to analyze property images and generate descriptions
- Uses Mistral AI OCR to extract text in markdown format and structured data
- Returns data in structured JSON format
- Handles multiple properties per page
- Identifies and extracts relevant images near property data

## Setup

### Prerequisites

- Python 3.8+
- OpenAI API key
- Mistral AI API key

### Installation

1. Clone the repository
2. Install dependencies:
   ```
   pip install -r requirements.txt
   ```
3. Set up your environment variables:
   - Copy `.env.example` to `.env`
   - Add your OpenAI API key to the `.env` file
   - Add your Mistral AI API key to the `.env` file

## Usage

### Running the API

```bash
uvicorn app:app --reload
```

The API will be available at `http://localhost:8000`.

### API Endpoints

#### Extract Data from PDF using OpenAI

```
POST /extract/
```

Parameters:
- `file_path`: Path to the PDF file to process (form field)

Response: JSON containing an array of property records with the following fields:
- Property Address
- Rent
- Available Square Footage
- Zoning
- Clear Height
- Power
- Drive-Ins
- Broker Name
- Image data (base64)
- Image title
- Image description
- Image tags

#### Extract Data from PDF using Mistral AI

```
POST /extract/mistral/
```

Parameters:
- `file`: PDF file to process (form file upload)

Response: JSON containing:
- `markdown`: Full text content of the PDF in markdown format
- `json_data`: Array of property records with the following fields:
  - Property Address
  - Rent
  - Available Square Footage
  - Zoning
  - Clear Height
  - Power
  - Drive-Ins
  - Broker Name
  - Image data (base64) - relevant image near the property data
- `images`: All images extracted from the PDF

## Example Usage

### OpenAI Endpoint

```python
import requests

url = "http://localhost:8000/extract/"
payload = {'file_path': '/path/to/your/pdf/file.pdf'}
response = requests.post(url, data=payload)
print(response.json())
```

### Mistral AI Endpoint

```python
import requests

url = "http://localhost:8000/extract/mistral/"
files = {'file': open('/path/to/your/pdf/file.pdf', 'rb')}
response = requests.post(url, files=files)
print(response.json())
```

## Testing

Run the test script to verify the functionality of the Mistral AI endpoint:

```bash
python test_mistral_api.py
``` 