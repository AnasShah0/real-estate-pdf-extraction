import os
import json
import re
import requests
from typing import List, Dict, Any, Optional
import base64


class PropertyImageProcessor:
    """
    A class to process property images, match them with property addresses,
    and add GPT-4 Vision descriptions to the property JSON.
    """
    
    def __init__(
        self, 
        images_folder: str, 
        json_file_path: str, 
        gpt4_vision_api_key: str,
        output_json_path: Optional[str] = None
    ):
        """
        Initialize the PropertyImageProcessor.
        
        Args:
            images_folder (str): Path to the folder containing property images
            json_file_path (str): Path to the JSON file containing property details
            gpt4_vision_api_key (str): API key for GPT-4 Vision API
            output_json_path (Optional[str]): Path to save the updated JSON file.
                                             If None, will overwrite the input file.
        """
        self.images_folder = images_folder
        self.json_file_path = json_file_path
        self.gpt4_vision_api_key = gpt4_vision_api_key
        self.output_json_path = output_json_path or json_file_path
        
        # Load property data
        self.properties = self._load_json(json_file_path)
        
        # Image processing results
        self.processed_images = []
        self.unmatched_images = []
        self.matched_properties = []
    
    def _load_json(self, file_path: str) -> List[Dict[str, Any]]:
        """
        Load JSON data from file.
        
        Args:
            file_path (str): Path to the JSON file
            
        Returns:
            List[Dict[str, Any]]: List of property dictionaries
        """
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            print(f"Error loading JSON file: {e}")
            return []
    
    def _save_json(self, data: List[Dict[str, Any]], file_path: str) -> None:
        """
        Save JSON data to file.
        
        Args:
            data (List[Dict[str, Any]]): Data to save
            file_path (str): Path to save the JSON file
        """
        try:
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=4)
            print(f"Updated JSON saved to {file_path}")
        except Exception as e:
            print(f"Error saving JSON file: {e}")
    
    def _extract_address_from_image_name(self, image_name: str) -> str:
        """
        Extract address from image file name.
        
        Args:
            image_name (str): Name of the image file
            
        Returns:
            str: Extracted address
        """
        # Extract everything before '_page' in the filename
        match = re.match(r'(.+?)_page\d+_dist\d+\.\w+', image_name)
        if match:
            # Replace underscores with spaces
            address_part = match.group(1).replace('_', ' ')
            return address_part
        return ""
    
    def _get_image_description(self, image_path: str) -> str:
        """
        Get image description using GPT-4o Vision API.
        """
        try:
            # Encode image to base64
            with open(image_path, "rb") as image_file:
                encoded_image = base64.b64encode(image_file.read()).decode('utf-8')

            # Prepare headers and payload
            headers = {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.gpt4_vision_api_key}"
            }

            payload = {
                "model": "gpt-4o",  # ✅ Use the latest model
                "messages": [
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "text",
                                "text": "Describe this property image in detail, focusing on its appearance, features, and any notable characteristics."
                            },
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:image/jpeg;base64,{encoded_image}"
                                }
                            }
                        ]
                    }
                ],
                "max_tokens": 300
            }

            # Make API request
            response = requests.post(
                "https://api.openai.com/v1/chat/completions",
                headers=headers,
                json=payload
            )

            if response.status_code == 200:
                return response.json()["choices"][0]["message"]["content"]
            else:
                print(f"Error getting image description: {response.status_code}")
                print(response.text)
                return "Error getting image description"

        except Exception as e:
            print(f"Error processing image: {e}")
            return "Error processing image"

    def _is_address_match(self, extracted_address: str, property_address: str) -> bool:
        """
        Check if the extracted address matches the property address.
        
        Args:
            extracted_address (str): Address extracted from image name
            property_address (str): Address from property data
            
        Returns:
            bool: True if there's a match, False otherwise
        """
        # Convert both addresses to lowercase for case-insensitive comparison
        extracted_lower = extracted_address.lower()
        property_lower = property_address.lower()
        
        # Check if extracted address is a substring of property address
        if extracted_lower in property_lower:
            return True
        
        # Check if the first part of the address matches
        # Extract the first part (e.g., "8024 Allport Ave")
        extracted_parts = extracted_lower.split(',')[0] if ',' in extracted_lower else extracted_lower
        property_parts = property_lower.split(',')[0] if ',' in property_lower else property_lower
        
        # Check if the first part matches
        if extracted_parts in property_parts or property_parts in extracted_parts:
            return True
            
        # Check individual parts for partial matches
        extracted_words = set(re.findall(r'\b\w+\b', extracted_lower))
        property_words = set(re.findall(r'\b\w+\b', property_lower))
        
        # Calculate intersection of words
        common_words = extracted_words.intersection(property_words)
        
        # Address numbers are especially important for matching
        address_numbers_match = False
        for word in common_words:
            if word.isdigit() and len(word) >= 4:  # Address numbers are typically 4+ digits
                address_numbers_match = True
                break
        
        # If address numbers match and there's a significant overlap
        if address_numbers_match and len(common_words) >= 2:
            return True
            
        return False
    
    def process_images(self) -> None:
        """
        Process all images, match them with properties, and add descriptions.
        """
        # Get list of image files in the folder
        image_files = [f for f in os.listdir(self.images_folder) 
                      if f.endswith(('.png', '.jpg', '.jpeg'))]
        
        print(f"Found {len(image_files)} image files.")
        
        for image_file in image_files:
            print(f"Processing image: {image_file}")
            
            # Extract address from image name
            extracted_address = self._extract_address_from_image_name(image_file)
            if not extracted_address:
                print(f"Could not extract address from {image_file}")
                self.unmatched_images.append(image_file)
                continue
                
            print(f"Extracted address: {extracted_address}")
            
            # Find matching property
            matched = False
            for property_idx, property_data in enumerate(self.properties):
                property_address = property_data.get("property_address", "")
                
                if self._is_address_match(extracted_address, property_address):
                    print(f"Match found! {property_address}")
                    
                    # Get image description
                    image_path = os.path.join(self.images_folder, image_file)
                    description = self._get_image_description(image_path)
                    
                    # Add image description to property data
                    self.properties[property_idx]["image_description"] = description
                    
                    # Add to matched properties
                    self.matched_properties.append(property_address)
                    self.processed_images.append(image_file)
                    
                    matched = True
                    break
            
            if not matched:
                print(f"No match found for {extracted_address}")
                self.unmatched_images.append(image_file)
    
    def save_results(self) -> None:
        """
        Save the updated property data with image descriptions.
        """
        self._save_json(self.properties, self.output_json_path)
    
    def print_stats(self) -> None:
        """
        Print statistics about the processing.
        """
        print("\n--- Processing Statistics ---")
        print(f"Total properties: {len(self.properties)}")
        print(f"Processed images: {len(self.processed_images)}")
        print(f"Matched properties: {len(self.matched_properties)}")
        print(f"Unmatched images: {len(self.unmatched_images)}")
        
        if self.unmatched_images:
            print("\nUnmatched images:")
            for img in self.unmatched_images:
                print(f" - {img}")
                
        if self.matched_properties:
            print("\nMatched properties:")
            for prop in self.matched_properties:
                print(f" - {prop}")
    
    def run(self) -> None:
        """
        Run the complete processing pipeline.
        """
        print("Starting property image processing...")
        self.process_images()
        self.save_results()
        self.print_stats()
        print("Processing completed!")


# Example usage:
# if __name__ == "__main__":
#     # Configuration
#     images_folder = "output_pdfs"
#     json_file_path = "extracted_properties.json"
#     gpt4_vision_api_key = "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"
#     output_json_path = "updated_properties.json"
    
#     # Create processor and run
#     processor = PropertyImageProcessor(
#         images_folder=images_folder,
#         json_file_path=json_file_path,
#         gpt4_vision_api_key=gpt4_vision_api_key,
#         output_json_path=output_json_path
#     )
    
#     processor.run()