"""
Export Module
Generates enriched Excel output with market insights
"""
import pandas as pd
from typing import List, Dict
from pathlib import Path
import logging

logger = logging.getLogger(__name__)


class ExcelExporter:
    """Exports enriched product data to Excel"""
    
    @staticmethod
    def create_output_excel(
        original_products: List[Dict],
        enriched_data: List[Dict],
        output_path: str
    ) -> str:
        """
        Create output Excel file with original and enriched data.
        
        Args:
            original_products: Original supplier product data
            enriched_data: AI-refined and enriched data
            output_path: Path to save output Excel file
            
        Returns:
            Path to created Excel file
            
        Raises:
            ValueError: If data is invalid or export fails
        """
        if not original_products:
            raise ValueError("No product data to export")
        
        if len(original_products) != len(enriched_data):
            raise ValueError("Original and enriched data length mismatch")
        
        try:
            # Combine original and enriched data
            combined_data = []
            
            for original, enriched in zip(original_products, enriched_data):
                # Start with all original columns
                row = original.copy()
                
                # Remove internal tracking fields
                row.pop('_detected_product_name', None)
                row.pop('_detected_price', None)
                row.pop('_original_row_index', None)
                row.pop('_scraped_from_website', None)
                
                # Add enriched columns
                row['PRODUCT_TITLE'] = enriched.get('product_title', '')
                row['Brand'] = enriched.get('brand', '')
                row['Subcategory'] = enriched.get('subcategory', '')
                row['description'] = enriched.get('description', '')
                row['price_before'] = enriched.get('price_before')  # Market Highest
                row['price_after'] = enriched.get('price_after')    # My Calculated Price
                row['Lowest Market Price'] = enriched.get('lowest_market_price')
                
                # Calculate Discount %: (Lowest Market - My Price) / Lowest Market
                my_price = row['price_after']
                lowest_market = enriched.get('lowest_market_price')
                discount_val = None
                if my_price is not None and lowest_market is not None and lowest_market != 0:
                    discount_val = (lowest_market - my_price) / lowest_market
                row['Discount %'] = discount_val
                
                row['CO2 Offset'] = enriched.get('co2_offset') or enriched.get('co2 offset')
                row['Stock'] = enriched.get('stock_position', 10000)
                row['Expiry Date'] = enriched.get('expiry_date')
                row['item type'] = enriched.get('item_type', 'Unknown')
                
                # Add individual site prices
                site_prices = enriched.get('site_prices', {})
                if isinstance(site_prices, dict):
                    for site, price in site_prices.items():
                        # Create a column for each site, e.g., "Price - Amazon"
                        col_name = f"Price - {site}"
                        row[col_name] = price
                
                combined_data.append(row)
            
            # Create DataFrame
            df = pd.DataFrame(combined_data)
            
            # Sort by Discount % (lowest discount to highest discount)
            # Higher positive discount means my price is MUCH LOWER than market lowest.
            # Lower (negative) discount means my price is HIGHER than market lowest.
            if 'Discount %' in df.columns:
                df = df.sort_values(by='Discount %', ascending=True)
            
            # Ensure output directory exists
            output_dir = Path(output_path).parent
            output_dir.mkdir(parents=True, exist_ok=True)
            
            # Export to Excel
            df.to_excel(output_path, index=False, engine='openpyxl')
            
            logger.info(f"Successfully exported {len(df)} products to {output_path}")
            return output_path
        
        except Exception as e:
            logger.error(f"Failed to export Excel: {str(e)}")
            raise ValueError(f"Export failed: {str(e)}")
    
    @staticmethod
    def format_excel_columns(excel_path: str):
        """
        Apply formatting to Excel file (optional enhancement).
        
        Args:
            excel_path: Path to Excel file to format
        """
        try:
            from openpyxl import load_workbook
            from openpyxl.styles import Font, PatternFill, Alignment
            
            wb = load_workbook(excel_path)
            ws = wb.active
            
            # Style header row
            header_fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
            header_font = Font(bold=True, color="FFFFFF")
            
            for cell in ws[1]:
                cell.fill = header_fill
                cell.font = header_font
                cell.alignment = Alignment(horizontal="center", vertical="center")
            
            # Auto-adjust column widths
            for column in ws.columns:
                max_length = 0
                column_letter = column[0].column_letter
                
                for cell in column:
                    try:
                        if len(str(cell.value)) > max_length:
                            max_length = len(str(cell.value))
                    except:
                        pass
                
                adjusted_width = min(max_length + 2, 50)
                ws.column_dimensions[column_letter].width = adjusted_width
            
            # Apply conditional formatting for Discount %
            # Green: >= 10% (0.1)
            # Yellow: -10% to 10%
            # Red: < -10% (-0.1)
            green_fill = PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid") # Light Green
            yellow_fill = PatternFill(start_color="FFEB9C", end_color="FFEB9C", fill_type="solid") # Light Yellow
            red_fill = PatternFill(start_color="FFC7CE", end_color="FFC7CE", fill_type="solid") # Light Red
            
            discount_col_idx = None
            for idx, cell in enumerate(ws[1], 1):
                if cell.value == 'Discount %':
                    discount_col_idx = idx
                    break
            
            if discount_col_idx:
                for row_idx in range(2, ws.max_row + 1):
                    cell = ws.cell(row=row_idx, column=discount_col_idx)
                    try:
                        val = float(cell.value) if cell.value is not None else None
                        if val is not None:
                            if val >= 0.1:
                                cell.fill = green_fill
                            elif val < -0.1:
                                cell.fill = red_fill
                            else:
                                cell.fill = yellow_fill
                            
                            # Format as percentage
                            cell.number_format = '0.0%'
                    except:
                        pass

            # Save formatted workbook
            wb.save(excel_path)
            logger.info(f"Applied formatting to {excel_path}")
        
        except Exception as e:
            logger.warning(f"Could not apply Excel formatting: {str(e)}")

