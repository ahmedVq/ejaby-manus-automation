
"""
Pipeline Module
Orchestrates the entire product processing workflow using Manus Agent
"""
import logging
from typing import Dict, List
from pathlib import Path
import os
import time

from .supplier_detector import SupplierDetector
from .excel_reader import ExcelReader
from .vendor_lookup import VendorLookup
from .manus_client import ManusClient
from .export import ExcelExporter

logger = logging.getLogger(__name__)


class ProcessingPipeline:
    """Main pipeline orchestrating the entire workflow via Manus"""
    
    def __init__(
        self,
        vendor_automation_file: str,
        manus_api_key: str,
        output_dir: str = "outputs",
        # Keep old args for compatibility but ignore them if not needed or make optional
        firecrawl_api_key: str = "",
        openai_api_key: str = ""
    ):
        """
        Initialize processing pipeline.
        
        Args:
            vendor_automation_file: Path to Vendor Automation Excel
            manus_api_key: Manus API key
            output_dir: Directory to save output files
        """
        if not vendor_automation_file:
            raise ValueError("Vendor automation file is required")
        
        if not manus_api_key:
            # Fallback for old init signature if passed via positional args?
            # Ideally we fail if no key.
            # But specific views might be passing them.
            if os.environ.get("MANUS_API_KEY"):
                manus_api_key = os.environ.get("MANUS_API_KEY")
            else:
                 raise ValueError("Manus API key is required")
        
        # Initialize components
        self.vendor_lookup = VendorLookup(vendor_automation_file)
        self.manus_client = ManusClient(manus_api_key)
        self.output_dir = output_dir
        
        # Ensure output directory exists
        Path(output_dir).mkdir(parents=True, exist_ok=True)
        
        logger.info("Processing pipeline initialized (Manus Mode)")
    
    def process_supplier_file(
        self,
        uploaded_file_path: str,
        original_filename: str
    ) -> Dict:
        """
        Process a supplier Excel file end-to-end using Manus.
        """
        try:
            # STEP 1: Detect supplier name from filename
            logger.info(f"Step 1: Detecting supplier from filename: {original_filename}")
            supplier_name = SupplierDetector.extract_supplier_name(original_filename)
            logger.info(f"Detected supplier: {supplier_name}")
            
            # STEP 2: Validate supplier exists in vendor automation
            logger.info("Step 2: Validating supplier in vendor automation")
            vendor_config = self.vendor_lookup.get_vendor_config(supplier_name)
            
            if not vendor_config['source_websites']:
                return {
                    "success": False,
                    "error": f"No source websites configured for supplier: {supplier_name}",
                    "supplier_name": supplier_name
                }
            
            logger.info(f"Found {len(vendor_config['source_websites'])} websites to scrape")
            
            # STEP 3: Parse supplier Excel file (Needed for Export alignment)
            logger.info("Step 3: Parsing supplier Excel file")
            products = ExcelReader.parse_supplier_file(uploaded_file_path)
            
            if not products:
                return {
                    "success": False,
                    "error": "No products found in supplier file",
                    "supplier_name": supplier_name
                }
            
            logger.info(f"Parsed {len(products)} products (for verification)")
            
            # STEP 4: Process with Manus Agent (Direct Prompt)
            logger.info("Step 4: Sending products to Manus Agent (via prompt)")
            logger.info("=" * 70)
            
            start_time = time.time()
            
            # Parallel Batch Processing
            import concurrent.futures
            import math
            
            MAX_CONCURRENT_WORKERS = 10
            BATCH_SIZE = math.ceil(len(products) / MAX_CONCURRENT_WORKERS)
            if BATCH_SIZE < 1:
                BATCH_SIZE = 1
            
            batches = [products[i:i + BATCH_SIZE] for i in range(0, len(products), BATCH_SIZE)]
            total_batches = len(batches)
            
            logger.info(f"Splitting {len(products)} products into {total_batches} batches of ~{BATCH_SIZE} (Targeting {MAX_CONCURRENT_WORKERS} workers)")
            logger.info(f"Processing with {MAX_CONCURRENT_WORKERS} concurrent workers")
            
            enriched_products = []
            
            # Function to process a single batch (wrapper for connection to Manus)
            def process_batch(batch_idx, batch_data):
                try:
                    logger.info(f"Starting batch {batch_idx+1}/{total_batches}")
                    return self.manus_client.process_products(
                        products=batch_data,
                        websites=vendor_config['source_websites'],
                        vendor_config=vendor_config,
                        scraping_instructions=vendor_config['data_entry_comment']
                    )
                except Exception as e:
                    logger.error(f"Batch {batch_idx+1} failed: {e}")
                    return []

            # Execute in parallel
            with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_CONCURRENT_WORKERS) as executor:
                future_to_batch_idx = {
                    executor.submit(process_batch, i, batch): i 
                    for i, batch in enumerate(batches)
                }
                
                # We need results in order to match original file order?
                # Actually, the pipeline just needs a list of enriched products.
                # If we want to strictly preserve order input -> output, we should reassemble carefully.
                # The batches are created in order.
                
                results_by_index = {}
                
                for future in concurrent.futures.as_completed(future_to_batch_idx):
                    batch_idx = future_to_batch_idx[future]
                    try:
                        batch_result = future.result()
                        results_by_index[batch_idx] = batch_result
                        logger.info(f"Batch {batch_idx+1} completed with {len(batch_result)} items")
                    except Exception as exc:
                        logger.error(f"Batch {batch_idx+1} generated an exception: {exc}")
                        results_by_index[batch_idx] = []

            # Reassemble sequentially
            for i in range(total_batches):
                request_batch = batches[i]
                result_batch = results_by_index.get(i, [])
                
                # Alignment check
                if len(result_batch) != len(request_batch):
                    logger.warning(f"Batch {i+1} mismatch: sent {len(request_batch)}, got {len(result_batch)}")
                    # Pad
                    if len(result_batch) < len(request_batch):
                        result_batch.extend([{}] * (len(request_batch) - len(result_batch)))
                    else:
                        result_batch = result_batch[:len(request_batch)]
                        
                enriched_products.extend(result_batch)
            
            elapsed_time = time.time() - start_time
            logger.info(f"Manus processing complete in {elapsed_time:.1f}s")
            logger.info(f"Received {len(enriched_products)} results")
            
            # Validation: Ensure length matches
            if len(enriched_products) != len(products):
                logger.warning(f"Length mismatch: Sent {len(products)}, Received {len(enriched_products)}")
                # We can try to align or fill missing, or just truncate/pad
                if len(enriched_products) < len(products):
                    # Pad with empty dicts
                    logger.warning("Padding missing results with empty data")
                    enriched_products.extend([{} for _ in range(len(products) - len(enriched_products))])
                elif len(enriched_products) > len(products):
                    logger.warning("Truncating extra results")
                    enriched_products = enriched_products[:len(products)]
            
            # STEP 5: Generate output Excel
            logger.info("Step 5: Generating output Excel file")
            output_filename = f"enriched_manus_{supplier_name}_{Path(original_filename).stem}.xlsx"
            output_path = os.path.join(self.output_dir, output_filename)
            
            ExcelExporter.create_output_excel(
                original_products=products,
                enriched_data=enriched_products,
                output_path=output_path
            )
            
            # Apply formatting (optional)
            try:
                ExcelExporter.format_excel_columns(output_path)
            except:
                pass  # Formatting is optional
            
            logger.info(f"Pipeline complete! Output saved to: {output_path}")
            
            return {
                "success": True,
                "output_file": output_path,
                "supplier_name": supplier_name,
                "products_processed": len(products),
                "errors": []
            }
        
        except Exception as e:
            logger.error(f"Pipeline failed: {str(e)}", exc_info=True)
            return {
                "success": False,
                "error": str(e),
                "supplier_name": supplier_name if 'supplier_name' in locals() else "Unknown"
            }
    
    def get_pipeline_status(self) -> Dict:
        return {
            "vendor_lookup": "Ready" if self.vendor_lookup else "Not initialized",
            "manus_client": "Ready" if self.manus_client else "Not initialized",
            "output_directory": self.output_dir
        }
