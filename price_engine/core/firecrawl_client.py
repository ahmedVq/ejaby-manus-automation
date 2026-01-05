"""
Firecrawl API Client - High Performance Architecture
========================================================

PERFORMANCE STRATEGY:
- Stage 1: Agent for URL discovery ONLY (slow but necessary)
- Stage 2: Scrape API for data extraction (fast, parallel)
- Stage 3: OpenAI for matching/reasoning (handled in ai_refinement.py)

This separation reduces processing time from 30+ minutes to <5 minutes
"""
from firecrawl import FirecrawlApp
from firecrawl.v2.types import JsonFormat
from pydantic import BaseModel, Field
import logging
from typing import Dict, List, Optional
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

logger = logging.getLogger(__name__)


# ============================================================================
# PYDANTIC SCHEMAS
# ============================================================================

class ProductURLSchema(BaseModel):
    """Schema for URL discovery (Agent) - MINIMAL FIELDS FOR SPEED"""
    website: str = Field(description="Website name (e.g., amazon.ae, carrefour.com)")
    product_url: str = Field(description="Direct URL to the product page")
    product_title: Optional[str] = Field(None, description="Product title if easily visible")


class ProductDataSchema(BaseModel):
    """Schema for data extraction (Scrape API) - DETERMINISTIC FIELDS ONLY"""
    product_title: str = Field(description="Full product title or name")
    price_after: Optional[float] = Field(None, description="Current/final price (numeric value only)")
    price_before: Optional[float] = Field(None, description="Original price before discount (if shown)")
    stock_status: Optional[str] = Field(None, description="Stock availability (e.g., In Stock, Out of Stock)")
    pack_size: Optional[str] = Field(None, description="Package size or quantity (e.g., 500ml, 100 tablets)")
    description: Optional[str] = Field(None, description="Product description or details")


class FirecrawlClient:
    """
    High-Performance Firecrawl Client
    ==================================
    
    ARCHITECTURE:
    - discover_product_urls(): Uses Agent (slow) to find product URLs
    - scrape_product_page(): Uses Scrape API (fast) to extract data
    - scrape_multiple_pages(): Parallel scraping for speed
    
    TIMING EXPECTATIONS:
    - Agent (URL discovery): 30-60s per product (unavoidable)
    - Scrape (data extraction): 2-5s per URL (can be parallelized)
    """
    
    # Performance tuning
    MAX_WORKERS = 5  # Parallel scrape threads
    AGENT_TIMEOUT = 120  # seconds
    SCRAPE_TIMEOUT = 30  # seconds
    
    def __init__(self, api_key: str):
        """
        Initialize Firecrawl client.
        
        Args:
            api_key: Firecrawl API key
            
        Raises:
            ValueError: If API key is empty
        """
        if not api_key or not api_key.strip():
            raise ValueError("Firecrawl API key is required")
        
        self.api_key = api_key
        self.app = FirecrawlApp(api_key=api_key)
        logger.info("FirecrawlClient initialized with parallel processing support")
    
    # ========================================================================
    # NEW HIGH-PERFORMANCE METHODS
    # ========================================================================
    
    def discover_product_urls(
        self,
        product_name: str,
        websites: List[str],
        category: str = "",
        scraping_instructions: str = ""
    ) -> List[Dict[str, str]]:
        """
        **STAGE 1: URL DISCOVERY (AGENT - SLOW BUT NECESSARY)**
        
        Uses Firecrawl Agent to find product URLs on multiple websites.
        This is the ONLY place where Agent should be used.
        
        Args:
            product_name: Product name to search
            websites: List of website URLs to search
            category: Product category (helps narrow search)
            scraping_instructions: Vendor-specific instructions
            
        Returns:
            List of dicts with 'website' and 'product_url' keys:
            [
                {"website": "amazon.ae", "product_url": "https://...", "product_title": "..."},
                {"website": "carrefour.com", "product_url": "https://..."}
            ]
            
        Performance: ~30-60 seconds per product (unavoidable, but only called once)
        """
        start_time = time.time()
        logger.info(f"[STAGE 1] Discovering URLs for '{product_name}' across {len(websites)} websites")
        
        try:
            # Build prompt focused on URL discovery ONLY
            prompt = self._build_url_discovery_prompt(
                product_name, websites, category, scraping_instructions
            )
            
            # Use Agent to find product URLs
            result = self.app.agent(
                prompt=prompt,
                schema=ProductURLSchema
            )
            
            # Parse results
            discovered_urls = []
            
            if result and hasattr(result, 'success') and result.success:
                extracted = result.data if hasattr(result, 'data') else None
                
                if not extracted:
                    logger.warning(f"No URLs discovered for {product_name}")
                    return []
                
                # Handle list or single result
                items = extracted if isinstance(extracted, list) else [extracted]
                
                for item in items:
                    # Convert Pydantic to dict if needed
                    if hasattr(item, 'model_dump'):
                        item_dict = item.model_dump()
                    elif hasattr(item, 'dict'):
                        item_dict = item.dict()
                    else:
                        item_dict = item
                    
                    # Validate URL
                    if item_dict.get('product_url') and item_dict['product_url'].startswith('http'):
                        discovered_urls.append({
                            'website': item_dict.get('website', 'Unknown'),
                            'product_url': item_dict['product_url'],
                            'product_title': item_dict.get('product_title', '')
                        })
                        logger.info(f"  [OK] Found URL: {item_dict['product_url'][:60]}...")
                
                elapsed = time.time() - start_time
                logger.info(f"[STAGE 1] Discovered {len(discovered_urls)} URLs in {elapsed:.1f}s")
                return discovered_urls
            
            else:
                error_msg = getattr(result, 'error', 'Unknown error') if result else 'No response'
                logger.error(f"Agent failed for URL discovery: {error_msg}")
                return []
        
        except Exception as e:
            elapsed = time.time() - start_time
            logger.error(f"Error discovering URLs for '{product_name}' after {elapsed:.1f}s: {str(e)}", exc_info=True)
            return []
    
    def scrape_product_page(
        self,
        product_url: str,
        website_name: str = ""
    ) -> Optional[Dict]:
        """
        **STAGE 2: FAST SCRAPING (EXTRACT API)**
        
        Extracts product data from a known URL using Firecrawl Extract API.
        
        Args:
            product_url: Direct URL to product page
            website_name: Website identifier (for logging)
            
        Returns:
            Dict with extracted product data or None if failed
            
        Performance: Uses Firecrawl's extraction endpoint
        """
        start_time = time.time()
        
        try:
            # Use Extract API which supports structured data with schema
            # We wrap the single URL in a list
            result = self.app.extract(
                [product_url],
                schema=ProductDataSchema.model_json_schema()
            )
            
            # Check success and data
            if result and hasattr(result, 'success') and result.success:
                extracted_data = result.data
                
                # Check if data is a list (if extract returned list for multiple urls) or dict
                if isinstance(extracted_data, list):
                    extracted = extracted_data[0] if extracted_data else None
                else:
                    extracted = extracted_data

                if not extracted:
                     # Fallback check
                     extracted = getattr(result, 'json', None)
                
                if extracted and (extracted.get('product_title') or extracted.get('price_after')):
                    # Add metadata
                    if isinstance(extracted, dict):
                        extracted['_scraped_from_website'] = website_name or product_url
                        extracted['_source_url'] = product_url
                    
                    elapsed = time.time() - start_time
                    price_display = extracted.get('price_after', 'N/A') if isinstance(extracted, dict) else 'N/A'
                    title_display = extracted.get('product_title', 'N/A')[:40] if isinstance(extracted, dict) else 'N/A'
                    logger.info(f"  [OK] Extracted {website_name}: {title_display} - ${price_display} ({elapsed:.1f}s)")
                    
                    return extracted if isinstance(extracted, dict) else None
                else:
                    logger.warning(f"  [FAIL] No data extracted from {product_url}")
                    return None
            else:
                error_msg = getattr(result, 'error', 'Unknown error') if result else 'No response'
                logger.warning(f"  [FAIL] Extract failed for {website_name}: {error_msg}")
                return None
        
        except Exception as e:
            elapsed = time.time() - start_time
            logger.error(f"  [ERROR] Error extracting {product_url} after {elapsed:.1f}s: {str(e)}")
            return None
    
    def scrape_multiple_pages(
        self,
        url_list: List[Dict[str, str]]
    ) -> List[Dict]:
        """
        **STAGE 2: PARALLEL SCRAPING**
        
        Scrapes multiple product pages in parallel for maximum speed.
        
        Args:
            url_list: List of dicts with 'website' and 'product_url' keys
            
        Returns:
            List of extracted product data
            
        Performance: Scrapes N URLs in ~max(individual_times), not sum!
        Example: 5 URLs × 3s each = ~3s total (not 15s!)
        """
        if not url_list:
            return []
        
        start_time = time.time()
        logger.info(f"[STAGE 2] Scraping {len(url_list)} pages in parallel (max {self.MAX_WORKERS} workers)")
        
        results = []
        
        # Parallel execution using ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=self.MAX_WORKERS) as executor:
            # Submit all scraping tasks
            future_to_url = {
                executor.submit(
                    self.scrape_product_page,
                    item['product_url'],
                    item.get('website', '')
                ): item
                for item in url_list
            }
            
            # Collect results as they complete
            for future in as_completed(future_to_url):
                url_item = future_to_url[future]
                try:
                    result = future.result()
                    if result:
                        results.append(result)
                except Exception as e:
                    logger.error(f"  [ERROR] Parallel scrape failed for {url_item.get('website')}: {str(e)}")
        
        elapsed = time.time() - start_time
        logger.info(f"[STAGE 2] Completed {len(results)}/{len(url_list)} scrapes in {elapsed:.1f}s (avg {elapsed/len(url_list):.1f}s/page)")
        
        return results
    
    # ========================================================================
    # HELPER METHODS
    # ========================================================================
    
    @staticmethod
    def _build_url_discovery_prompt(
        product_name: str,
        websites: List[str],
        category: str,
        scraping_instructions: str
    ) -> str:
        """Build optimized prompt for URL discovery (Agent)"""
        website_list = ", ".join([
            w.replace('https://www.', '').replace('https://', '').replace('http://www.', '').replace('http://', '').split('/')[0]
            for w in websites
        ])
        
        prompt_parts = [
            f"Find the product page URL for '{product_name}' on these websites: {website_list}",
            "",
            "TASK: Return ONLY the direct product page URL for each website.",
            "DO NOT extract prices, descriptions, or other details.",
            "DO NOT search multiple products - find the BEST match only.",
            "",
            "For each website, return:",
            "- website: The website name",
            "- product_url: The direct URL to the product page",
            "- product_title: The product title (optional, if easily visible)",
            "",
            "If a product is not found on a website, skip that website.",
        ]
        
        if category:
            prompt_parts.insert(1, f"Product category: {category}")
        
        if scraping_instructions:
            prompt_parts.extend([
                "",
                "Additional instructions:",
                scraping_instructions
            ])
        
        return "\n".join(prompt_parts)
    
    # ========================================================================
    # DEPRECATED METHODS (KEPT FOR BACKWARDS COMPATIBILITY)
    # ========================================================================
    
    def scrape_product(
        self,
        website_url: str,
        product_name: str,
        category: str = "",
        scraping_instructions: str = ""
    ) -> Optional[Dict]:
        """
        Scrape product information using Firecrawl Agent to autonomously search.
        This method is kept for backwards compatibility but uses multi-website approach.
        
        Args:
            website_url: Target website URL
            product_name: Product name to search for
            category: Product category (helps narrow search)
            scraping_instructions: Additional scraping constraints/rules
            
        Returns:
            Dictionary with scraped product data or None if failed
        """
        # Call the multi-website method with a single website
        results = self.scrape_product_from_multiple_websites(
            product_name=product_name,
            websites=[website_url],
            category=category,
            scraping_instructions=scraping_instructions
        )
        
        return results[0] if results else None
    
    def scrape_product_from_multiple_websites(
        self,
        product_name: str,
        websites: List[str],
        category: str = "",
        scraping_instructions: str = ""
    ) -> List[Dict]:
        """
        Scrape product from multiple websites using Firecrawl Agent.
        Uses a single agent call to search all websites at once (more efficient).
        
        Args:
            product_name: Product name to search
            websites: List of website URLs
            category: Product category
            scraping_instructions: Scraping rules
            
        Returns:
            List of successfully scraped product data
        """
        try:
            # Build comprehensive prompt that includes all websites
            prompt = self._build_multi_website_agent_prompt(
                product_name, websites, category, scraping_instructions
            )
            
            logger.info(f"Using Firecrawl Agent to search for '{product_name}' across {len(websites)} websites")
            
            # Use Firecrawl SDK's agent method to search across all websites
            result = self.app.agent(
                prompt=prompt,
                schema=ProductDataSchema
                # Note: Don't specify urls parameter to let agent search freely
            )
            
            # Extract data from result
            if result and hasattr(result, 'success') and result.success:
                # Get the extracted data
                extracted = result.data if hasattr(result, 'data') else None
                
                if not extracted:
                    logger.warning(f"No data extracted for {product_name}")
                    return []
                
                # Handle both single result and list of results
                results_list = []
                
                # Check if extracted is a list (multiple results from different websites)
                if isinstance(extracted, list):
                    logger.info(f"Agent returned {len(extracted)} results for {product_name}")
                    for idx, item in enumerate(extracted):
                        # Convert Pydantic model to dict if needed
                        if hasattr(item, 'model_dump'):
                            item_dict = item.model_dump()
                        elif hasattr(item, 'dict'):
                            item_dict = item.dict()
                        else:
                            item_dict = item
                        
                        # Validate and add to results
                        if self._validate_scraped_data(item_dict):
                            # Try to identify which website this result came from
                            source_url = item_dict.get('source_url', '')
                            if source_url:
                                for website in websites:
                                    website_domain = website.replace('https://', '').replace('http://', '').replace('www.', '').split('/')[0]
                                    if website_domain in source_url:
                                        item_dict['_scraped_from_website'] = website
                                        break
                            logger.info(f"Valid result {idx+1}: {item_dict.get('product_title', 'N/A')} - {item_dict.get('price_after', 'N/A')}")
                            results_list.append(item_dict)
                else:
                    # Single result
                    # Convert Pydantic model to dict if needed
                    if hasattr(extracted, 'model_dump'):
                        extracted_dict = extracted.model_dump()
                    elif hasattr(extracted, 'dict'):
                        extracted_dict = extracted.dict()
                    else:
                        extracted_dict = extracted
                    
                    # Validate and add to results
                    if self._validate_scraped_data(extracted_dict):
                        results_list.append(extracted_dict)
                
                if results_list:
                    logger.info(f"Successfully extracted {len(results_list)} valid result(s) for {product_name}")
                    return results_list
                else:
                    logger.warning(f"No valid data found for {product_name}")
                    return []
            else:
                error_msg = getattr(result, 'error', 'Unknown error') if result else 'No response'
                logger.error(f"Firecrawl Agent failed for {product_name}: {error_msg}")
                return []
        
        except Exception as e:
            logger.error(f"Error with Agent for {product_name}: {str(e)}", exc_info=True)
            return []
    
    @staticmethod
    def _build_multi_website_agent_prompt(
        product_name: str,
        websites: List[str],
        category: str,
        scraping_instructions: str
    ) -> str:
        """
        Build a comprehensive prompt for Firecrawl Agent to search multiple websites.
        Based on the working pattern: explicit instructions + all websites listed upfront.
        
        Args:
            product_name: Product to search for
            websites: List of websites to search
            category: Product category
            scraping_instructions: Additional instructions from vendor automation
            
        Returns:
            Formatted prompt string
        """
        # Format website names for the prompt
        website_names = []
        for url in websites:
            # Extract clean name from URL (e.g., "amazon.ae" from "https://www.amazon.ae/")
            clean_name = url.replace('https://', '').replace('http://', '').replace('www.', '').split('/')[0]
            website_names.append(clean_name)
        
        # Build the main prompt similar to the working example
        prompt_parts = [
            f"Extract the price, stock status, and product details for '{product_name}' from {', '.join(website_names)}."
        ]
        
        if category:
            prompt_parts.append(f"Product category: {category}.")
        
        # Add specific extraction requirements
        prompt_parts.extend([
            "",
            "Extract the following information:",
            "- Product title (exact name as shown on the website)",
            "- Current price (price_after) - numeric value only, no currency symbols",
            "- Original price (price_before) if there's a discount or strikethrough price",
            "- Stock status (In Stock, Out of Stock, Limited Stock, etc.)",
            "- Pack size or quantity (e.g., '50ml', '2-pack', '100 tablets')",
            "- Product description if available",
            "- Direct URL to the product page",
            "",
            "Important guidelines:",
            "- Search each website and find the BEST matching product",
            "- Include all sellers (for example on Amazon, include all sellers, not just 'Sold by Amazon')",
            "- Extract the most competitive/lowest price available",
            "- If a field is not available on the website, return null for that field",
            "- Do NOT make up or hallucinate any values",
            "- Prices must be numeric values only (no currency symbols like AED, $, etc.)",
            "- The source_url should be the complete URL to the exact product page"
        ])
        
        # Add vendor-specific scraping instructions if provided
        if scraping_instructions and scraping_instructions.strip():
            prompt_parts.extend([
                "",
                "Additional vendor-specific instructions:",
                scraping_instructions
            ])
        
        return "\n".join(prompt_parts)
    
    @staticmethod
    def _build_agent_prompt(
        website_url: str,
        product_name: str,
        category: str,
        scraping_instructions: str
    ) -> str:
        """
        Build a prompt for single website (legacy method).
        Redirects to multi-website prompt for consistency.
        """
        return FirecrawlClient._build_multi_website_agent_prompt(
            product_name, [website_url], category, scraping_instructions
        )
    
    @staticmethod
    def _validate_scraped_data(data: Dict) -> bool:
        """
        Validate that scraped data has at least some useful information.
        
        Args:
            data: Scraped data dictionary
            
        Returns:
            True if valid (has at least product title OR price), False otherwise
        """
        # Accept data if it has either a product title or a valid price
        has_title = data.get('product_title') and data['product_title'].strip() != ''
        has_price = False
        
        try:
            price = float(data.get('price_after', 0))
            has_price = price > 0
        except (ValueError, TypeError):
            pass
        
        # Return True if we have at least a title OR a price
        return has_title or has_price
    