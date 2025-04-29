import base64
import requests
import os
from mistralai import Mistral
import traceback
import json
from openai import OpenAI
from PIL import Image
import fitz
import io

gpt_client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

def encode_image(image_bytes):
    """Encode the image bytes to base64."""
    try:
        return base64.b64encode(image_bytes).decode('utf-8')
    except Exception as e:
        print(f"Error encoding image: {e}")
        return None

def normalize_image(image):
    """Normalize image size keeping aspect ratio with max height of 1500."""
    width, height = image.size
    if height > 1500:
        ratio = 1500 / height
        new_width = int(width * ratio)
        image = image.resize((new_width, 1500), Image.Resampling.LANCZOS)
    return image

def extract_json(gpt_result: str):
    """
    Extract JSON from a string and return the parsed JSON (as a dictionary or list)
    along with a string indicating the data type.
    """
    try:
        if '[' in gpt_result:
            json_start = gpt_result.index('[')
            json_end = gpt_result.rindex(']') + 1
        else:
            json_start = gpt_result.index('{')
            json_end = gpt_result.rindex('}') + 1

        json_str = gpt_result[json_start:json_end]
        
        lines = json_str.split('\n')
        cleaned_lines = []
        for line in lines:
            if line.strip().startswith('//'):
                continue
            if '//' in line:
                line = line.split('//')[0]
            cleaned_lines.append(line)
        json_str = '\n'.join(cleaned_lines)
        
        json_data = json.loads(json_str)
        data_type = type(json_data).__name__

        return data_type, json_data

    except Exception as e:
        print("DEBUG: Exception in extract_json:", e)
        traceback.print_exc()
        return None, str(e)

def generate_gpt_result(prompt: str, final_text: str):
    """
    Generates a GPT result based on the provided prompt and final text.
    """
    try:
        combined_prompt = f"{prompt}\n\nReport Text:\n{final_text}"
        
        completion = gpt_client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {"role": "developer", "content": "You are a helpful assistant."},
                {"role": "user", "content": combined_prompt}
            ]
        )
        
        gpt_result = completion.choices[0].message.content
        return gpt_result
    except Exception as e:
        print("DEBUG: Exception in generate_gpt_result:", e)
        traceback.print_exc()
        return ""

def process_pdf(pdf_path: str):
    """Process PDF file and extract property information from each page."""
    try:
        # Initialize Mistral client
        api_key = os.environ["MISTRAL_API_KEY"]
        client = Mistral(api_key=api_key)

        # Property data extraction prompt
        property_data_prompt = """
            Extract the following information from this real estate document:
            - Property Address
            - Price
            - Rent (e.g., $1.50/SF)
            - Available Square Footage
            - Zoning
            - Clear Height
            - Power
            - Drive-Ins
            - Broker Name (if listed)
            
            Return a valid JSON with a 'properties' array containing objects with these fields. 
            Use null for missing values.
            """

        # Open PDF document
        pdf_document = fitz.open(pdf_path)
        all_results = []

        # Process each page
        for page_num in range(len(pdf_document)):
            page = pdf_document[page_num]
            
            # Convert PDF page to image
            pix = page.get_pixmap()
            img_data = pix.tobytes()
            img = Image.frombytes("RGB", [pix.width, pix.height], img_data)
            
            # Normalize image size
            img = normalize_image(img)
            
            # Convert image to bytes
            img_byte_arr = io.BytesIO()
            img.save(img_byte_arr, format='JPEG')
            img_byte_arr = img_byte_arr.getvalue()
            
            # Encode image to base64
            base64_image = encode_image(img_byte_arr)
            
            # Get OCR response from Mistral
            ocr_response = client.ocr.process(
                model="mistral-ocr-latest",
                document={
                    "type": "image_url",
                    "image_url": f"data:image/jpeg;base64,{base64_image}" 
                }
            )
            
            # Generate GPT result
            gpt_result = generate_gpt_result(property_data_prompt, ocr_response)
            
            # Extract JSON from GPT result
            data_type, json_data = extract_json(gpt_result)
            
            if json_data:
                all_results.append({
                    'page': page_num + 1,
                    'data': json_data
                })

        pdf_document.close()
        return all_results

    except Exception as e:
        print(f"Error processing PDF: {e}")
        traceback.print_exc()
        return []