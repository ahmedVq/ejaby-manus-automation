"""
Excel Reader Module
Robust parser for supplier Excel files with dynamic column detection
"""
import pandas as pd
from typing import Dict, List, Optional
from pathlib import Path
import logging

logger = logging.getLogger(__name__)


class ExcelReader:
    """Reads and parses supplier Excel files with unknown layouts"""
    
    # Keywords to identify product name columns (prioritized order)
    PRODUCT_NAME_KEYWORDS = [
        'product title', 'product name', 'product description',
        'title', 'name', 'description', 'product', 'item'
    ]
    
    # Keywords to identify price columns
    PRICE_KEYWORDS = ['price', 'cost', 'amount', 'value', 'rate']
    
    @staticmethod
    def read_excel(file_path: str, sheet_name: int = 0) -> pd.DataFrame:
        """
        Read Excel file into DataFrame.
        
        Args:
            file_path: Path to Excel file
            sheet_name: Sheet index or name (default: first sheet)
            
        Returns:
            DataFrame with Excel data
            
        Raises:
            FileNotFoundError: If file doesn't exist
            ValueError: If file cannot be read
        """
        if not Path(file_path).exists():
            raise FileNotFoundError(f"Excel file not found: {file_path}")
        
        try:
            # Read first 3 rows to detect header location
            df_preview = pd.read_excel(file_path, sheet_name=sheet_name, header=None, nrows=3)
            
            if len(df_preview) == 0:
                raise ValueError("Excel file is empty")
            
            # Check each of the first 3 rows for header keywords
            header_keywords = ['product', 'title', 'name', 'price', 'code', 'batch', 'stock']
            header_row_index = None
            
            for idx in range(min(3, len(df_preview))):
                row_str = ' '.join(df_preview.iloc[idx].astype(str).str.lower().values)
                keyword_count = sum(1 for kw in header_keywords if kw in row_str)
                
                # If row has 2+ header keywords, it's likely the header row
                if keyword_count >= 2:
                    header_row_index = idx
                    logger.info(f"Found header row at index {idx}")
                    break
            
            # Read the Excel with appropriate header setting
            if header_row_index is not None:
                df = pd.read_excel(file_path, sheet_name=sheet_name, header=header_row_index)
                logger.info(f"Using row {header_row_index} as column headers")
            else:
                df = pd.read_excel(file_path, sheet_name=sheet_name)
                logger.info("No explicit header row found, using default pandas behavior")
            
            if df.empty:
                raise ValueError("Excel file has no data rows")
            
            # Clean column names
            df.columns = df.columns.astype(str).str.strip()
            
            logger.info(f"Successfully read Excel with {len(df)} rows and {len(df.columns)} columns")
            logger.info(f"Columns: {list(df.columns)}")
            return df
            
        except Exception as e:
            raise ValueError(f"Failed to read Excel file: {str(e)}")
    
    @classmethod
    def detect_product_name_column(cls, df: pd.DataFrame) -> Optional[str]:
        """
        Detect which column contains product names using heuristics.
        Prefers longer descriptive text over short codes.
        
        Args:
            df: DataFrame with Excel data
            
        Returns:
            Column name that likely contains product names, or None if not found
        """
        # Try exact keyword matches first (in prioritized order)
        for keyword in cls.PRODUCT_NAME_KEYWORDS:
            for col in df.columns:
                col_lower = str(col).lower().strip()
                if keyword.lower() in col_lower:
                    # Verify it's not a very short column (avoid product codes)
                    non_null = df[col].dropna()
                    if len(non_null) > 0:
                        avg_length = non_null.astype(str).str.len().mean()
                        if avg_length > 15:  # Must have avg > 15 chars
                            logger.info(f"Detected product name column by keyword '{keyword}': {col} (avg length: {avg_length:.1f})")
                            return col
        
        # Fallback: Find the string column with LONGEST average text length
        # This prioritizes full product descriptions over short product codes
        string_columns = []
        
        for col in df.columns:
            # Skip columns that look like codes in their name
            col_str = str(col).lower()
            if any(x in col_str for x in ['code', 'id', 'sku', 'barcode']):
                continue
                
            if df[col].dtype == 'object':  # String column
                non_null = df[col].dropna()
                if len(non_null) > 0:
                    avg_length = non_null.astype(str).str.len().mean()
                    # Min 20 chars to avoid short codes, max 500 for descriptions
                    if 20 < avg_length < 500:
                        string_columns.append((col, avg_length))
        
        # Sort by average length (longest first) and pick the best candidate
        if string_columns:
            string_columns.sort(key=lambda x: x[1], reverse=True)
            best_col = string_columns[0][0]
            logger.info(f"Detected product name column (longest text): {best_col} (avg length: {string_columns[0][1]:.1f})")
            return best_col
        
        logger.warning("Could not detect product name column")
        return None
    
    @classmethod
    def detect_price_column(cls, df: pd.DataFrame) -> Optional[str]:
        """
        Detect which column contains prices.
        
        Args:
            df: DataFrame with Excel data
            
        Returns:
            Column name that likely contains prices, or None if not found
        """
        for col in df.columns:
            col_lower = col.lower().strip()
            for keyword in cls.PRICE_KEYWORDS:
                if keyword in col_lower:
                    # Verify it contains numeric data
                    try:
                        pd.to_numeric(df[col], errors='coerce')
                        logger.info(f"Detected price column: {col}")
                        return col
                    except:
                        continue
        
        # Fallback: Look for numeric columns
        numeric_cols = df.select_dtypes(include=['number']).columns
        if len(numeric_cols) > 0:
            logger.info(f"Using heuristic-detected price column: {numeric_cols[0]}")
            return numeric_cols[0]
        
        logger.warning("Could not detect price column")
        return None
    
    @classmethod
    def parse_supplier_file(cls, file_path: str) -> List[Dict]:
        """
        Parse supplier Excel file and extract product data.
        
        Args:
            file_path: Path to supplier Excel file
            
        Returns:
            List of dictionaries containing product data with original columns preserved
            
        Raises:
            ValueError: If critical columns cannot be detected
        """
        df = cls.read_excel(file_path)
        
        # Detect key columns
        product_col = cls.detect_product_name_column(df)
        price_col = cls.detect_price_column(df)
        
        if not product_col:
            raise ValueError(
                "Could not detect product name column. "
                "Please ensure your Excel has a column with product names."
            )
        
        # Convert DataFrame to list of dictionaries, preserving all columns
        products = []
        for idx, row in df.iterrows():
            product_data = row.to_dict()
            
            # Add standardized keys for easy access
            product_data['_detected_product_name'] = row.get(product_col)
            product_data['_detected_price'] = row.get(price_col) if price_col else None
            product_data['_original_row_index'] = idx
            
            # Skip rows with empty product names
            if pd.isna(product_data['_detected_product_name']) or \
               str(product_data['_detected_product_name']).strip() == '':
                continue
            
            products.append(product_data)
        
        logger.info(f"Parsed {len(products)} products from supplier file")
        return products

