
import json
import logging

# Setup minimal logging to match the client
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def mock_extract_json(result_json_str):
    """
    Copy of the extraction logic from ManusClient.process_products for testing.
    """
    try:
        # Try to find the JSON list in the result string
        # We look for the FIRST '[' and LAST ']' to capture the array
        start_idx = result_json_str.find('[')
        end_idx = result_json_str.rfind(']')
        
        if start_idx != -1 and end_idx != -1 and end_idx > start_idx:
            clean_content = result_json_str[start_idx:end_idx+1]
        else:
            # If it's a single object instead of a list (fallback)
            start_obj = result_json_str.find('{')
            end_obj = result_json_str.rfind('}')
            if start_obj != -1 and end_obj != -1 and end_obj > start_obj:
                clean_content = result_json_str[start_obj:end_obj+1]
            else:
                # Fallback to simple cleanup
                clean_content = result_json_str.replace("```json", "").replace("```", "").strip()

        logger.info(f"Cleaned content length: {len(clean_content)}")
        data = json.loads(clean_content)
        
        if isinstance(data, list):
            return data
        elif isinstance(data, dict):
            if 'products' in data and isinstance(data['products'], list):
                return data['products']
            return [data] # Wrap single product dict in a list
        else:
            return []
    except Exception as e:
        logger.error(f"Failed to parse: {e}")
        return []

# Test cases
test_cases = [
    {
        "name": "Pure JSON List",
        "input": '[{"product_title": "Test"}]',
        "expected": 1
    },
    {
        "name": "Markdown Wrapped",
        "input": 'Here is the data:\n```json\n[{"product_title": "Test"}]\n```\nHope this helps!',
        "expected": 1
    },
    {
        "name": "Single Object with products key",
        "input": '{"products": [{"product_title": "Test 1"}]}',
        "expected": 1
    },
    {
        "name": "Single Object (wrapped in list)",
        "input": '{"product_title": "Single"}',
        "expected": 1
    },
    {
        "name": "Text + File-like Content",
        "input": 'Task completed. Output file generated.\n[{"product_title": "A"}, {"product_title": "B"}]',
        "expected": 2
    }
]

def run_tests():
    passed = 0
    for case in test_cases:
        print(f"Running test: {case['name']}")
        result = mock_extract_json(case['input'])
        if len(result) == case['expected']:
            print("  PASSED")
            passed += 1
        else:
            print(f"  FAILED: expected {case['expected']} items, got {len(result)}")
    
    print(f"\nSummary: {passed}/{len(test_cases)} tests passed.")

if __name__ == "__main__":
    run_tests()
