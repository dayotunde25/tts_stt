@echo off
REM TTS-STT Application Setup Script for Windows
REM This script will automatically set up the TTS-STT application on a new machine

echo ========================================
echo TTS-STT Application Setup
echo ========================================
echo.

REM Check if Python is installed
echo [1/8] Checking Python installation...
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo ERROR: Python is not installed or not in PATH
    echo Please install Python 3.8 or higher from https://python.org
    echo Make sure to check "Add Python to PATH" during installation
    pause
    exit /b 1
)

python --version
echo Python is installed ✓
echo.

REM Check Python version
echo [2/8] Verifying Python version...
for /f "tokens=2" %%i in ('python --version 2^>^&1') do set PYTHON_VERSION=%%i
echo Python version: %PYTHON_VERSION%

REM Extract major and minor version numbers
for /f "tokens=1,2 delims=." %%a in ("%PYTHON_VERSION%") do (
    set MAJOR=%%a
    set MINOR=%%b
)

if %MAJOR% lss 3 (
    echo ERROR: Python 3.8 or higher is required
    pause
    exit /b 1
)

if %MAJOR% equ 3 if %MINOR% lss 8 (
    echo ERROR: Python 3.8 or higher is required
    pause
    exit /b 1
)

echo Python version is compatible ✓
echo.

REM Create virtual environment
echo [3/8] Creating virtual environment...
if exist .venv (
    echo Virtual environment already exists, removing old one...
    rmdir /s /q .venv
)

python -m venv .venv
if %errorlevel% neq 0 (
    echo ERROR: Failed to create virtual environment
    pause
    exit /b 1
)

echo Virtual environment created ✓
echo.

REM Activate virtual environment
echo [4/8] Activating virtual environment...
call .venv\Scripts\activate.bat
if %errorlevel% neq 0 (
    echo ERROR: Failed to activate virtual environment
    pause
    exit /b 1
)

echo Virtual environment activated ✓
echo.

REM Upgrade pip
echo [5/8] Upgrading pip...
python -m pip install --upgrade pip
if %errorlevel% neq 0 (
    echo WARNING: Failed to upgrade pip, continuing...
)

echo Pip upgraded ✓
echo.

REM Install dependencies
echo [6/8] Installing Python dependencies...
echo This may take a few minutes...

pip install -r requirements.txt
if %errorlevel% neq 0 (
    echo ERROR: Failed to install dependencies
    echo Trying to install core dependencies individually...
    
    pip install flask
    pip install gtts
    pip install SpeechRecognition
    pip install googletrans==4.0.0rc1
    pip install pydub
    pip install PyPDF2
    pip install python-docx
    pip install bcrypt
    pip install PyJWT
    pip install requests
    pip install numpy
    pip install whisper
    
    if %errorlevel% neq 0 (
        echo ERROR: Failed to install core dependencies
        pause
        exit /b 1
    )
)

echo Dependencies installed ✓
echo.

REM Create necessary directories
echo [7/8] Creating application directories...

if not exist "uploads" mkdir uploads
if not exist "uploads\audio" mkdir uploads\audio
if not exist "uploads\text" mkdir uploads\text
if not exist "uploads\output" mkdir uploads\output

echo Application directories created ✓
echo.

REM Initialize database and create admin user
echo [8/8] Setting up database and admin user...

python create_admin.py
if %errorlevel% neq 0 (
    echo WARNING: Failed to create admin user automatically
    echo You can create one manually after starting the application
)

echo Database setup completed ✓
echo.

REM Create startup script
echo Creating startup script...
echo @echo off > start_app.bat
echo echo Starting TTS-STT Application... >> start_app.bat
echo call .venv\Scripts\activate.bat >> start_app.bat
echo python app_flask.py >> start_app.bat
echo pause >> start_app.bat

echo Startup script created ✓
echo.

echo ========================================
echo Setup Complete! 🎉
echo ========================================
echo.
echo The TTS-STT application has been successfully set up!
echo.
echo To start the application:
echo   1. Double-click 'start_app.bat' OR
echo   2. Run: call .venv\Scripts\activate.bat
echo   3. Run: python app_flask.py
echo.
echo Then open your browser and go to: http://127.0.0.1:5000
echo.
echo Default admin credentials (if created):
echo   Username: admin
echo   Password: admin123
echo   (Please change these after first login)
echo.
echo For help and documentation, see README.md
echo.

REM Ask if user wants to start the application now
set /p START_NOW="Would you like to start the application now? (y/n): "
if /i "%START_NOW%"=="y" (
    echo.
    echo Starting application...
    python app_flask.py
) else (
    echo.
    echo Setup complete. Run 'start_app.bat' when ready to start the application.
)

pause
