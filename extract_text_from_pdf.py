import fitz  # PyMuPDF

def extract_text_from_pdf(pdf_path):
    """
    Extract text from a PDF file along with their coordinates.
    
    Args:
        pdf_path (str): Path to the PDF file
        
    Returns:
        list: List of dictionaries containing text data and coordinates
            Each dict has:
            - 'text': The extracted text
            - 'x0': left coordinate
            - 'y0': top coordinate 
            - 'x1': right coordinate
            - 'y1': bottom coordinate
            - 'page': page number
    """
    extracted_text = []
    
    # Open the PDF
    pdf_document = fitz.open(pdf_path)
    
    # Iterate through pages
    for page_num in range(len(pdf_document)):
        page = pdf_document[page_num]
        
        # Extract text blocks with coordinates using dict mode for more complete extraction
        blocks = page.get_text("dict")["blocks"]
        
        # Process each text block
        for block in blocks:
            # Process spans within each block to get all text elements
            if "lines" in block:
                for line in block["lines"]:
                    for span in line["spans"]:
                        text_data = {
                            'text': span["text"].strip(),
                            'x0': span["bbox"][0],
                            'y0': span["bbox"][1],
                            'x1': span["bbox"][2],
                            'y1': span["bbox"][3],
                            'page': page_num + 1
                        }
                        if text_data['text']:  # Only add non-empty text
                            extracted_text.append(text_data)
    
    pdf_document.close()
    return extracted_text

# Example usage
# if __name__ == "__main__":
#     pdf_path = "files/sample.pdf"
#     text_blocks = extract_text_from_pdf(pdf_path)
    
#     for block in text_blocks:
#         print(f"Text: {block['text']}")
#         print(f"Coordinates: ({block['x0']}, {block['y0']}) to ({block['x1']}, {block['y1']})")
#         print(f"Page: {block['page']}\n")
