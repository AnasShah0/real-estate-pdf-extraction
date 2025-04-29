import fitz
from PIL import Image
import io
from typing import Dict, List, Optional, Tuple
from extract_text_from_pdf import extract_text_from_pdf
from extract_images_from_pdf import extract_images_from_pdf
import os

def find_nearest_image_to_text(pdf_path: str, target_text: str) -> Optional[Dict]:
    """
    Find the image nearest to the target text in a PDF file.
    
    Args:
        pdf_path (str): Path to the PDF file
        target_text (str): Text to search for
        
    Returns:
        Optional[Dict]: Dictionary containing the nearest image data and its distance from the text,
                       or None if no match is found
    """
    # Extract all text blocks and images
    text_blocks = extract_text_from_pdf(pdf_path)
    images = extract_images_from_pdf(pdf_path)
    
    # Find text blocks containing target text
    matching_blocks = [
        block for block in text_blocks 
        if target_text.lower() in block['text'].lower()
    ]
    
    if not matching_blocks or not images:
        return None
        
    nearest_image = None
    min_distance = float('inf')
    
    # For each matching text block, find the nearest image
    for text_block in matching_blocks:
        text_page = text_block['page']
        text_center = (
            (text_block['x0'] + text_block['x1']) / 2,
            (text_block['y0'] + text_block['y1']) / 2
        )
        
        # Check images on the same page
        for image in images:
            if image['page'] != text_page:
                continue
                
            image_center = (
                (image['x0'] + image['x1']) / 2,
                (image['y0'] + image['y1']) / 2
            )
            
            # Calculate Euclidean distance between centers
            distance = ((text_center[0] - image_center[0]) ** 2 + 
                       (text_center[1] - image_center[1]) ** 2) ** 0.5
            
            if distance < min_distance:
                min_distance = distance
                nearest_image = {
                    'image': image['image'],
                    'distance': distance,
                    'coordinates': {
                        'x0': image['x0'],
                        'y0': image['y0'],
                        'x1': image['x1'],
                        'y1': image['y1']
                    },
                    'page': image['page']
                }
    
    return nearest_image

# # Example usage
# if __name__ == "__main__":
#     pdf_path = "files/sample.pdf"
#     target_text = "9052-9058 Sunland Blvd, Sun Valley, CA 91352"
#     nearest_image = find_nearest_image_to_text(pdf_path, target_text)

#     if nearest_image:
#         print(f"Nearest image to '{target_text}':")
#         print(f"  Distance: {nearest_image['distance']:.2f}")
#         print(f"  Coordinates: ({nearest_image['coordinates']['x0']}, {nearest_image['coordinates']['y0']}) to ({nearest_image['coordinates']['x1']}, {nearest_image['coordinates']['y1']})")
#         print(f"  Page: {nearest_image['page']}")
        
#         # Save image to output directory
#         output_dir = "nearest_images"
#         os.makedirs(output_dir, exist_ok=True)
        
#         # Save with descriptive filename including target text and page number
#         filename = f"{target_text.lower()}_page{nearest_image['page']}.png"
#         output_path = os.path.join(output_dir, filename)
#         nearest_image['image'].save(output_path)
#         print(f"  Image saved to: {output_path}")
#     else:
#         print(f"No image found near '{target_text}'")
