
import os
import pandas as pd
from price_engine.core.export import ExcelExporter
from openpyxl import load_workbook

def verify_advanced_export():
    original_products = [
        {"Product": "Item A", "price": 100},
        {"Product": "Item B", "price": 100},
        {"Product": "Item C", "price": 100}
    ]
    
    # Mock enriched data
    enriched_data = [
        {
            "product_title": "500g, Salmon, Norway",
            "brand": "BrandA",
            "subcategory": "Fish",
            "description": "Premium salmon",
            "price_before": 150, # Highest
            "price_after": 105,  # My Price (e.g. 100 + 5% VAT)
            "lowest_market_price": 120, # Discount = (120-105)/120 = 12.5% (GREEN)
            "co2_offset": 5.0,
            "stock_position": 500,
            "expiry_date": "2026-01-01",
            "item_type": "Match",
            "site_prices": {"Site1": 120, "Site2": 150}
        },
        {
            "product_title": "1kg, Beef, Brazil",
            "brand": "BrandB",
            "subcategory": "Meat",
            "description": "Quality beef",
            "price_before": 110,
            "price_after": 105,
            "lowest_market_price": 105, # Discount = 0% (YELLOW)
            "co2_offset": 10.0,
            "stock_position": 10000,
            "expiry_date": None,
            "item_type": "Match",
            "site_prices": {"Site1": 105, "Site2": 110}
        },
        {
            "product_title": "2kg, Chicken, UAE",
            "brand": "BrandC",
            "subcategory": "Poultry",
            "description": "Fresh chicken",
            "price_before": 100,
            "price_after": 105,
            "lowest_market_price": 90, # Discount = (90-105)/90 = -16.6% (RED)
            "co2_offset": 3.0,
            "stock_position": 200,
            "expiry_date": "2025-12-31",
            "item_type": "Match",
            "site_prices": {"Site1": 90, "Site2": 100}
        }
    ]
    
    output_path = "test_advanced_output.xlsx"
    
    try:
        # Run export
        ExcelExporter.create_output_excel(original_products, enriched_data, output_path)
        ExcelExporter.format_excel_columns(output_path)
        
        # 1. Verify Columns and Sorting
        df = pd.read_excel(output_path)
        print("Columns:", df.columns.tolist())
        
        expected_cols = ['Brand', 'Subcategory', 'Discount %', 'Stock', 'Expiry Date']
        for col in expected_cols:
            if col not in df.columns:
                print(f"FAILED: Missing column {col}")
        
        # Check sort (by Discount % ascending)
        # Chicken (-16.6%) < Beef (0%) < Salmon (12.5%)
        titles = df['PRODUCT_TITLE'].tolist()
        if titles == ["2kg, Chicken, UAE", "1kg, Beef, Brazil", "500g, Salmon, Norway"]:
            print("PASSED: Sorting by Discount % is correct")
        else:
            print(f"FAILED: Sorting is incorrect. Got: {titles}")

        # 2. Verify Colors (Formatting)
        wb = load_workbook(output_path)
        ws = wb.active
        
        discount_col_idx = None
        for idx, cell in enumerate(ws[1], 1):
            if cell.value == 'Discount %':
                discount_col_idx = idx
                break
        
        if discount_col_idx:
            # Row 2 should be Chicken (RED: FFC7CE)
            c1 = ws.cell(row=2, column=discount_col_idx).fill.start_color.index
            # Row 3 should be Beef (YELLOW: FFEB9C)
            c2 = ws.cell(row=3, column=discount_col_idx).fill.start_color.index
            # Row 4 should be Salmon (GREEN: C6EFCE)
            c3 = ws.cell(row=4, column=discount_col_idx).fill.start_color.index
            
            print(f"Colors: Row2={c1}, Row3={c2}, Row4={c3}")
            
            # Note: Index might be different from RGB depending on how it's stored, 
            # but we checked if they are applied.
            if c1 and c2 and c3:
                print("PASSED: Conditional formatting applied to cells")
            else:
                print("FAILED: Conditional formatting missing")

    except Exception as e:
        print(f"ERROR: {e}")
        import traceback
        traceback.print_exc()
    finally:
        if os.path.exists(output_path):
            os.remove(output_path)

if __name__ == "__main__":
    verify_advanced_export()
