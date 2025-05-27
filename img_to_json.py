import pdfplumber
import math
import sys
import os
import re
from PIL import Image, ImageDraw
from io import BytesIO
import fitz  # PyMuPDF



class PDFImageDistanceVisualizer:
    """
    A class to visualize the distance between text and images in a PDF document.
    """
    
    def __init__(self, pdf_path, output_dir="./output_pdfs"):
        """
        Initialize the visualizer with a PDF path and output directory.
        
        Args:
            pdf_path (str): Path to the PDF file
            output_dir (str): Directory to save visualization outputs
        """
        self.pdf_path = pdf_path
        self.output_dir = output_dir
        
        # Create output directory if it doesn't exist
        os.makedirs(output_dir, exist_ok=True)
        
        # Define output PDF path
        self.output_pdf_path = os.path.join(self.output_dir, f"multi_visualization_{os.path.basename(self.pdf_path)}")
    
    def process_search_texts(self, search_texts):
        """
        Process multiple search texts and create visualizations for each.
        Only saves the final PDF with all visualizations at the end.
        Skip texts that have exactly one image across all pages.
        
        Args:
            search_texts (list): List of text strings to search for
                
        Returns:
            list: List of dictionaries with results for each search text
        """
        all_results = []
        
        # Open PDF with PyMuPDF for drawing - maintain one document throughout
        doc = fitz.open(self.pdf_path)
        
        # First, count images for each search text across all pages
        text_image_counts = {}
        
        with pdfplumber.open(self.pdf_path) as pdf:
            total_pages = len(pdf.pages)
            
            for search_text in search_texts:
                text_image_counts[search_text] = 0
                
                for page_num in range(total_pages):
                    page = pdf.pages[page_num]
                    page_text = page.extract_text() or ""
                    
                    # Skip pages without the search text
                    if search_text.lower() not in page_text.lower():
                        continue
                    
                    # Count images on the page
                    images = page.images
                    if images:
                        text_image_counts[search_text] += len(images)
        
        # Now process only texts that don't have exactly one image
        for search_text in search_texts:
            # Skip if exactly one image found for this text across all pages
            if text_image_counts[search_text] == 1:
                print(f"Exactly one image found for '{search_text}' across all pages. Skipping processing.")
                continue
                
            print(f"Processing search text: {search_text}")
            results = self._process_single_text(doc, search_text)
            
            if results:
                all_results.append({
                    'search_text': search_text,
                    'output_pdf': self.output_pdf_path,
                    'results': results
                })
        
        # Save the final PDF with all visualizations only at the end
        doc.save(self.output_pdf_path)
        doc.close()
        print(f"\nSaved final visualized PDF with all annotations to: {self.output_pdf_path}")
        
        return all_results
    
    def _process_single_text(self, doc, search_text):
        """
        Process a single search text without saving the PDF.
        Skip processing if exactly one image is found on the page.
        
        Args:
            doc: PyMuPDF document object to modify
            search_text (str): Text to search for
            
        Returns:
            list: Results for this search text
        """
        all_results = []
        
        # Open PDF with pdfplumber for text/image detection
        with pdfplumber.open(self.pdf_path) as pdf:
            total_pages = len(pdf.pages)
            
            # For each page, find the text and images
            for page_num in range(total_pages):
                page = pdf.pages[page_num]
                page_text = page.extract_text() or ""
                
                # Skip pages without the search text
                if search_text.lower() not in page_text.lower():
                    continue
                    
                print(f"Found text on page {page_num + 1}")
                
                # Find text position
                text_position = self._find_text_position(page, search_text, page_num)
                
                if not text_position:
                    continue
                
                # Find all images on the page
                images = page.images
                
                if not images:
                    print(f"No images found on page {page_num + 1}")
                    continue
                
                # Skip processing if exactly one image is found
                if len(images) == 1:
                    print(f"Exactly one image found for '{search_text}' on page {page_num + 1}. Skipping processing.")
                    continue
                
                # Calculate distances and create visualization
                result = self._process_images_and_visualize(
                    doc, page_num, text_position, images, search_text)
                
                if result:
                    all_results.append(result)
            
            # Sort results by distance
            all_results.sort(key=lambda x: x['distance'])
            
            return all_results
    
    def _find_text_position(self, page, search_text, page_num):
        """
        Find the position of the search text on the page.
        
        Args:
            page: PDF page object from pdfplumber
            search_text (str): Text to search for
            page_num (int): Page number
            
        Returns:
            dict: Text position coordinates or None if not found
        """
        # Try exact text match first
        exact_match_coords = self._find_exact_text_match(page, search_text)
        
        # If exact match failed, try matching word by word
        if not exact_match_coords:
            words = page.extract_words()
            matching_words = []
            for word in words:
                # Check if the word is part of the search text
                if word['text'].lower() in search_text.lower():
                    matching_words.append(word)
            
            if matching_words:
                # Calculate text position from matching words
                x_positions = [w['x0'] for w in matching_words] + [w['x1'] for w in matching_words]
                y_positions = [w['top'] for w in matching_words] + [w['bottom'] for w in matching_words]
                
                text_position = {
                    'page': page_num + 1,
                    'x0': min(x_positions),
                    'x1': max(x_positions),
                    'top': min(y_positions),
                    'bottom': max(y_positions),
                    'x_center': (min(x_positions) + max(x_positions)) / 2,
                    'y_center': (min(y_positions) + max(y_positions)) / 2
                }
            else:
                # Try alternative method using PyMuPDF
                alt_result = self._exact_text_location_using_pymupdf(search_text, page_num)
                if alt_result:
                    return alt_result
                return None
        else:
            # Use the exact match coordinates
            text_position = {
                'page': page_num + 1,
                'x0': exact_match_coords['x0'],
                'x1': exact_match_coords['x1'],
                'top': exact_match_coords['top'],
                'bottom': exact_match_coords['bottom'],
                'x_center': exact_match_coords['x_center'],
                'y_center': exact_match_coords['y_center']
            }
        
        return text_position
        
    def _process_images_and_visualize(self, doc, page_num, text_position, images, search_text):
        """
        Process images on the page, calculate distances, and create visualization.
        Selects the maximum height image from those that are within proximity threshold
        and are positioned either below or in front of the text.
        
        Args:
            doc: PyMuPDF document object
            page_num (int): Page number
            text_position (dict): Text position coordinates
            images (list): List of images from pdfplumber
            search_text (str): Original search text
            
        Returns:
            dict: Result information including chosen image data
        """
        # Define parameters
        proximity_threshold = 290  # Distance threshold in pixels
        min_height = 45  # Minimum image height to consider
        in_front_threshold = 30  # Maximum vertical difference to consider an image horizontally aligned with text
        
        # Debug information about the text
        print(f"\nText position information:")
        print(f"Text center: ({text_position['x_center']}, {text_position['y_center']})")
        if 'top' in text_position:
            print(f"Text top: {text_position['top']}, Text bottom: {text_position['bottom']}")
        print("-" * 50)
        # Calculate distances and filter images
        images_with_distances = []
        
        print(f"\nProcessing images for text '{search_text}' on page {page_num + 1}:")
        print("-" * 50)
        
        # First pass: calculate distances and metrics for all images
        for img in images:
            # Calculate image height and width
            img_height = img['bottom'] - img['top']
            img_width = img['x1'] - img['x0']
            
            # Use top-left point of the image for distance calculation
            img_top_left_x = img['x0']
            img_top_left_y = img['top']
            
            # Calculate Euclidean distance between text center and image top-left
            line_length = math.sqrt(
                (text_position['x_center'] - img_top_left_x)**2 + 
                (text_position['y_center'] - img_top_left_y)**2
            )
            
            # Check if the image is in front of or below the text
            is_below_text = img_top_left_y > text_position['y_center']  # Image strictly below text center
            
            # "In front" means horizontally aligned (similar y-coordinate) AND to the right or left of text
            # This requires the image to be roughly at the same vertical level (within threshold)
            # AND horizontally positioned (not above/below)
            horizontal_aligned = abs(img_top_left_y - text_position['y_center']) <= in_front_threshold
            is_beside_text = horizontal_aligned and (
                img_top_left_x > text_position['x_center'] or  # Image to the right of text
                (img_top_left_x + img_width) < text_position['x_center']  # Image to the left of text
            )
            
            # Determine position relationship
            position_status = ""
            if is_below_text:
                position_status = "below text"
            elif is_beside_text:
                position_status = "beside text"
            else:
                position_status = "above/invalid position (excluded)"
            
            # Store all images with their metrics for reference
            image_data = {
                'image': img,
                'distance': line_length,
                'top_left_x': img_top_left_x,
                'top_left_y': img_top_left_y,
                'height': img_height,
                'width': img_width,
                'position': position_status,
                'is_valid_position': is_below_text or is_beside_text
            }
            
            # Print basic info about every image
            print(f"Image: Height={img_height:.2f}px, Distance={line_length:.2f}px, Position: {position_status}")
            
            # Only consider images that meet minimum height requirement AND are in valid position
            if img_height > min_height and (is_below_text or is_beside_text):
                images_with_distances.append(image_data)
        
        # Sort all images by distance (shortest distance first)
        images_with_distances.sort(key=lambda x: x['distance'])
        
        if not images_with_distances:
            print(f"No valid images (height > {min_height}px and correctly positioned) found.")
            return None
        
        # Filter images that are within the proximity threshold
        nearby_images = [img for img in images_with_distances if img['distance'] <= proximity_threshold]
        
        if not nearby_images:
            print(f"No images within proximity threshold ({proximity_threshold}px).")
            return None
        
        # Find the image with maximum height among the nearby images
        chosen_image = max(nearby_images, key=lambda x: x['height'])
        
        # Print detailed evaluation of candidate images
        print("\nDetailed evaluation of candidate images:")
        print("-" * 50)
        print(f"Proximity threshold: {proximity_threshold}px")
        print(f"Minimum height requirement: {min_height}px")
        print(f"Position requirement: Must be below text or beside text (not above)")
        print("\nAll nearby images (within proximity threshold):")
        
        for idx, img in enumerate(nearby_images):
            status = " (SELECTED - MAX HEIGHT)" if img == chosen_image else ""
            print(f"  {idx+1}. Height: {img['height']:.2f}px, Distance: {img['distance']:.2f}px, Position: {img['position']}{status}")
        
        print(f"\nSelected image with maximum height: {chosen_image['height']:.2f}px at distance {chosen_image['distance']:.2f}px")
        
        # Get PyMuPDF page
        pdf_page = doc[page_num]
        
        # Create visualization
        self._draw_visualization(pdf_page, text_position, [chosen_image], search_text)
        
        # Save the chosen image
        self._save_closest_image(chosen_image, search_text, page_num)
        
        # Store info about the selected image
        return {
            'page': page_num + 1,
            'distance': chosen_image['distance'],
            'height': chosen_image['height'],
            'position': chosen_image['position'],
            'text': text_position,
            'image': {
                'x0': chosen_image['image']['x0'],
                'x1': chosen_image['image']['x1'],
                'top': chosen_image['image']['top'],
                'bottom': chosen_image['image']['bottom']
            }
        }
    def _draw_visualization(self, pdf_page, text_position, images_with_distances, search_text):
        """
        Draw the visualization on the PDF page.
        Modified to use top-left points instead of center points for images.
        
        Args:
            pdf_page: PyMuPDF page object
            text_position (dict): Text position coordinates
            images_with_distances (list): List of images with distance data
            search_text (str): Original search text to add as label
        """
        closest = images_with_distances[0]
        
        # Add search text label
        pdf_page.insert_text(
            fitz.Point(text_position['x0'], text_position['top'] - 25),
            f"Search: {search_text}",
            color=(0, 0, 0.8),
            fontsize=10
        )
        
        # Draw text rectangle (origin) - more visible now
        pdf_page.draw_rect(
            fitz.Rect(
                text_position['x0'], text_position['top'],
                text_position['x1'], text_position['bottom']
            ),
            color=(0, 0, 1),  # Blue
            width=2.5         # Thicker line
        )
        
        # Draw text center (origin point) - larger circle
        pdf_page.draw_circle(
            fitz.Point(text_position['x_center'], text_position['y_center']),
            7,                # Larger radius
            color=(0, 0, 1),  # Blue
            fill=(0, 0, 1)
        )
        
        # Add label for the text center point
        pdf_page.insert_text(
            fitz.Point(text_position['x_center'], text_position['top'] - 10),
            "Text Center",
            color=(0, 0, 1),
            fontsize=12
        )
        
        # Draw all images as rectangles and lines to them
        for img_data in images_with_distances:
            img = img_data['image']
            is_closest = img_data == closest
            
            # Rectangle color (red for closest, gray for others)
            color = (1, 0, 0) if is_closest else (0.7, 0.7, 0.7)
            width = 2.5 if is_closest else 1
            
            # Draw image rectangle
            pdf_page.draw_rect(
                fitz.Rect(img['x0'], img['top'], img['x1'], img['bottom']),
                color=color,
                width=width
            )
            
            # Draw line from text to image's top-left point
            pdf_page.draw_line(
                fitz.Point(text_position['x_center'], text_position['y_center']),
                fitz.Point(img_data['top_left_x'], img_data['top_left_y']),
                color=color,
                width=width
            )
            
            # Add distance text near the line
            mid_x = (text_position['x_center'] + img_data['top_left_x']) / 2
            mid_y = (text_position['y_center'] + img_data['top_left_y']) / 2
            
            # Add a white background for text visibility
            text_rect = fitz.Rect(mid_x - 30, mid_y - 10, mid_x + 50, mid_y + 10)
            pdf_page.draw_rect(text_rect, color=(1, 1, 1), fill=(1, 1, 1))
            
            # Add the text
            font_color = (1, 0, 0) if is_closest else (0.4, 0.4, 0.4)
            pdf_page.insert_text(
                fitz.Point(mid_x, mid_y),
                f"{img_data['distance']:.1f} px",
                color=font_color,
                fontsize=11
            )
            
            # Add "Closest Image" label for the closest one
            if is_closest:
                label_pos = fitz.Point(img_data['top_left_x'], img['top'] - 15)
                pdf_page.insert_text(
                    label_pos,
                    f"-",
                    color=(1, 0, 0),
                    fontsize=10
                )
                
    def _save_closest_image(self, closest_img_data, search_text, page_num):
        """
        Save the closest image to the output directory.
        
        Args:
            closest_img_data (dict): Data about the closest image
            search_text (str): Original search text
            page_num (int): Page number
        """
        try:
            # Create safe filename
            safe_name = re.sub(r'[^\w\s-]', '', search_text.replace(' ', '_'))
            safe_name = re.sub(r'[-\s]+', '-', safe_name).strip('-_')[:50]
            
            # Save the closest image
            image_data = closest_img_data['image']['stream'].get_data()
            pil_image = Image.open(BytesIO(image_data))
            
            img_filename = f"{safe_name}_page{page_num+1}_dist{int(closest_img_data['distance'])}.png"
            img_path = os.path.join(self.output_dir, img_filename)
            pil_image.save(img_path)
            
            print(f"Saved closest image to {img_path}")
        except Exception as e:
            print(f"Error saving closest image: {e}")
    
    def _find_exact_text_match(self, page, search_text):
        """
        Attempts to find the exact text match on the page by using page.search()
        
        Args:
            page: PDF page object from pdfplumber
            search_text (str): Text to search for
            
        Returns:
            dict: Text position coordinates or None if not found
        """
        try:
            # Use pdfplumber's search method to find exact text
            matches = page.search(search_text)
            
            if matches:
                # Get bounding box from first match
                match = matches[0]
                
                return {
                    'x0': match['x0'],
                    'x1': match['x1'],
                    'top': match['top'],
                    'bottom': match['bottom'],
                    'x_center': (match['x0'] + match['x1']) / 2,
                    'y_center': (match['top'] + match['bottom']) / 2
                }
            
            # If exact match fails, try case-insensitive search
            matches = page.search(search_text, case=False)
            
            if matches:
                # Get bounding box from first match
                match = matches[0]
                
                return {
                    'x0': match['x0'],
                    'x1': match['x1'],
                    'top': match['top'],
                    'bottom': match['bottom'],
                    'x_center': (match['x0'] + match['x1']) / 2,
                    'y_center': (match['top'] + match['bottom']) / 2
                }
                
        except Exception as e:
            print(f"Error in exact text matching: {e}")
        
        return None
    
    def _exact_text_location_using_pymupdf(self, search_text, page_num=None):
        """
        Alternative method to find exact text using PyMuPDF for more accurate text location
        
        Args:
            search_text (str): Text to search for
            page_num (int, optional): Specific page number to search or None for all pages
            
        Returns:
            dict: Text position coordinates or None if not found
        """
        try:
            doc = fitz.open(self.pdf_path)
            
            pages_to_search = [page_num] if page_num is not None else range(len(doc))
            
            for p_num in pages_to_search:
                page = doc[p_num]
                text_instances = page.search_for(search_text)
                
                if text_instances:
                    # Get first instance
                    rect = text_instances[0]
                    
                    result = {
                        'page': p_num + 1,
                        'x0': rect.x0,
                        'x1': rect.x1,
                        'top': rect.y0,
                        'bottom': rect.y1,
                        'x_center': (rect.x0 + rect.x1) / 2,
                        'y_center': (rect.y0 + rect.y1) / 2
                    }
                    
                    doc.close()
                    return result
            
            doc.close()
        except Exception as e:
            print(f"Error in PyMuPDF text search: {e}")
        
        return None


# # Example usage
# if __name__ == "__main__":
#     search_texts = [
#         "11150 Ventura Blvd, Studio City, CA 91604",
#         "9052-9058 Sunland Blvd, Sun Valley, CA 91352",
#         "6200 Wilshire Blvd, Los Angeles, CA 90048",
#         "3009 Wabash Ave, Los Angeles, CA 90063",
#         "1471 W Martin Luther King Jr Blvd, Los Angeles, CA 90062",
#         "4 Washington Blvd, Marina Del Rey, CA 90292"
#     ]
#     pdf_path = 'files/sample.pdf'
    
#     # Create visualizer instance
#     visualizer = PDFImageDistanceVisualizer(pdf_path)
    
#     # Process all search texts
#     results = visualizer.process_search_texts(search_texts)