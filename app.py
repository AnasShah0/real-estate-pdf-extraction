import os
from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.responses import JSONResponse
from pdf_to_json import PropertyDataExtractor
from img_to_json import PDFImageDistanceVisualizer
import uuid
from image_description import PropertyImageProcessor
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

app = FastAPI(title="PDF Upload API")

UPLOAD_DIR = "local_storage"
OUTPUT_DIR = "output"
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(OUTPUT_DIR, exist_ok=True)

@app.post("/upload-pdf/")
async def upload_pdf(file: UploadFile = File(...)):
    if not file.filename.endswith('.pdf'):
        raise HTTPException(status_code=400, detail="Only PDF files are allowed")

    # Load API key from environment variable
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise HTTPException(status_code=500, detail="OPENAI_API_KEY not set in environment")

    # Save the uploaded PDF temporarily
    unique_filename = f"{uuid.uuid4()}.pdf"
    save_path = os.path.join(UPLOAD_DIR, unique_filename)

    with open(save_path, "wb") as f:
        content = await file.read()
        f.write(content)

    # Use your extractor
    extractor = PropertyDataExtractor(api_key=api_key)
    # extractor.load_extracted_text(r"PDF031525 (1) (1).md")
    output_markdown_path = os.path.join(OUTPUT_DIR, "extracted_text_per_page.md")
    extractor.process_pdf_to_markdown(save_path, output_markdown_path, output_dir=OUTPUT_DIR)
    property_names = extractor.extract_property_names()
    # extractor.run_complete_extraction(r"extracted_text_per_page.md", property_names)
    
    # Now using the output_dir parameter to save in the output folder
    response = extractor.run_complete_extraction_with_chunking(output_markdown_path, property_names, chunk_size=2, output_dir=OUTPUT_DIR)
    
    os.remove(save_path)

    return JSONResponse(
        content={"message": "PDF processed successfully", "results": response},
        status_code=200
    )
    

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)