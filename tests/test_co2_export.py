
import os
import pandas as pd
from price_engine.core.export import ExcelExporter

def test_co2_export():
    original_products = [
        {"Product Name": "Beef", "price": 100}
    ]
    enriched_data = [
        {
            "product_title": "Premium Beef",
            "description": "High quality beef",
            "price_before": 120,
            "price_after": 100,
            "lowest_market_price": 100,
            "highest_market_price": 120,
            "lowest_price_websites": ["site1"],
            "highest_price_websites": ["site2"],
            "stock_position": "In Stock",
            "item_type": "Match",
            "site_prices": {"site1": 100, "site2": 120},
            "co2 offset": 5.5
        }
    ]
    output_path = "test_co2_output.xlsx"
    
    try:
        ExcelExporter.create_output_excel(original_products, enriched_data, output_path)
        
        # Verify the file exists
        if not os.path.exists(output_path):
            print("FAILED: Output file not created")
            return
            
        # Read the file back
        df = pd.read_excel(output_path)
        print("Columns in exported Excel:", df.columns.tolist())
        
        if "CO2 Offset" in df.columns:
            val = df.iloc[0]["CO2 Offset"]
            if val == 5.5:
                print("PASSED: CO2 Offset column found and value is correct (5.5)")
            else:
                print(f"FAILED: CO2 Offset value is {val}, expected 5.5")
        else:
            print("FAILED: CO2 Offset column NOT found in Excel")
            
    finally:
        if os.path.exists(output_path):
            os.remove(output_path)

if __name__ == "__main__":
    test_co2_export()
