
import json
import logging
import re

# Setup minimal logging to match the client
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def mock_extract_json(result_json_str):
    """
    Copy of the extraction logic from ManusClient.process_products for testing.
    """
    try:
        # Strategy: Finding the actual result JSON by searching backwards
        def find_json_array(text):
            # 1. Try JSON code blocks first
            matches = list(re.finditer(r'```(?:json)?\s*(\[.*?\])\s*```', text, re.DOTALL))
            if matches:
                return matches[-1].group(1)
            
            # 2. Try searching for brackets from the end
            for i in range(len(text)):
                start_pos = text.rfind('[', 0, len(text) - i)
                if start_pos == -1:
                    break
                end_pos = text.rfind(']', start_pos)
                if end_pos != -1:
                    segment = text[start_pos:end_pos+1]
                    try:
                        candidate = json.loads(segment)
                        if isinstance(candidate, list) and len(candidate) > 0:
                            return segment
                    except:
                        continue
            return text
        
        clean_content = find_json_array(result_json_str)
        logger.info(f"Cleaned content length: {len(clean_content)}")
        data = json.loads(clean_content.strip())
        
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
    },
    {
        "name": "Echoed Prompt with Examples",
        "input": 'PROMPT: you must return a list like [{"title": "example"}]. \n\nRESULT: [{"product_title": "Real Data"}]',
        "expected": 1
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
