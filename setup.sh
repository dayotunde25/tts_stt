#!/bin/bash

# TTS-STT Application Setup Script for Linux/macOS
# This script will automatically set up the TTS-STT application on a new machine

set -e  # Exit on any error

echo "========================================"
echo "TTS-STT Application Setup"
echo "========================================"
echo

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Function to print colored output
print_status() {
    echo -e "${GREEN}$1 ✓${NC}"
}

print_warning() {
    echo -e "${YELLOW}WARNING: $1${NC}"
}

print_error() {
    echo -e "${RED}ERROR: $1${NC}"
}

# Check if Python is installed
echo "[1/8] Checking Python installation..."
if ! command -v python3 &> /dev/null; then
    print_error "Python 3 is not installed"
    echo "Please install Python 3.8 or higher:"
    echo "  Ubuntu/Debian: sudo apt update && sudo apt install python3 python3-pip python3-venv"
    echo "  CentOS/RHEL: sudo yum install python3 python3-pip"
    echo "  macOS: brew install python3"
    exit 1
fi

PYTHON_VERSION=$(python3 --version | cut -d' ' -f2)
print_status "Python $PYTHON_VERSION is installed"
echo

# Check Python version
echo "[2/8] Verifying Python version..."
MAJOR=$(echo $PYTHON_VERSION | cut -d'.' -f1)
MINOR=$(echo $PYTHON_VERSION | cut -d'.' -f2)

if [ "$MAJOR" -lt 3 ] || ([ "$MAJOR" -eq 3 ] && [ "$MINOR" -lt 8 ]); then
    print_error "Python 3.8 or higher is required"
    exit 1
fi

print_status "Python version is compatible"
echo

# Check if pip is installed
echo "[2.5/8] Checking pip installation..."
if ! command -v pip3 &> /dev/null; then
    print_warning "pip3 not found, trying to install..."
    if command -v apt &> /dev/null; then
        sudo apt update && sudo apt install python3-pip
    elif command -v yum &> /dev/null; then
        sudo yum install python3-pip
    elif command -v brew &> /dev/null; then
        brew install python3
    else
        print_error "Could not install pip. Please install it manually."
        exit 1
    fi
fi

print_status "pip is available"
echo

# Create virtual environment
echo "[3/8] Creating virtual environment..."
if [ -d ".venv" ]; then
    print_warning "Virtual environment already exists, removing old one..."
    rm -rf .venv
fi

python3 -m venv .venv
if [ $? -ne 0 ]; then
    print_error "Failed to create virtual environment"
    exit 1
fi

print_status "Virtual environment created"
echo

# Activate virtual environment
echo "[4/8] Activating virtual environment..."
source .venv/bin/activate
if [ $? -ne 0 ]; then
    print_error "Failed to activate virtual environment"
    exit 1
fi

print_status "Virtual environment activated"
echo

# Upgrade pip
echo "[5/8] Upgrading pip..."
python -m pip install --upgrade pip
if [ $? -ne 0 ]; then
    print_warning "Failed to upgrade pip, continuing..."
fi

print_status "Pip upgraded"
echo

# Install system dependencies (for audio processing)
echo "[5.5/8] Installing system dependencies..."
if command -v apt &> /dev/null; then
    echo "Installing system dependencies for Ubuntu/Debian..."
    sudo apt update
    sudo apt install -y ffmpeg portaudio19-dev python3-dev
elif command -v yum &> /dev/null; then
    echo "Installing system dependencies for CentOS/RHEL..."
    sudo yum install -y ffmpeg portaudio-devel python3-devel
elif command -v brew &> /dev/null; then
    echo "Installing system dependencies for macOS..."
    brew install ffmpeg portaudio
else
    print_warning "Could not detect package manager. You may need to install ffmpeg and portaudio manually."
fi

print_status "System dependencies installed"
echo

# Install Python dependencies
echo "[6/8] Installing Python dependencies..."
echo "This may take a few minutes..."

if [ -f "requirements.txt" ]; then
    pip install -r requirements.txt
    if [ $? -ne 0 ]; then
        print_warning "Failed to install from requirements.txt, trying individual packages..."
        
        # Install core dependencies individually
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
        pip install openai-whisper
        
        if [ $? -ne 0 ]; then
            print_error "Failed to install core dependencies"
            exit 1
        fi
    fi
else
    print_warning "requirements.txt not found, installing core dependencies..."
    pip install flask gtts SpeechRecognition googletrans==4.0.0rc1 pydub PyPDF2 python-docx bcrypt PyJWT requests numpy openai-whisper
fi

print_status "Dependencies installed"
echo

# Create necessary directories
echo "[7/8] Creating application directories..."

mkdir -p uploads/audio
mkdir -p uploads/text
mkdir -p uploads/output

print_status "Application directories created"
echo

# Initialize database and create admin user
echo "[8/8] Setting up database and admin user..."

if [ -f "create_admin.py" ]; then
    python create_admin.py
    if [ $? -ne 0 ]; then
        print_warning "Failed to create admin user automatically"
        echo "You can create one manually after starting the application"
    fi
else
    print_warning "create_admin.py not found, skipping admin user creation"
fi

print_status "Database setup completed"
echo

# Create startup script
echo "Creating startup script..."
cat > start_app.sh << 'EOF'
#!/bin/bash
echo "Starting TTS-STT Application..."
source .venv/bin/activate
python app_flask.py
EOF

chmod +x start_app.sh

print_status "Startup script created"
echo

echo "========================================"
echo "Setup Complete! 🎉"
echo "========================================"
echo
echo "The TTS-STT application has been successfully set up!"
echo
echo "To start the application:"
echo "  1. Run: ./start_app.sh OR"
echo "  2. Run: source .venv/bin/activate"
echo "  3. Run: python app_flask.py"
echo
echo "Then open your browser and go to: http://127.0.0.1:5000"
echo
echo "Default admin credentials (if created):"
echo "  Username: admin"
echo "  Password: admin123"
echo "  (Please change these after first login)"
echo
echo "For help and documentation, see README.md"
echo

# Ask if user wants to start the application now
read -p "Would you like to start the application now? (y/n): " START_NOW
if [[ $START_NOW =~ ^[Yy]$ ]]; then
    echo
    echo "Starting application..."
    python app_flask.py
else
    echo
    echo "Setup complete. Run './start_app.sh' when ready to start the application."
fi
