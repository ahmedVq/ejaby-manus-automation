# Price Engine - Market Price Analysis System

A Django-based web application that processes supplier Excel files, scrapes market prices using Firecrawl Agent API, refines results using OpenAI, and outputs enriched Excel files with market insights.

## 🎯 Features

- **Automatic Supplier Detection**: Extracts supplier name from uploaded file name
- **Dynamic Excel Parsing**: Handles varying Excel layouts and column structures
- **Market Price Scraping**: Uses Firecrawl Agent API to scrape multiple websites
- **AI-Powered Enrichment**: OpenAI refines, matches, and compares product data
- **Comprehensive Output**: Generates Excel with market insights (lowest/highest prices, websites, stock status)
- **Clean Web Interface**: Simple upload form with results display

## 🧱 Tech Stack

- **Python 3.14**
- **Django 6.0**
- **PostgreSQL** (for production)
- **Firecrawl Agent API** (scraping engine)
- **OpenAI API** (data refinement)
- **Pandas + openpyxl** (Excel processing)

## 📁 Project Structure

```
price_engine/
├── core/                      # Core processing modules
│   ├── excel_reader.py        # Supplier Excel parsing with dynamic column detection
│   ├── supplier_detector.py   # Supplier name extraction from filename
│   ├── vendor_lookup.py       # Vendor Automation Excel logic
│   ├── firecrawl_client.py    # Firecrawl Agent API client
│   ├── ai_refinement.py       # OpenAI comparison & enrichment
│   ├── pipeline.py            # Main orchestration pipeline
│   └── export.py              # Output Excel generation
├── web/                       # Web interface
│   ├── views.py               # Django views
│   ├── urls.py                # URL routing
│   └── templates/             # HTML templates
│       ├── upload.html        # Upload form
│       └── results.html       # Results page
└── ...
```

## 🚀 Setup Instructions

### 1. Install Dependencies

```bash
# Activate virtual environment
venv\Scripts\activate  # Windows
source venv/bin/activate  # macOS/Linux

# Install requirements
pip install -r requirements.txt
```

### 2. Configure API Keys

Create a `.env` file in the project root (copy from `.env.example`):

```env
FIRECRAWL_API_KEY=your_firecrawl_api_key_here
OPENAI_API_KEY=your_openai_api_key_here
VENDOR_AUTOMATION_FILE=vendor_automation.xlsx
```

### 3. Prepare Vendor Automation File

Create `vendor_automation.xlsx` in the project root with these columns:

- **Vendor Name**: Supplier name (must match filename)
- **Category**: Product category
- **Commission Type**: Commission structure
- **VAT Type**: VAT classification
- **Source Website**: Website URLs to scrape (comma-separated)
- **Data Entry Comment**: Scraping instructions/rules

### 4. Create Required Directories

```bash
mkdir logs
mkdir media
mkdir media\uploads
mkdir media\outputs
```

### 5. Run Database Migrations

```bash
python manage.py migrate
```

### 6. Start Development Server

```bash
python manage.py runserver
```

Visit: http://127.0.0.1:8000/

## 📊 Usage Flow

1. **Upload Supplier Excel**: Client uploads supplier price list
2. **Supplier Detection**: System extracts supplier name from filename
   - Example: `truebell list before 17th.xlsx` → supplier = "truebell"
3. **Vendor Lookup**: Matches supplier with Vendor Automation Excel
4. **Excel Parsing**: Dynamically detects product columns
5. **Market Scraping**: Firecrawl Agent scrapes configured websites
6. **AI Refinement**: OpenAI matches, compares, and enriches data
7. **Output Generation**: Creates enriched Excel with:
   - Original supplier data
   - Product title & description
   - Price before/after
   - Lowest & highest market prices
   - Websites where found
   - Stock position & item type
8. **Download**: Client downloads enriched Excel

## 📝 Input File Requirements

### Supplier Excel File
- Any layout supported
- Must contain product names (column detection is automatic)
- Prices and descriptions are optional
- File name should start with supplier name

### Vendor Automation Excel
- Fixed format with required columns
- One row per supplier
- Source Website can have multiple URLs (comma-separated)

## 🔥 Firecrawl Agent Integration

The system uses Firecrawl Agent API with structured extraction:

- Searches websites for product matches
- Returns JSON with: title, prices, stock, pack size, description, URL
- Never hallucinates - returns null for missing fields
- Respects data entry comments for scraping rules

## 🧠 OpenAI Refinement

OpenAI (gpt-4o-mini) performs:

- Product matching across multiple sources
- Rejection of obvious mismatches
- Price normalization and comparison
- Neutral, factual description generation
- Item type classification
- Stock position analysis

**Important**: AI never invents batch numbers, expiry dates, or specific details.

## ⚙️ Configuration Options

### Django Settings (`core/settings.py`)

- `FIRECRAWL_API_KEY`: Firecrawl API key
- `OPENAI_API_KEY`: OpenAI API key
- `VENDOR_AUTOMATION_FILE`: Path to vendor automation Excel
- `MEDIA_ROOT`: Directory for uploads and outputs
- `LOGGING`: Logging configuration

### Environment Variables

Set via `.env` file or system environment:

```bash
export FIRECRAWL_API_KEY="your_key"
export OPENAI_API_KEY="your_key"
export MANUS_API_KEY="your-key"
export VENDOR_AUTOMATION_FILE="path/to/vendor_automation.xlsx"
```

## 🐛 Error Handling

- **Graceful per-row failures**: Individual product errors don't stop batch
- **Detailed logging**: All operations logged to `logs/price_engine.log`
- **User-friendly messages**: Clear error messages in web interface
- **Validation at every step**: File type, supplier existence, column detection

## 📦 Output Excel Columns

The enriched Excel includes:

- **Original Columns**: All supplier data preserved
- **PRODUCT_TITLE**: Refined product title
- **description**: Enriched product description
- **price_before**: Original price (if discount exists)
- **price_after**: Current price
- **Lowest Market Price**: Lowest found across sources
- **Highest Market Price**: Highest found across sources
- **Lowest Price Website(s)**: Where lowest price was found
- **Highest Price Website(s)**: Where highest price was found
- **Stock position**: In Stock / Out of Stock / Limited / Unknown
- **item type**: Medication / Cosmetic / Food / Equipment / Other

## 🔒 Security Notes

- CSRF protection disabled for upload endpoint (demo purposes)
- In production: Enable CSRF, add authentication, use HTTPS
- API keys should be in environment variables, not in code
- Input validation on file types and sizes

## 🚀 Production Deployment

For production deployment:

1. Set `DEBUG = False` in settings.py
2. Configure PostgreSQL database
3. Set proper `ALLOWED_HOSTS`
4. Use environment variables for sensitive data
5. Configure static files serving
6. Set up proper logging
7. Use HTTPS
8. Add authentication if needed

## 📄 License

This project is proprietary software.

## 🤝 Support

For issues or questions, contact the development team.

