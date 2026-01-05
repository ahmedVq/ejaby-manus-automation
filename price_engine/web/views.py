"""
Django Views for Price Engine Web Interface
"""
from django.shortcuts import render
from django.http import HttpResponse, FileResponse
from django.conf import settings
from django.views.decorators.csrf import csrf_exempt
import os
import logging

from price_engine.core.pipeline import ProcessingPipeline

logger = logging.getLogger(__name__)


def index(request):
    """
    Home page with upload form.
    """
    return render(request, 'upload.html')


@csrf_exempt
def upload_and_process(request):
    """
    Handle file upload and process supplier Excel.
    """
    if request.method != 'POST':
        return HttpResponse("Method not allowed", status=405)
    
    # Check if file was uploaded
    if 'supplier_file' not in request.FILES:
        return render(request, 'upload.html', {
            'error': 'No file uploaded. Please select an Excel file.'
        })
    
    uploaded_file = request.FILES['supplier_file']
    
    # Validate file type
    if not uploaded_file.name.endswith(('.xlsx', '.xls')):
        return render(request, 'upload.html', {
            'error': 'Invalid file type. Please upload an Excel file (.xlsx or .xls)'
        })
    
    try:
        # Save uploaded file temporarily
        upload_dir = os.path.join(settings.MEDIA_ROOT, 'uploads')
        os.makedirs(upload_dir, exist_ok=True)
        
        temp_file_path = os.path.join(upload_dir, uploaded_file.name)
        
        with open(temp_file_path, 'wb+') as destination:
            for chunk in uploaded_file.chunks():
                destination.write(chunk)
        
        logger.info(f"File uploaded: {uploaded_file.name}")
        
        # Initialize pipeline
        # Initialize pipeline
        # Note: getattr used because MANUS_API_KEY might not be in settings yet if not updated
        # But we should update settings.py too.
        manus_key = getattr(settings, 'MANUS_API_KEY', os.environ.get('MANUS_API_KEY', ''))
        
        pipeline = ProcessingPipeline(
            vendor_automation_file=settings.VENDOR_AUTOMATION_FILE,
            manus_api_key=manus_key,
            output_dir=os.path.join(settings.MEDIA_ROOT, 'outputs')
        )
        
        # Process the file
        logger.info("Starting processing pipeline...")
        result = pipeline.process_supplier_file(
            uploaded_file_path=temp_file_path,
            original_filename=uploaded_file.name
        )
        
        # Clean up temp file
        if os.path.exists(temp_file_path):
            os.remove(temp_file_path)
        
        if result['success']:
            # Get relative path for download
            output_file = result['output_file']
            filename = os.path.basename(output_file)
            
            return render(request, 'results.html', {
                'success': True,
                'supplier_name': result['supplier_name'],
                'products_processed': result['products_processed'],
                'output_filename': filename,
                'download_url': f'/download/{filename}',
                'errors': result.get('errors', [])
            })
        else:
            return render(request, 'upload.html', {
                'error': f"Processing failed: {result.get('error', 'Unknown error')}"
            })
    
    except Exception as e:
        logger.error(f"Error processing file: {str(e)}", exc_info=True)
        return render(request, 'upload.html', {
            'error': f"An error occurred: {str(e)}"
        })


def download_file(request, filename):
    """
    Download processed Excel file.
    """
    file_path = os.path.join(settings.MEDIA_ROOT, 'outputs', filename)
    
    if not os.path.exists(file_path):
        return HttpResponse("File not found", status=404)
    
    try:
        response = FileResponse(
            open(file_path, 'rb'),
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )
        response['Content-Disposition'] = f'attachment; filename="{filename}"'
        return response
    except Exception as e:
        logger.error(f"Error downloading file: {str(e)}")
        return HttpResponse("Error downloading file", status=500)

