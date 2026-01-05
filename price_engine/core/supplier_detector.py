"""
Supplier Detection Module
Extracts and normalizes supplier name from uploaded file name
"""
import re
from pathlib import Path


class SupplierDetector:
    """Detects supplier name from uploaded Excel file name"""
    
    @staticmethod
    def extract_supplier_name(filename: str) -> str:
        """
        Extract supplier name from file name.
        
        Examples:
            "truebell list before 17th.xlsx" -> "truebell"
            "ABC Company_price_list.xlsx" -> "abc company"
            
        Args:
            filename: Original uploaded file name
            
        Returns:
            Normalized supplier name (lowercase, single spaces)
            
        Raises:
            ValueError: If filename is empty or invalid
        """
        if not filename or not filename.strip():
            raise ValueError("Filename cannot be empty")
        
        # Remove file extension
        name_without_ext = Path(filename).stem
        
        # Extract first meaningful word(s) before common separators
        # Split by common delimiters: space, underscore, dash, numbers
        parts = re.split(r'[_\-\s]+', name_without_ext)
        
        # Take the first part as supplier name
        # Remove any trailing numbers or dates
        supplier_raw = parts[0] if parts else name_without_ext
        
        # Clean and normalize
        supplier_clean = re.sub(r'\d+', '', supplier_raw)  # Remove numbers
        supplier_clean = supplier_clean.strip()
        supplier_clean = supplier_clean.lower()
        
        if not supplier_clean:
            raise ValueError(f"Could not extract supplier name from: {filename}")
        
        return supplier_clean
    
    @staticmethod
    def validate_supplier_exists(supplier_name: str, vendor_data: list) -> bool:
        """
        Check if supplier exists in vendor automation data.
        
        Args:
            supplier_name: Normalized supplier name
            vendor_data: List of vendor records
            
        Returns:
            True if supplier exists, False otherwise
        """
        if not vendor_data:
            return False
        
        # Normalize and compare
        for vendor in vendor_data:
            vendor_name = vendor.get('Vendor Name', '').lower().strip()
            if vendor_name == supplier_name:
                return True
        
        return False

