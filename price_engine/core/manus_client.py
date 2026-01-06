
import os
import logging
import json
import time
import requests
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
            You MUST return a JSON array of objects. Order MUST match the input list.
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

            IMPORTANT:
            - If no prices found on websites, market price fields must be null.
            - You MUST provide the full JSON array. Never return a summary or empty response.
            - If you cannot find any information for a product, return the object with null values but do not omit it.
            - Return RAW JSON only. No markdown. No conversational filler. No explanations.
            - **DELIVERY RULE**: The JSON array MUST be sent DIRECTLY as plain text in the chat response for automated parsing. 
            - **PROHIBITED**: ABSOLUTELY NO conversational chat or summaries. NEVER upload files unless the data is physically too large (>5000 chars), in which case you must use a .json file.
            """
            
            # 1. Create Task
            create_url = f"{self.BASE_URL}/tasks"
            headers = {
                "API_KEY": self.api_key,
                "Content-Type": "application/json"
            }
            
            payload = {
                "prompt": prompt,
                "agentProfile": "manus-1.6",
                "task_mode": "agent"
            }
            
            logger.info("Sending task to Manus Agent...")
            response = requests.post(create_url, headers=headers, json=payload)
            
            if response.status_code != 200:
                logger.error(f"Task creation failed: {response.text}")
                raise Exception(f"Task creation failed: {response.status_code} {response.text}")
                
            task_data = response.json()
            task_id = task_data.get('task_id') # Docs say task_id, check actual response if needed
            if not task_id:
                # Fallback check
                task_id = task_data.get('id')
                
            logger.info(f"Task created with ID: {task_id}")
            
            # 2. Poll for Completion
            result_json_str = self._poll_task(task_id, headers)
            if not result_json_str:
                return []
                
            # 3. Parse Result
            logger.info(f"Raw Manus response length: {len(result_json_str)}")
            
            # Robust JSON extraction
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
                    if not data:
                        logger.warning(f"Manus returned an empty JSON list. Original content length: {len(result_json_str)}")
                    return data
                elif isinstance(data, dict):
                    if 'products' in data and isinstance(data['products'], list):
                        return data['products']
                    return [data] # Wrap single product dict in a list
                else:
                    logger.warning(f"Unexpected JSON structure from Manus: {type(data)}")
                    logger.info(f"Raw content snippet (first 1000 chars): {result_json_str[:1000]}")
                    return []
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
                        content_blocks = message.get('content', [])
                        for block in content_blocks:
                            # Case 1: File Attachment
                            if block.get('type') == 'file':
                                 file_url = block.get('url')
                                 file_name = block.get('name', '').lower()
                                 logger.info(f"Found file output in message: {file_name} ({file_url})")
                                 
                                 try:
                                     f_resp = requests.get(file_url)
                                     if f_resp.status_code == 200:
                                         content = f_resp.text
                                         # Higher priority if it ends in .json
                                         priority = 2 if file_name.endswith('.json') else 1
                                         file_contents.append((priority, content))
                                         logger.info(f"Downloaded content from file {file_name} ({len(content)} chars, priority {priority})")
                                 except Exception as e:
                                     logger.error(f"Failed to download output file: {e}")

                            # Case 2: Output Text
                            elif block.get('type') == 'output_text':
                                text = block.get('text', "")
                                if text:
                                    text_parts.append(text)

                    # Logic: If we found files, pick the best one (highest priority, then largest)
                    if file_contents:
                        # Sort by priority desc, then length desc
                        file_contents.sort(key=lambda x: (x[0], len(x[1])), reverse=True)
                        for _, content in file_contents:
                            # Robust check: Just see if it has some JSON-like markers
                            # process_products will handle the actual extraction correctly
                            if '[' in content or '{' in content:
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
