"""
Vendor Automation Lookup Module
Matches suppliers with vendor automation data to get scraping configuration
"""
import pandas as pd
from typing import Dict, List, Optional
from pathlib import Path
import logging

logger = logging.getLogger(__name__)


class VendorLookup:
    """Looks up vendor automation data for suppliers"""
    
    def __init__(self, vendor_automation_file: str):
        """
        Initialize vendor lookup with automation Excel file.
        
        Args:
            vendor_automation_file: Path to Vendor Automation Excel file
            
        Raises:
            FileNotFoundError: If automation file doesn't exist
            ValueError: If automation file is invalid
        """
        if not Path(vendor_automation_file).exists():
            raise FileNotFoundError(f"Vendor automation file not found: {vendor_automation_file}")
        
        try:
            self.df = pd.read_excel(vendor_automation_file)
            self.df.columns = self.df.columns.str.strip()  # Clean column names
            
            # Verify required columns exist
            required_columns = ['Vendor Name', 'Source Website']
            missing = [col for col in required_columns if col not in self.df.columns]
            if missing:
                raise ValueError(f"Vendor automation file missing required columns: {missing}")
            
            logger.info(f"Loaded vendor automation data with {len(self.df)} vendors")
            
        except Exception as e:
            raise ValueError(f"Failed to load vendor automation file: {str(e)}")
    
    def get_all_vendors(self) -> List[Dict]:
        """
        Get all vendor records as list of dictionaries.
        
        Returns:
            List of vendor data dictionaries
        """
        return self.df.to_dict('records')
    
    def lookup_vendor(self, supplier_name: str) -> Optional[Dict]:
        """
        Look up vendor configuration by supplier name.
        
        Args:
            supplier_name: Normalized supplier name
            
        Returns:
            Vendor configuration dictionary or None if not found
        """
        supplier_name_lower = supplier_name.lower().strip()
        
        for idx, row in self.df.iterrows():
            vendor_name = str(row.get('Vendor Name', '')).lower().strip()
            if vendor_name == supplier_name_lower:
                vendor_data = row.to_dict()
                logger.info(f"Found vendor configuration for: {supplier_name}")
                return vendor_data
        
        logger.warning(f"No vendor configuration found for: {supplier_name}")
        return None
    
    @staticmethod
    def parse_source_websites(source_website_field: str) -> List[str]:
        """
        Parse source website field into list of URLs.
        
        The field may contain:
        - Single URL
        - Multiple URLs separated by commas, semicolons, or newlines
        
        Args:
            source_website_field: Raw source website field value
            
        Returns:
            List of website URLs
        """
        if pd.isna(source_website_field) or not source_website_field:
            return []
        
        # Convert to string and split by common separators
        websites_str = str(source_website_field)
        
        # Split by comma, semicolon, or newline
        import re
        websites = re.split(r'[,;\n]+', websites_str)
        
        # Clean and filter
        websites = [w.strip() for w in websites if w.strip()]
        
        # Ensure URLs start with http:// or https://
        cleaned_websites = []
        for website in websites:
            if not website.startswith(('http://', 'https://')):
                website = 'https://' + website
            cleaned_websites.append(website)
        
        return cleaned_websites
    
    def get_vendor_config(self, supplier_name: str) -> Dict:
        """
        Get complete vendor configuration for scraping.
        
        Args:
            supplier_name: Normalized supplier name
            
        Returns:
            Dictionary with vendor configuration
            
        Raises:
            ValueError: If vendor not found
        """
        vendor_data = self.lookup_vendor(supplier_name)
        
        if not vendor_data:
            raise ValueError(
                f"Supplier '{supplier_name}' not found in Vendor Automation file. "
                "Please add this supplier to the automation file first."
            )
        
        # Parse and structure the configuration
        config = {
            'vendor_name': vendor_data.get('Vendor Name'),
            'category': vendor_data.get('Category', ''),
            'commission_type': vendor_data.get('Commission Type', ''),
            'vat_type': vendor_data.get('VAT Type', ''),
            'source_websites': self.parse_source_websites(vendor_data.get('Source Website', '')),
            'data_entry_comment': vendor_data.get('Data Entry Comment', ''),
        }
        
        if not config['source_websites']:
            logger.warning(f"No source websites found for vendor: {supplier_name}")
        
        return config

