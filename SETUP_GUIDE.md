# Price Engine - Quick Setup Guide

## 📋 Prerequisites

- Python 3.14 installed ✅ (already done)
- Django 6.0 installed ✅ (already done)
- Virtual environment activated ✅ (already done)

## 🚀 Quick Start (5 steps)

### Step 1: Install Additional Dependencies

```bash
pip install -r requirements.txt
```

This will install:
- PostgreSQL adapter (psycopg2-binary)
- Excel processing (pandas, openpyxl, xlrd)
- Firecrawl client (requests)
- OpenAI API (openai)
- Environment management (python-dotenv)

### Step 2: Create Configuration File

Create a file named `.env` in the project root:

```env
FIRECRAWL_API_KEY=your_actual_firecrawl_api_key
OPENAI_API_KEY=your_actual_openai_api_key
VENDOR_AUTOMATION_FILE=vendor_automation.xlsx
```

**Important**: Replace with your actual API keys!

### Step 3: Create Vendor Automation Excel

Create `vendor_automation.xlsx` in the project root with these columns:

| Vendor Name | Category | Commission Type | VAT Type | Source Website | Data Entry Comment |
|-------------|----------|-----------------|----------|----------------|-------------------|
| truebell | Medical Supplies | Fixed | Standard | https://example.com | Check pack sizes |
| supplier2 | Cosmetics | Percentage | Zero-rated | https://site1.com, https://site2.com | Focus on descriptions |

**Column Descriptions**:
- **Vendor Name**: Must match the supplier name in uploaded filename (lowercase)
- **Category**: Product category for better scraping
- **Commission Type**: Your commission structure
- **VAT Type**: VAT classification
- **Source Website**: Comma-separated list of URLs to scrape
- **Data Entry Comment**: Instructions for Firecrawl scraping

### Step 4: Create Required Directories

```bash
mkdir logs
mkdir media
mkdir media\uploads
mkdir media\outputs
```

Or on Linux/Mac:
```bash
mkdir -p logs media/uploads media/outputs
```

### Step 5: Run the Application

```bash
# Run migrations (creates database)
python manage.py migrate

# Start development server
python manage.py runserver
```

Open your browser to: **http://127.0.0.1:8000/**

## 🎯 Testing the Application

### Test File Naming Convention

Your uploaded Excel file should be named like:
- `truebell_products.xlsx` → Detects supplier: "truebell"
- `ABC Company list.xlsx` → Detects supplier: "abc"
- `supplier_name_anything.xlsx` → Detects supplier: "supplier"

**Important**: The supplier name extracted must match a "Vendor Name" in your `vendor_automation.xlsx`

### Sample Supplier Excel Structure

Your supplier Excel can have any layout, but should include:
- A column with product names (will be auto-detected)
- Optionally: price column, description column
- All other columns are preserved in output

Example:

| Product Name | Our Price | Notes |
|--------------|-----------|-------|
| Paracetamol 500mg | 10.50 | Box of 100 |
| Vitamin C 1000mg | 25.00 | Bottle |

## 🔧 Troubleshooting

### Problem: "Supplier not found"
**Solution**: Make sure the supplier name in filename matches vendor_automation.xlsx

### Problem: "Could not detect product column"
**Solution**: Ensure your Excel has a column with text like "Product Name", "Item", "Name", etc.

### Problem: "Firecrawl API error"
**Solution**: Check your FIRECRAWL_API_KEY in .env file

### Problem: "OpenAI API error"
**Solution**: Check your OPENAI_API_KEY in .env file

### Problem: "File not found: vendor_automation.xlsx"
**Solution**: Create vendor_automation.xlsx in project root

## 📊 Understanding the Output

The system will generate an enriched Excel file with these NEW columns:

- **PRODUCT_TITLE**: Best matching product title from market
- **description**: AI-generated neutral description
- **price_before**: Original price (if discount found)
- **price_after**: Current price
- **Lowest Market Price**: Cheapest price found
- **Highest Market Price**: Most expensive price found
- **Lowest Price Website(s)**: Where cheapest was found
- **Highest Price Website(s)**: Where most expensive was found
- **Stock position**: Availability status
- **item type**: Product classification

## 🎨 Customization

### Change OpenAI Model

Edit `price_engine/core/ai_refinement.py`:

```python
self.model = "gpt-4o"  # Use more powerful model
```

### Adjust Timeout for Scraping

Edit `price_engine/core/firecrawl_client.py`:

```python
timeout=120  # Increase to 2 minutes
```

### Change Output Directory

Edit `core/settings.py`:

```python
MEDIA_ROOT = BASE_DIR / "custom_output_folder"
```

## 🚀 Ready for Production?

For production deployment, you need to:

1. **Set DEBUG = False** in settings.py
2. **Configure PostgreSQL**:
   ```python
   DATABASES = {
       'default': {
           'ENGINE': 'django.db.backends.postgresql',
           'NAME': 'price_engine_db',
           'USER': 'your_user',
           'PASSWORD': 'your_password',
           'HOST': 'localhost',
           'PORT': '5432',
       }
   }
   ```
3. **Set ALLOWED_HOSTS**:
   ```python
   ALLOWED_HOSTS = ['yourdomain.com', 'www.yourdomain.com']
   ```
4. **Collect static files**:
   ```bash
   python manage.py collectstatic
   ```
5. **Use a proper WSGI server** (Gunicorn, uWSGI)
6. **Set up HTTPS** with SSL certificate

## 📞 Need Help?

Check the logs at `logs/price_engine.log` for detailed error information.

## ✅ Success Checklist

- [ ] Dependencies installed (`pip install -r requirements.txt`)
- [ ] `.env` file created with API keys
- [ ] `vendor_automation.xlsx` created with at least one supplier
- [ ] Directories created (logs, media/uploads, media/outputs)
- [ ] Database migrated (`python manage.py migrate`)
- [ ] Server running (`python manage.py runserver`)
- [ ] Browser opened to http://127.0.0.1:8000/
- [ ] Test file uploaded successfully

You're all set! 🎉

