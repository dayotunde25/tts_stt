# TTS-STT (Text-to-Speech & Speech-to-Text) System

A comprehensive web-based application for text-to-speech (TTS) and speech-to-text (STT) conversion with support for multiple languages and translation services.

## 🌟 Features

- **Text-to-Speech (TTS)**: Convert text to natural-sounding speech
- **Speech-to-Text (STT)**: Convert audio recordings to text
- **Multi-language Support**: Support for 20+ languages including English, Spanish, French, German, Chinese, Japanese, and more
- **Language Pair Services**: Direct conversion between language pairs (e.g., English to Spanish TTS)
- **Multiple Input Methods**: Text input, file upload, and microphone recording
- **Audio Format Support**: MP3, WAV, and other common audio formats
- **Modern Web Interface**: Responsive design with Bootstrap and custom styling
- **Organized Navigation**: Scrollable services dropdown with categorized options
- **Real-time Processing**: Fast conversion with progress indicators
- **User Management**: Admin panel with user management and feedback system

## 🚀 Quick Start

### Prerequisites

- Python 3.8 or higher
- pip (Python package installer)
- Modern web browser
- Microphone (for STT features)

### Automated Setup

Run the setup script to automatically install and configure everything:

```bash
# On Windows
setup.bat

# On Linux/macOS
chmod +x setup.sh
./setup.sh
```

### Manual Setup

1. **Clone the repository**:
   ```bash
   git clone <repository-url>
   cd TTS-STT
   ```

2. **Create virtual environment**:
   ```bash
   python -m venv venv
   
   # Activate virtual environment
   # Windows:
   venv\Scripts\activate
   # Linux/macOS:
   source venv/bin/activate
   ```

3. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

4. **Run the application**:
   ```bash
   python app_flask.py
   ```

5. **Access the application**:
   Open your browser and go to `http://127.0.0.1:5000`

## 📁 Project Structure

```
TTS-STT/
├── app.py                 # Main Flask application
├── requirements.txt       # Python dependencies
├── setup.bat             # Windows setup script
├── setup.sh              # Linux/macOS setup script
├── README.md             # This file
├── static/               # Static assets
│   ├── css/
│   ├── js/
│   └── uploads/          # Uploaded audio files
├── templates/            # HTML templates
│   ├── base.html         # Base template
│   ├── index.html        # Homepage
│   ├── tts.html          # TTS interface
│   ├── stt.html          # STT interface
│   └── language_pair.html # Language pair interface
└── venv/                 # Virtual environment (created during setup)
```

## 🎯 Usage

### Text-to-Speech (TTS)

1. Navigate to the TTS page
2. Enter your text in the input field
3. Select output format (MP3 recommended)
4. Click "Convert to Speech"
5. Download or play the generated audio

### Speech-to-Text (STT)

1. Navigate to the STT page
2. Choose input method:
   - **Record**: Use your microphone to record audio
   - **Upload**: Upload an existing audio file
3. Click "Convert to Text"
4. View and copy the transcribed text

### Language Pair Services

1. Select a language pair from the Services dropdown
2. Enter text in the source language
3. The system will translate and convert to speech in the target language
4. Download the audio file in the target language

## 🔧 Configuration

### Environment Variables

Create a `.env` file in the root directory for custom configuration:

```env
FLASK_ENV=development
FLASK_DEBUG=True
SECRET_KEY=your-secret-key-here
UPLOAD_FOLDER=static/uploads
MAX_CONTENT_LENGTH=16777216  # 16MB max file size
```

### Supported Languages

- **English (EN)**: en-US, en-GB, en-AU
- **Spanish (ES)**: es-ES, es-MX, es-AR
- **French (FR)**: fr-FR, fr-CA
- **German (DE)**: de-DE, de-AT
- **Chinese (ZH)**: zh-CN, zh-TW
- **Japanese (JA)**: ja-JP
- **Portuguese (PT)**: pt-BR, pt-PT
- **Russian (RU)**: ru-RU
- **Arabic (AR)**: ar-SA
- **Italian (IT)**: it-IT
- **Korean (KO)**: ko-KR
- **Hindi (HI)**: hi-IN

## 🛠️ Development

### Running in Development Mode

```bash
# Set environment variables
export FLASK_ENV=development
export FLASK_DEBUG=True

# Run the application
python app.py
```

### Adding New Language Pairs

1. Add the language pair route in `app.py`:
   ```python
   @app.route('/tts/language-pair/<pair_id>')
   def tts_language_pair(pair_id):
       # Implementation
   ```

2. Add the dropdown item in `templates/base.html`
3. Update the language configuration

### Testing

```bash
# Install test dependencies
pip install pytest pytest-flask

# Run tests
pytest
```

## 📦 Dependencies

### Core Dependencies
- **Flask**: Web framework
- **gTTS**: Google Text-to-Speech
- **SpeechRecognition**: Speech-to-text conversion
- **pydub**: Audio file manipulation
- **googletrans**: Translation services

### Frontend Dependencies
- **Bootstrap 5**: UI framework
- **Font Awesome**: Icons
- **jQuery**: JavaScript library

## 🔍 Troubleshooting

### Common Issues

1. **Microphone not working**:
   - Ensure browser permissions are granted
   - Check system microphone settings
   - Try using HTTPS (required for some browsers)

2. **Audio playback issues**:
   - Check browser audio codec support
   - Try different audio formats
   - Ensure speakers/headphones are connected

3. **Translation errors**:
   - Check internet connection
   - Verify language pair is supported
   - Try shorter text inputs

4. **Installation issues**:
   - Ensure Python 3.8+ is installed
   - Update pip: `python -m pip install --upgrade pip`
   - Try installing dependencies individually

### Performance Optimization

- Use MP3 format for smaller file sizes
- Keep text inputs under 5000 characters
- Clear uploaded files periodically
- Use a reverse proxy (nginx) for production

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch: `git checkout -b feature-name`
3. Make your changes and test thoroughly
4. Commit your changes: `git commit -m "Add feature"`
5. Push to the branch: `git push origin feature-name`
6. Submit a pull request

## 📄 License

This project is licensed under the MIT License - see the LICENSE file for details.

## 🆘 Support

For support and questions:
- Create an issue on GitHub
- Check the troubleshooting section
- Review the documentation

## 🔄 Updates

Check for updates regularly:
```bash
git pull origin main
pip install -r requirements.txt --upgrade
```

---

**Made with ❤️ for seamless text and speech conversion**
