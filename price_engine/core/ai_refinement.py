"""
AI Refinement Module
Uses OpenAI to refine, match, compare, and enrich product data
"""
import json
import logging
from typing import Dict, List, Optional
from openai import OpenAI

logger = logging.getLogger(__name__)


class AIRefinement:
    """Refines and enriches product data using OpenAI"""
    
    def __init__(self, api_key: str):
        """
        Initialize AI refinement with OpenAI API key.
        
        Args:
            api_key: OpenAI API key
            
        Raises:
            ValueError: If API key is empty
        """
        if not api_key or not api_key.strip():
            raise ValueError("OpenAI API key is required")
        
        self.client = OpenAI(api_key=api_key)
        self.model = "gpt-4o-mini"  # Fast and cost-effective for structured tasks
    
    def refine_and_compare(
        self,
        supplier_product: Dict,
        scraped_results: List[Dict]
    ) -> Dict:
        """
        Refine scraped data and compare with supplier product.
        
        Args:
            supplier_product: Original supplier product data
            scraped_results: List of scraped product data from multiple websites
            
        Returns:
            Dictionary with refined and enriched product data
        """
        if not scraped_results:
            logger.warning("No scraped results to refine")
            return self._create_empty_enrichment(supplier_product)
        
        try:
            # Build prompt for OpenAI
            prompt = self._build_refinement_prompt(supplier_product, scraped_results)
            
            # Call OpenAI API
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You are a product data analyst. Your job is to:\n"
                            "1. Match scraped products with the supplier product\n"
                            "2. Reject mismatches\n"
                            "3. Normalize and compare prices\n"
                            "4. Enrich product data with factual information\n"
                            "5. NEVER invent batch numbers, expiry dates, or specific details\n"
                            "6. Return structured JSON output"
                        )
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                response_format={"type": "json_object"},
                temperature=0.3  # Lower temperature for more consistent results
            )
            
            # Parse response
            result_text = response.choices[0].message.content
            result = json.loads(result_text)
            
            logger.info("Successfully refined product data with AI")
            return result
        
        except Exception as e:
            logger.error(f"Error in AI refinement: {str(e)}")
            return self._create_empty_enrichment(supplier_product)
    
    @staticmethod
    def _build_refinement_prompt(
        supplier_product: Dict,
        scraped_results: List[Dict]
    ) -> str:
        """
        Build prompt for AI refinement.
        
        Args:
            supplier_product: Supplier product data
            scraped_results: Scraped market data
            
        Returns:
            Formatted prompt string
        """
        # Extract key supplier info
        supplier_name = supplier_product.get('_detected_product_name', 'Unknown')
        supplier_price = supplier_product.get('_detected_price', 'Not provided')
        
        prompt = f"""
Supplier Product:
- Name: {supplier_name}
- Supplier Price: {supplier_price}

Scraped Market Data ({len(scraped_results)} sources):
"""
        
        for idx, result in enumerate(scraped_results, 1):
            prompt += f"""
Source {idx}:
- Website: {result.get('_scraped_from_website', 'Unknown')}
- Product Title: {result.get('product_title', 'N/A')}
- Price After: {result.get('price_after', 'N/A')}
- Price Before: {result.get('price_before', 'N/A')}
- Stock Status: {result.get('stock_status', 'N/A')}
- Pack Size: {result.get('pack_size', 'N/A')}
- Description: {result.get('description', 'N/A')}
- Source URL: {result.get('source_url', 'N/A')}
"""
        
        prompt += """

Task:
1. Determine which scraped products actually match the supplier product (reject obvious mismatches)
2. From valid matches, find the lowest and highest market prices
3. Identify which websites have the lowest and highest prices
4. Create a neutral, factual product description (if none exists)
5. Classify the item type (e.g., medication, cosmetic, food, equipment, etc.)
6. Determine stock position based on availability

Return ONLY valid JSON with this structure:
{
    "product_title": "Best product title from matches",
    "description": "Neutral factual description (never invent specifics like batch numbers)",
    "price_before": 0.0 or null,
    "price_after": "Most common current price from supplier or market",
    "lowest_market_price": 0.0 or null,
    "highest_market_price": 0.0 or null,
    "lowest_price_websites": ["website1.com", "website2.com"] or [],
    "highest_price_websites": ["website1.com"] or [],
    "stock_position": "In Stock / Out of Stock / Limited / Unknown",
    "item_type": "Medication / Cosmetic / Food / Equipment / Other",
    "matched_results": 3,
    "notes": "Brief explanation of matching and comparison"
}

Rules:
- If no valid matches found, set lowest/highest prices to null
- Never invent data
- Be conservative in matching (reject if uncertain)
- Compare prices fairly (consider pack sizes if available)
- Stock position should reflect overall market availability
"""
        
        return prompt
    
    @staticmethod
    def _create_empty_enrichment(supplier_product: Dict) -> Dict:
        """
        Create empty enrichment when no data available.
        
        Args:
            supplier_product: Original supplier product
            
        Returns:
            Minimal enrichment dictionary
        """
        return {
            "product_title": supplier_product.get('_detected_product_name', 'Unknown'),
            "description": "No market data available",
            "price_before": None,
            "price_after": supplier_product.get('_detected_price'),
            "lowest_market_price": None,
            "highest_market_price": None,
            "lowest_price_websites": [],
            "highest_price_websites": [],
            "stock_position": "Unknown",
            "item_type": "Unknown",
            "matched_results": 0,
            "notes": "No scraped data available for comparison"
        }

