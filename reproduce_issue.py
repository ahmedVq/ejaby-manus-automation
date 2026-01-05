
import os
import sys
from firecrawl import FirecrawlApp
from firecrawl.v2.types import JsonFormat
from pydantic import BaseModel, Field

# Mock schema
class ProductDataSchema(BaseModel):
    product_title: str = Field(description="Full product title")
    price: float = Field(description="Price")

def test_scrape():
    api_key = os.environ.get("FIRECRAWL_API_KEY")
    if not api_key:
        print("Please set FIRECRAWL_API_KEY env var")
        return

    app = FirecrawlApp(api_key=api_key)
    
    # URL to test
    url = "https://example.com"
    
    print("Available methods on app:", dir(app))

    print("Attempting extract (instead of scrape)...")
    try:
        # app.extract args: (urls: List[str], schema: Dict, ...)
        # It returns ExtractResponse
        
        result = app.extract(
            [url],
            schema=ProductDataSchema.model_json_schema()
        )
        print("Success Extract!")
        print(result)
    except Exception as e:
        print(f"Failed Extract: {e}")

    import inspect
    print("\n--- HELP: SCRAPE ---")
    try:
        print(inspect.signature(app.scrape))
        print(app.scrape.__doc__)
    except:
        pass
        
    print("\n--- HELP: EXTRACT ---")
    try:
        print(inspect.signature(app.extract))
        print(app.extract.__doc__)
    except:
        pass


if __name__ == "__main__":
    # Load env vars if needed or assume they are set in the shell
    # For now, I will just run it and expect the user to have the env var set or I load it from .env manually if needed
    # But since I am running in the user's environment via run_command, I need to make sure .env is loaded
    
    # Let's simple load .env
    from dotenv import load_dotenv
    load_dotenv()
    
    test_scrape()
