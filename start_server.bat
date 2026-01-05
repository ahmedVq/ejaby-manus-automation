@echo off
echo ======================================
echo   Price Engine - Starting Server
echo ======================================
echo.

echo Activating virtual environment...
call venv\Scripts\activate

echo.
echo Starting Django development server...
echo.
echo Access the application at: http://127.0.0.1:8000/
echo Press Ctrl+C to stop the server
echo.

python manage.py runserver

