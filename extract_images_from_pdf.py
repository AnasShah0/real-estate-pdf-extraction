import fitz  # PyMuPDF
import io
from PIL import Image
import os

def extract_images_from_pdf(pdf_path):
    """
    Extract images from a PDF file along with their coordinates.
    
    Args:
        pdf_path (str): Path to the PDF file
        
    Returns:
        list: List of dictionaries containing image data and coordinates
            Each dict has:
            - 'image': PIL Image object
            - 'x0': left coordinate
            - 'y0': top coordinate 
            - 'x1': right coordinate
            - 'y1': bottom coordinate
            - 'page': page number
    """
    extracted_images = []
    
    # Open the PDF
    pdf_document = fitz.open(pdf_path)
    
    # Iterate through pages
    for page_num in range(len(pdf_document)):
        page = pdf_document[page_num]
        
        # Get image list
        image_list = page.get_images(full=True)  # Add full=True parameter
        
        # Iterate through images on the page
        for img_index, img in enumerate(image_list):
            # Get the XREF of the image
            xref = img[0]
            
            # Extract the image bytes
            base_image = pdf_document.extract_image(xref)
            image_bytes = base_image["image"]
            
            # Get the image rectangle (coordinates)
            image_bbox = page.get_image_bbox(img)
            if image_bbox:
                x0, y0, x1, y1 = image_bbox
                
                # Convert bytes to PIL Image
                image = Image.open(io.BytesIO(image_bytes))
                
                # Store image data and coordinates
                image_data = {
                    'image': image,
                    'x0': x0,
                    'y0': y0,
                    'x1': x1,
                    'y1': y1,
                    'page': page_num + 1
                }
                extracted_images.append(image_data)
    
    pdf_document.close()
    return extracted_images

# # Example usage
# pdf_path = "files/sample.pdf"
# images = extract_images_from_pdf(pdf_path)

# # Save images to a directory
# output_dir = "extracted_images"
# os.makedirs(output_dir, exist_ok=True)

# for i, image_data in enumerate(images):
#     image = image_data['image']
#     image.save(os.path.join(output_dir, f"image_{i}.png"))
#     print(f"Image Data: {image_data}")

# print(f"Extracted {len(images)} images to {output_dir}")
