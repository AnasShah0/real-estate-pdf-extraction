from openai import OpenAI
import json
from typing import List, Dict, Any
import json
import os
import time
from typing import List, Dict, Any, Optional
import pdfplumber
from openai import OpenAI
import fitz


class PropertyDataExtractor:
    def __init__(self, api_key=None):
        """Initialize with OpenAI client"""
        self.client = OpenAI(api_key=api_key) if api_key else OpenAI()
        
    def load_extracted_text(self, filepath):
        """
        Load text from the given file path and set it to self.extracted_text.
        """
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                self.extracted_text = f.read()
            print(f"Loaded extracted text from {filepath}")
        except Exception as e:
            print(f"Failed to load extracted text: {e}")
            self.extracted_text = ""

    def process_pdf_to_markdown(self, pdf_path, output_file, split_folder="split_pages", output_dir=None):
        if not os.path.exists(pdf_path):
            raise FileNotFoundError(f"PDF not found: {pdf_path}")

        # IMPORTANT: Reset extracted_text at the beginning
        self.extracted_text = ""
        
        # Use output_dir if provided
        if output_dir:
            split_folder = os.path.join(output_dir, split_folder)
        
        os.makedirs(split_folder, exist_ok=True)

        for file in os.listdir(split_folder):
            if file.endswith('.pdf'):
                os.remove(os.path.join(split_folder, file))

        doc = fitz.open(pdf_path)
        print(f"Total pages in PDF: {len(doc)}")
        
        for i, page in enumerate(doc):
            # Pehle split_folder me save karna (agar aapko zarurat ho)
            new_doc = fitz.open()
            new_doc.insert_pdf(doc, from_page=i, to_page=i)
            output_path_split = os.path.join(split_folder, f"{i+1}.pdf")
            new_doc.save(output_path_split)


            new_doc.close()
            print(f"Saved page {i+1} to both folders")
            
        doc.close()


        split_files = sorted(os.listdir(split_folder), key=lambda x: int(os.path.splitext(x)[0]))
        print(f"Processing {len(split_files)} split files")
        
        with open(output_file, "w", encoding="utf-8") as out:
            for pdf_file in split_files:
                page_num = int(os.path.splitext(pdf_file)[0])
                pdf_path_page = os.path.join(split_folder, pdf_file)
                print(f"Processing page {page_num} from file {pdf_file}...")

                doc_page = fitz.open(pdf_path_page)
                text = ""
                for p in doc_page:
                    text += p.get_text()
                doc_page.close()

                self.extracted_text += text + "\n\n"

                prompt = f"Extract markdown from the following page text:\n\n{text}"

                try:
                    response = self.client.chat.completions.create(
                        model="gpt-4o-mini",
                        messages=[
                            {"role": "system", "content": "You are an accurate data extraction assistant."},
                            {"role": "user", "content": prompt}
                        ],
                        temperature=0.0,
                        max_tokens=3000,
                    )
                    markdown = response.choices[0].message.content.strip()
                except Exception as e:
                    print(f"OpenAI API call failed: {e}")
                    markdown = f"**Error: {e}**"

                out.write(f"## Page {page_num}\n\n")
                out.write(markdown + "\n\n---\n\n")

                time.sleep(1)

        print(f"All pages processed. Markdown saved to {output_file}")
        print(f"Total extracted text length: {len(self.extracted_text)} characters")

        return self.extracted_text
    
            
    def extract_property_names(self) -> List[str]:
        """
        Extract property names/addresses from the text using OpenAI.
        
        Returns:
            List of property addresses
        """
        if not self.extracted_text:
            print("No text available. Please extract text from PDF first.")
            return []
        
        print("Extracting property names...")
        
        prompt = f"""
       
                TASK: Extract ONLY legitimate property listings with detailed information from the document text.

        STEP 1 - IDENTIFY GENUINE PROPERTY LISTINGS:
        Look for any entries that appear to describe a **real property for sale or lease**. A valid listing typically includes information such as:
        - Price or rent amount (e.g., "$2,500/month", "$450,000")
        - Square footage or lot size (e.g., "1,200 sq ft", "0.5 acres")
        - Type of property (e.g., office building, apartment, warehouse, retail space)
        - Zoning or land use description (e.g., "C-2 zoning", "commercial zone")
        - Building specifications (e.g., "2-story", "built in 1985", "recently renovated")
        - Property features or amenities (e.g., "parking spaces", "elevator", "HVAC system")
        - Lease terms or sale conditions
        - References to property management or listing agent (without being a broker office address)

        This type of data is commonly found in actual property listings.

        STEP 2 - STRICT EXCLUSIONS:
        Do NOT return addresses or names that are:
        - Broker/agent office addresses
        - Company headquarters or contact locations
        - General neighborhood or city references
        - Street intersections without further property detail
        - Example or placeholder addresses
        - Contact addresses from headers, footers, or signatures
        - Any mention without actual property-related detail

        STEP 3 - VALIDATION:
        Ask yourself for each entry:
        - Does it describe a real property for sale or lease?
        - Does it contain descriptive details about the property?
        - Is it clearly not just an office, HQ, or contact address?


        STEP 4 - OUTPUT FORMAT:
        From the **FOOTER** section of the document, return ONLY the list of valid property names that meet the above criteria.

        RETURN FORMAT:
        A single Python list of validated property names:
        [VALID ADDRESS 1, VALID ADDRESS 2, VALID ADDRESS 3, ...]

        ALERT: Provide only the list, in exact format, with no explanation or extra text before or after it. Do not include any address that does not meet all validation rules.

        TEXT:
        {self.extracted_text}
        """
        
        result = self.call_openai(prompt)
        
        # Clean response to remove unwanted symbols
        clean_result = result.replace("```json", "").replace("```", "").strip()
        
        # Handle single property name or multiple property names
        if clean_result:
            # If it's a single property name, put it in a list
            if clean_result and not clean_result.startswith('['):
                property_names = [clean_result]
                print(f"Found 1 property name: {clean_result}")
            else:
                # Try to parse as JSON if it looks like JSON
                try:
                    property_names = json.loads(clean_result)
                    print(f"Found {len(property_names)} property names")
                except json.JSONDecodeError:
                    # If JSON parsing fails, treat as single property name
                    property_names = [clean_result]
                    print(f"Found 1 property name: {clean_result}")
        else:
            property_names = []
            print("No property names found")
        
        self.property_addresses = property_names
        return property_names
        
    def extract_property_page_mapping(self, md_file_path: str, property_list: List[str]) -> Dict[str, List[int]]:
        """
        Extract page mapping for each property from markdown file
        
        Args:
            md_file_path: Path to markdown file
            property_list: List of property names to search for
            
        Returns:
            Dictionary mapping property names to page numbers
        """
        print("Step 1: Extracting property page mapping...")
        
        # Read the entire markdown file content
        with open(md_file_path, 'r', encoding='utf-8') as file:
            md_content = file.read()
        
        # Construct prompt with specific output format requirements
        prompt = f"""
        You are given the following markdown document extracted per page:
        {md_content}

        And the following list of properties:
        {property_list}

        Your task is to identify and list the page numbers where information about each property appears in the markdown document.

        IMPORTANT INSTRUCTIONS:
        1. Look for exact property names or variations (e.g., "2445 E 12TH ST | UNIT B", "2445 E 12TH ST, UNIT B", "UNIT B", etc.)
        2. Include pages with detailed information, floor plans, specifications, features, or any property-specific content
        3. Do NOT include pages that only have general property photos or company information without specific unit details
        4. Review each page carefully before making determination

        OUTPUT FORMAT (return only valid JSON):
        {{
          "property_name_1": [page_numbers],
          "property_name_2": [page_numbers], 
          "property_name_3": [page_numbers]
        }}

        Return only the JSON object, no additional text or explanation.
        """

        # Call the chat completion API
        response = self.client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "You are an accurate data page identification assistant. Always respond with valid JSON format only."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.1,
            max_tokens=1000,
        )

        # Extract and clean the response
        response_content = response.choices[0].message.content.strip()
        
        try:
            # Clean the response content - remove markdown code blocks if present
            clean_response = response_content
            if clean_response.startswith('```json'):
                clean_response = clean_response.replace('```json', '').replace('```', '').strip()
            elif clean_response.startswith('```'):
                clean_response = clean_response.replace('```', '').strip()
            
            # Parse the JSON response
            pages_mapping = json.loads(clean_response)
            
            print("Property Page Mapping:")
            print("=" * 50)
            for property_name, page_numbers in pages_mapping.items():
                print(f"{property_name}: Pages {page_numbers}")
            
            return pages_mapping, md_content
            
        except json.JSONDecodeError as e:
            print("Error: Could not parse JSON response")
            print("Raw response:")
            print(repr(response_content))
            print(f"JSON Error: {e}")
            return {}, md_content


    def divide_pages_into_chunks(self, page_numbers: List[int], chunk_size: int = 2) -> List[List[int]]:
        """
        Divide page numbers into chunks of specified size
        
        Args:
            page_numbers: List of page numbers [7, 8, 9, 10, 11]
            chunk_size: Size of each chunk (default: 2)
            
        Returns:
            List of chunks [[7, 8], [9, 10], [11]]
        """
        chunks = []
        for i in range(0, len(page_numbers), chunk_size):
            chunk = page_numbers[i:i + chunk_size]
            chunks.append(chunk)
        
        return chunks

    def extract_pages_content(self, md_content: str, page_numbers: List[int]) -> str:
        """
        Extract content from specific pages in markdown
        
        Args:
            md_content: Full markdown content
            page_numbers: List of page numbers to extract
            
        Returns:
            Extracted content as string
        """
        extracted_content = ""
        lines = md_content.split('\n')
        current_page = 0
        capturing = False
        
        for line in lines:
            # Check if this line indicates a new page
            if line.strip().startswith('## Page '):
                try:
                    current_page = int(line.strip().split('## Page ')[1])
                    capturing = current_page in page_numbers
                except:
                    pass
            
            # If we're capturing this page, add the line
            if capturing:
                extracted_content += line + '\n'
        
        return extracted_content.strip()

    
    def extract_property_data_from_chunk(self, property_name: str, chunk_content: str, chunk_pages: List[int]) -> Dict[str, Any]:
        """
        Extract data from a single chunk of pages for a property
        
        Args:
            property_name: Name of the property (UNIT B, UNIT C, etc.)
            chunk_content: Text content from the chunk
            chunk_pages: Page numbers in this chunk
            
        Returns:
            Dictionary with extracted data
        """
        prompt = f"""
        You are an expert data extractor for commercial real estate properties.

        Below is the text for property "{property_name}" from pages {chunk_pages}.
        
        IMPORTANT: The property being analyzed is specifically "{property_name}". 
        Look for information that pertains to this specific unit/property.
        
        Extract the following fields in JSON format (only include fields that you find in the text):
        
        {{
            "property_address": "{property_name}",
            "property_type": "Type of property (industrial, retail, office, etc.)",
            "price": "Purchase price if available",
            "rent": "Rental price if available", 
            "lease_type": "Type of lease (NNN, gross, etc.)",
            "available_sqft": "Square footage available for this specific unit",
            "zoning": "Zoning information",
            "clear_height": "Clear height for warehouses",
            "power": "Power specifications",
            "drive_ins": "Number of drive-in doors for this unit",
            "dock_high": "Number of dock-high doors for this unit", 
            "parking_ratio": "Parking ratio",
            "year_built": "Year the property was built",
            "broker_name": "Name of the broker",
            "notes": "Any other important information specific to {property_name}",
            "chunk_pages": {chunk_pages}
        }}

        CRITICAL INSTRUCTIONS:
        - Focus ONLY on information related to "{property_name}"
        - For any field not found in the text, use null value
        - Only extract information that is clearly present in the text
        - Do not mix information from different units
        - Return ONLY the JSON object and nothing else
        - Include the chunk_pages field as provided above

        TEXT FROM PAGES {chunk_pages} FOR {property_name}:
        {chunk_content}
        """
        
        try:
            result = self.call_openai(prompt)
            clean_result = result.replace("```json", "").replace("```", "").strip()
            data = json.loads(clean_result)
            
            # Ensure property_address stays as original property_name
            data["property_address"] = property_name
            
            print(f"   ✓ Extracted data from pages {chunk_pages} for {property_name}")
            return data
            
        except Exception as e:
            print(f"   ✗ Error extracting data from pages {chunk_pages}: {e}")
            return {
                "property_address": property_name,
                "chunk_pages": chunk_pages,
                "error": str(e)
            }


    def merge_property_data_chunks(self, property_name: str, chunks_data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Merge data from multiple chunks into a single property record
        
        Args:
            property_name: Name of the property (original from extraction)
            chunks_data: List of data dictionaries from different chunks
            
        Returns:
            Merged property data dictionary
        """
        print(f"   Merging data from {len(chunks_data)} chunks for {property_name}")
        
        # Initialize merged data with ORIGINAL property name
        merged_data = {
            "property_address": property_name  # Keep original property name
            # "processed_pages": [],  # Commented out - not needed
            # "data_sources": []      # Commented out - not needed
        }
        
        # Collect all non-null values from chunks
        all_fields = set()
        for chunk_data in chunks_data:
            if chunk_data:  # Check if chunk_data is not None/empty
                all_fields.update(chunk_data.keys())
        
        # Merge each field intelligently
        for field in all_fields:
            if field in ['chunk_pages', 'processed_pages', 'data_sources']:
                continue
            
            # Skip property_address field - we already set it to original name
            if field == 'property_address':
                continue
                
            values = []
            # sources = []  # Commented out - not needed
            
            for chunk_data in chunks_data:
                if (chunk_data and 
                    field in chunk_data and 
                    chunk_data[field] is not None and 
                    chunk_data[field] != "" and
                    chunk_data[field] != property_name):  # Avoid circular reference
                    
                    values.append(chunk_data[field])
                    # if 'chunk_pages' in chunk_data:  # Commented out - not needed
                    #     sources.append(f"Pages {chunk_data['chunk_pages']}")
            
            if values:
                # Remove duplicates while preserving order
                unique_values = []
                for val in values:
                    if val not in unique_values:
                        unique_values.append(val)
                
                # Merge logic based on field type
                if len(unique_values) == 1:
                    merged_data[field] = unique_values[0]
                else:
                    # For notes field, combine all unique values
                    if field == "notes":
                        merged_data[field] = " | ".join(unique_values)
                    # For address-like fields, take the most complete one
                    elif field in ["property_address", "address"]:
                        # Take the longest/most complete address
                        merged_data[field] = max(unique_values, key=len)
                    # For numeric fields, take first non-null
                    elif field in ["rent", "price", "available_sqft", "clear_height"]:
                        merged_data[field] = unique_values[0]
                    # For other fields, take first value
                    else:
                        merged_data[field] = unique_values[0]
                        
                # Track data sources - COMMENTED OUT
                # if sources:
                #     merged_data["data_sources"].append(f"{field}: {', '.join(set(sources))}")
            else:
                merged_data[field] = None
        
        # Collect all processed pages - COMMENTED OUT
        # for chunk_data in chunks_data:
        #     if chunk_data and 'chunk_pages' in chunk_data:
        #         merged_data["processed_pages"].extend(chunk_data['chunk_pages'])
        
        # Remove duplicates and sort - COMMENTED OUT
        # merged_data["processed_pages"] = sorted(list(set(merged_data["processed_pages"])))
        
        return merged_data


    def extract_property_sections_with_chunking(self, md_file_path: str, property_list: List[str], chunk_size: int = 2) -> List[Dict[str, Any]]:
        """
        Extract property data using page chunking approach
        
        Args:
            md_file_path: Path to markdown file
            property_list: List of property names
            chunk_size: Number of pages per chunk (default: 2)
            
        Returns:
            List of merged property data dictionaries
        """
        print("Extracting property sections using page chunking...")
        
        # Get page mapping
        pages_mapping, md_content = self.extract_property_page_mapping(md_file_path, property_list)
        
        if not pages_mapping:
            print("No page mapping found!")
            return []
        
        all_property_data = []
        
        print("\n" + "="*70)
        print("EXTRACTING PROPERTY DATA WITH PAGE CHUNKING")
        print("="*70)
        
        # Process each property
        for property_name, page_numbers in pages_mapping.items():
            print(f"\n{'='*60}")
            print(f"PROPERTY: {property_name}")
            print(f"TOTAL PAGES: {page_numbers}")
            print('='*60)
            
            # Divide pages into chunks
            page_chunks = self.divide_pages_into_chunks(page_numbers, chunk_size)
            print(f"Divided into {len(page_chunks)} chunks: {page_chunks}")
            
            chunks_data = []
            
            # Process each chunk
            for i, chunk_pages in enumerate(page_chunks):
                print(f"\n  Processing chunk {i+1}/{len(page_chunks)}: Pages {chunk_pages}")
                
                # Extract content for this chunk
                chunk_content = self.extract_pages_content(md_content, chunk_pages)
                
                if chunk_content.strip():
                    # Extract data from this chunk
                    chunk_data = self.extract_property_data_from_chunk(
                        property_name, chunk_content, chunk_pages
                    )
                    chunks_data.append(chunk_data)
                    
                    # Preview of extracted data
                    print(f"    Data preview: {list(chunk_data.keys())[:5]}...")
                else:
                    print(f"    No content found for pages {chunk_pages}")
                
                # Small delay between API calls
                time.sleep(0.5)
            
            # Merge data from all chunks for this property
            if chunks_data:
                merged_property_data = self.merge_property_data_chunks(property_name, chunks_data)
                all_property_data.append(merged_property_data)
                
                print(f"\n  ✓ Completed processing {property_name}")
                print(f"    Total fields extracted: {len([k for k, v in merged_property_data.items() if v is not None])}")
                # print(f"    Processed pages: {merged_property_data['processed_pages']}")
            else:
                print(f"\n  ✗ No data extracted for {property_name}")
        
        print(f"\n✓ Processed {len(all_property_data)} properties with chunking approach")
        return all_property_data

    def call_openai(self, prompt: str) -> str:
        """
        Call OpenAI API with given prompt
        
        Args:
            prompt: The prompt to send
            
        Returns:
            Response content
        """
        response = self.client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "You are an expert data extractor for commercial real estate properties. Always return valid JSON."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.1,
            max_tokens=2000,
        )
        return response.choices[0].message.content

    def save_results(self, property_data: List[Dict[str, Any]], output_file: str = "extracted_property_data.json", output_dir=None):
        """
        Save extracted property data to JSON file
        
        Args:
            property_data: List of property data dictionaries
            output_file: Output filename
            output_dir: Optional output directory
        """
        # Use output_dir if provided
        if output_dir:
            output_file = os.path.join(output_dir, os.path.basename(output_file))
        
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(property_data, f, indent=2, ensure_ascii=False)
        
        print(f"\n✓ Property data saved to {output_file}")

    def run_complete_extraction_with_chunking(self, md_file_path: str, property_list: List[str], chunk_size: int = 2, output_dir=None):
        """
        Run the complete extraction process with page chunking
        
        Args:
            md_file_path: Path to markdown file
            property_list: List of property names
            chunk_size: Number of pages per chunk
            output_dir: Optional output directory
        """
        print("="*70)
        print("STARTING COMPLETE PROPERTY DATA EXTRACTION WITH CHUNKING")
        print("="*70)
        
        # Extract property data using chunking approach
        property_data = self.extract_property_sections_with_chunking(md_file_path, property_list, chunk_size)
        
        if not property_data:
            print("No data extracted. Stopping process.")
            return
        
        # Save results with output_dir
        output_file = "extracted_property_data_chunked.json"
        self.save_results(property_data, output_file, output_dir)
        
        # Print summary
        print("\n" + "="*70)
        print("EXTRACTION SUMMARY")
        print("="*70)
        
        for i, data in enumerate(property_data):
            print(f"\nProperty {i+1}:")
            print(f"Address: {data.get('property_address', 'N/A')}")
            print(f"Type: {data.get('property_type', 'N/A')}")
            print(f"Size: {data.get('available_sqft', 'N/A')} SF")
            print(f"Rent: {data.get('rent', 'N/A')}")
            print(f"Processed Pages: {data.get('processed_pages', 'N/A')}")
            if 'error' in data:
                print(f"Error: {data['error']}")
        
        print(f"\n✓ Process completed! {len(property_data)} properties processed with chunking.")
        
        return property_data


# # Example usage
# if __name__ == "__main__":
#     # Initialize extractor
#     extractor = PropertyDataExtractor()
    
#     # Define properties and file path
#     properties = ['2445 E 12TH ST, UNIT B', '2445 E 12TH ST, UNIT C', '2445 E 12TH ST, UNIT D']
#     md_file_path = '2500 Park Central Blvd - General Park Flyer.md'
    
#     # Run complete extraction with chunking (NEW METHOD)
#     print("Using NEW chunking method:")
#     extractor.run_complete_extraction_with_chunking(md_file_path, properties, chunk_size=2)
    
#     print("\n" + "="*50)
#     print("You can also use the original method:")
#     print("extractor.run_complete_extraction(md_file_path, properties)")