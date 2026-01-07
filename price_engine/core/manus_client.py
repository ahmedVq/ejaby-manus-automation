
import os
import logging
import json
import time
import requests
import re
from typing import Dict, List, Optional
from pathlib import Path

logger = logging.getLogger(__name__)

class ManusClient:
    """
    Client for interacting with Manus Agent API (Native V1).
    """
    
    BASE_URL = "https://api.manus.ai/v1"
    
    def __init__(self, api_key: str):
        """
        Initialize Manus Client.
        
        Args:
            api_key: Manus API Key
        """
        if not api_key:
            raise ValueError("Manus API key is required")
            
        self.api_key = api_key
        logger.info("ManusClient initialized (Native API mode)")

    def process_products(
        self,
        products: List[Dict],
        websites: List[str],
        vendor_config: Optional[Dict] = None,
        scraping_instructions: str = ""
    ) -> List[Dict]:
        """
        Sends product list to Manus Agent via /v1/tasks and polls for completion.
        
        Args:
            products: List of product dictionaries
            websites: List of websites to scrape
            scraping_instructions: Additional rules
            
        Returns:
            List of dictionaries containing processed product data
        """
        try:
            logger.info(f"Preparing {len(products)} products for Manus Agent")
            
            # Format procuts into text
            products_text = ""
            for i, p in enumerate(products, 1):
                name = p.get('_detected_product_name', 'Unknown')
                context = {k: v for k, v in p.items() if not k.startswith('_')}
                products_text += f"Product {i}: {name}\nDetails: {context}\n---\n"

            # Build Prompt
            website_list_str = "\\n".join([f"- {w}" for w in websites])
            
            # VAT/Commission Context
            vat_val = 0.05 if vendor_config and vendor_config.get('vat_type') == 'Standard' else 0.0
            commission = vendor_config.get('commission_type', '0') if vendor_config else '0'
            
            prompt = f"""
            You are an expert market analyst for e-commerce. You have a list of products that need precise price checking and enrichment.

            CONTEXT:
            - Websites to check: {website_list_str}
            - Vendor VAT Config: {vendor_config.get('vat_type') if vendor_config else 'Unknown'} (Standard = 5%)
            - Vendor Commission: {commission}
            - Additional Rules: {scraping_instructions}

            PRODUCT LIST:
            {products_text}

            TASK (For EACH product independently):
            1. UNDERSTAND: Review title, description, and attributes (brand, size, color, material, category).
            2. CALCULATE FINAL PRICE: 
               - Each product in the list has an 'Original Price' (from the Details).
               - Add 5% VAT if the Vendor VAT Config is 'Standard'.
               - Add commission if specified in the context or 'Additional Rules'.
               - Account for price per kilo/piece vs package size as per product details.
               - Store this as 'price_after'.
            3. REFINE DESCRIPTION: Enhance the description to highlight features and USPs using persuasive, keyword-rich language. If missing, generate a factual one.
            4. FORMAT TITLE: Set 'product_title' exactly as: "weight, name, Country of origin" (e.g., "500g, Salmon Fillet, Norway").
            5. BRAND: Extract brand to 'brand'. Leave null if unknown.
            6. SUBCATEGORY: Suggest a precise subcategory based on the product type.
            7. CO2 OFFSET: Estimate the expected CO2 offset (numeric).
            8. MARKET HIGHEST: Find the absolute HIGHEST price among ALL websites. Store as 'price_before'.
            9. MARKET LOWEST: Find the absolute LOWEST price among ALL websites. Store as 'lowest_market_price'.
            10. STOCK: Use stock from websites if available, otherwise default to 10000. Store as 'stock_position' (number).
            11. EXPIRY: Extract expiry date if available, otherwise leave 'expiry_date' as null.
            12. SITE PRICES: Return a dictionary 'site_prices' mapping website_name to found price.

            OUTPUT FORMAT:
            you must return a JSON array of objects. Order MUST match the input list do not generate a file respond only with json.
            Each object MUST contain:
            - product_title (formatted "weight, name, Country of origin")
            - brand
            - subcategory
            - description
            - price_before (Market Highest)
            - price_after (My Calculated Price with VAT/Commission)
            - lowest_market_price (Market Lowest)
            - co2_offset (number)
            - stock_position (number)
            - expiry_date (string or null)
            - item_type ("Match" or "Similar")
            - site_prices (object: website -> price or null)

            ABSOLUTE RULE:
            - If you cannot find a product, return an object with "status": "not_found"
            - NEVER omit products
            - NEVER upload files
            - NEVER say "JSON delivered below" unless JSON is present
            - Output ONLY a JSON array, no text
            
            IMPORTANT:
            - If no prices found on websites, market price fields must be null.
            - You MUST provide the full JSON array. Never return a summary or empty response.
            - If you cannot find any information for a product, return the object with null values but do not omit it.
            - Return RAW JSON only. No markdown. No conversational filler. No explanations.
            - **DELIVERY RULE**: The JSON array MUST be sent DIRECTLY as plain text in the chat response for automated parsing. 
            - **CRITICAL**:
              - DO NOT upload files.
              - DO NOT use products.json or any file output.
              - You MUST return the JSON array directly in the chat output_text.
              - File uploads will be treated as a failure.

            FINAL STEP (MANDATORY):
            After generating the JSON array, IMMEDIATELY repeat it verbatim as plain text. Do not reference files. Do not say anything else.
            """
            
            # 1. Create Task & Poll with Retry Loop
            create_url = f"{self.BASE_URL}/tasks"
            headers = {
                "API_KEY": self.api_key,
                "Content-Type": "application/json"
            }
            result_json_str = None
            for attempt in range(2):
                logger.info(f"Manus attempt {attempt+1}/2...")
                
                payload = {
                    "prompt": prompt,
                    "agentProfile": "manus-1.6",
                    "task_mode": "agent"
                }
                
                response = requests.post(create_url, headers=headers, json=payload)
                
                if response.status_code != 200:
                    logger.error(f"Task creation failed: {response.text}")
                    # On first attempt failure of the API itself, we can try one more time
                    if attempt == 0:
                        time.sleep(2)
                        continue
                    raise Exception(f"Task creation failed: {response.status_code} {response.text}")
                    
                task_data = response.json()
                task_id = task_data.get('task_id') or task_data.get('id')
                if not task_id:
                    logger.error(f"No task_id in response: {task_data}")
                    if attempt == 0: continue
                    raise Exception("Failed to get task_id from Manus")
                    
                logger.info(f"Task created: {task_id}. Polling...")
                
                # Poll for result
                result_json_str = self._poll_task(task_id, headers)
                
                # Check for success (presence of JSON markers)
                if result_json_str and '[' in result_json_str:
                    break
                
                logger.warning(f"Empty or non-JSON Manus output on attempt {attempt+1}. Retrying...")
                prompt += "\n\nFINAL INSTRUCTION: YOU MUST OUTPUT THE JSON ARRAY NOW."
                time.sleep(2)

            # Hard failure if still no output
            if not result_json_str or result_json_str.strip() == "":
                raise RuntimeError(
                    "Manus task completed but returned NO JSON output. "
                    "This is a known Manus agent completion bug."
                )
                
            # 3. Parse Result
            logger.info(f"Raw Manus response length: {len(result_json_str)}")
            
            # Robust JSON extraction
            try:
                # Strategy: Finding the actual result JSON by searching backwards
                # This handles cases where the prompt is echoed or multiple JSON-like blocks exist.
                # We start from the end of the text and look for the LAST valid JSON array.
                def find_json_array(text):
                    # 1. Try JSON code blocks first (often the most reliable)
                    matches = list(re.finditer(r'```(?:json)?\s*(\[.*?\])\s*```', text, re.DOTALL))
                    if matches:
                        return matches[-1].group(1)
                    
                    # 2. Try searching for brackets from the end
                    for i in range(len(text)):
                        # Find potential start of an array from the right
                        start_pos = text.rfind('[', 0, len(text) - i)
                        if start_pos == -1:
                            break
                        
                        # Find the furthest matching end bracket
                        end_pos = text.rfind(']', start_pos)
                        if end_pos != -1:
                            segment = text[start_pos:end_pos+1]
                            try:
                                candidate = json.loads(segment)
                                if isinstance(candidate, list) and len(candidate) > 0:
                                    return segment
                            except:
                                continue
                                
                    # 3. Last resort: just try to find ANY brackets
                    s_idx = text.find('[')
                    e_idx = text.rfind(']')
                    if s_idx != -1 and e_idx != -1 and e_idx > s_idx:
                        return text[s_idx:e_idx+1]
                    return text
                
                clean_content = find_json_array(result_json_str)

                logger.info(f"Cleaned content length: {len(clean_content)}")
                data = json.loads(clean_content.strip())
                
                final_products = []
                if isinstance(data, list):
                    final_products = data
                elif isinstance(data, dict):
                    if 'products' in data and isinstance(data['products'], list):
                        final_products = data['products']
                    else:
                        final_products = [data] # Wrap single product dict in a list
                else:
                    logger.warning("Unexpected JSON structure from Manus")
                    logger.info(f"Parsed data: {data}")
                    return []
                    
                # Schema Validation
                REQUIRED_KEYS = {"product_title", "price_after", "site_prices"}
                valid_products = []
                for p in final_products:
                    if isinstance(p, dict) and REQUIRED_KEYS.issubset(p.keys()):
                        valid_products.append(p)
                    else:
                        logger.warning(f"Skipping invalid product object: missing keys {REQUIRED_KEYS - p.keys() if isinstance(p, dict) else 'Not a dict'}")
                
                if not valid_products and products:
                     raise RuntimeError("Manus returned 0 valid items for non-empty batch")
                     
                return valid_products

            except json.JSONDecodeError as e:
                logger.error(f"Failed to parse JSON response from Manus: {str(e)}")
                # Log a snippet of the content that failed to parse
                logger.error(f"Raw content snippet (first 200 chars): {result_json_str[:200]}")
                logger.error(f"Raw content snippet (last 200 chars): {result_json_str[-200:]}")
                return []
                
        except Exception as e:
            logger.error(f"Manus processing failed: {str(e)}")
            import traceback
            logger.error(traceback.format_exc())
            return []

    def _poll_task(self, task_id: str, headers: Dict, max_retries: int = 600, interval: int = 5) -> Optional[str]:
        """
        Polls the task status until completion or timeout.
        Max wait = 600 * 5 = 3000 seconds (50 minutes).
        """
        poll_url = f"{self.BASE_URL}/tasks/{task_id}"
        
        for i in range(max_retries):
            try:
                response = requests.get(poll_url, headers=headers)
                if response.status_code != 200:
                    logger.warning(f"Poll failed ({response.status_code}), retrying...")
                    time.sleep(interval)
                    continue
                    
                task_status = response.json()
                status = task_status.get('status')
                
                logger.info(f"Task Status: {status} (Attempt {i+1}/{max_retries})")
                
                if status == 'completed':
                    # Extract last output
                    output_list = task_status.get('output', [])
                    if not output_list:
                         logger.warning("Task completed but returned no output list.")
                         return None
                         
                    # Manus often sends multiple messages. We scan ALL of them.
                    # We prioritize file outputs found in any message.
                    
                    text_parts = []
                    file_contents = [] # Store tuple of (priority, content)

                    for message in output_list:
                        # CRITICAL: Only process messages from the assistant
                        # This prevents the echoed prompt (user/system role) from being parsed
                        if message.get('role') != 'assistant':
                            continue
                            
                        content_blocks = message.get('content', [])
                        for block in content_blocks:
                            # Case 1: File Attachment
                            if block.get('type') == 'file':
                                 file_url = block.get('url')
                                 file_name = block.get('name', '').lower()
                                 logger.info(f"Found file output in message: {file_name} ({file_url})")
                                 
                                 try:
                                     # Enhanced file download with timeout and validation
                                     f_resp = requests.get(file_url, timeout=10)
                                     if f_resp.status_code != 200 or len(f_resp.text.strip()) < 10:
                                         raise ValueError("Invalid or empty file content")
                                         
                                     content = f_resp.text
                                     # Higher priority if it ends in .json
                                     priority = 2 if file_name.endswith('.json') else 1
                                     file_contents.append((priority, content))
                                     logger.info(f"Downloaded content from file {file_name} ({len(content)} chars, priority {priority})")
                                 except Exception as e:
                                     logger.warning(f"File output inaccessible. Retrying task: {e}")
                                     # Returning None here triggers the retry loop in process_products
                                     return None

                            # Case 2: Output Text
                            elif block.get('type') == 'output_text':
                                 text = block.get('text', "")
                                 if text:
                                     text_parts.append(text)

                    # CRITICAL: Detect file-only completion and force retry
                    if file_contents and not text_parts:
                         logger.warning("Manus returned output ONLY as a file. Retrying with text-only enforcement.")
                         return None # Triggers retry in process_products
                    
                    # Logic: If we found files (and some text, or we're allowing them as fallback)
                    if file_contents:
                        # Sort by priority desc, then length desc
                        file_contents.sort(key=lambda x: (x[0], len(x[1])), reverse=True)
                        for _, content in file_contents:
                            stripped_f = content.strip()
                            if (stripped_f.startswith('[') and stripped_f.endswith(']')) or \
                               (stripped_f.startswith('{') and stripped_f.endswith('}')):
                                return content
                        
                        logger.warning("Downloaded files did not look like JSON, falling back to text blocks")
                    
                    # Combine all text parts from all messages
                    final_text = "\n".join(text_parts)
                    return final_text
                    
                elif status == 'failed':
                    error = task_status.get('error', 'Unknown error')
                    logger.error(f"Task failed: {error}")
                    return None
                    
                # If pending or running, wait
                time.sleep(interval)
                
            except Exception as e:
                logger.error(f"Polling error: {str(e)}")
                time.sleep(interval)
                
        logger.error("Task timed out after polling")
        return None
