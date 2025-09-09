import os
from datetime import timedelta

class Config:
    # Basic configuration
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'dev-secret-key-change-in-production'
    
    # Database configuration
    DATABASE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tts_stt.db')
    
    # File upload configuration
    UPLOAD_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'uploads')
    MAX_CONTENT_LENGTH = 50 * 1024 * 1024  # 50MB max file size
    
    # Allowed file extensions
    ALLOWED_TEXT_EXTENSIONS = {'txt', 'pdf', 'docx'}
    ALLOWED_AUDIO_EXTENSIONS = {'mp3', 'wav', 'ogg', 'm4a', 'flac'}
    
    # JWT configuration
    JWT_SECRET_KEY = os.environ.get('JWT_SECRET_KEY') or 'jwt-secret-key'
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=24)
    
    # TTS/STT configuration
    SUPPORTED_LANGUAGES = {
        'en': 'English',
        'es': 'Spanish',
        'fr': 'French',
        'ar': 'Arabic',
        'it': 'Italian',
        'ha': 'Hausa',
        'ru': 'Russian',
        'de': 'German',
        'ja': 'Japanese',
        'pt': 'Portuguese'
    }

    # TTS supported languages (exclude Yoruba due to gTTS limitation)
    TTS_SUPPORTED_LANGUAGES = {
        'en': 'English',
        'es': 'Spanish',
        'fr': 'French',
        'ar': 'Arabic',
        'it': 'Italian',
        'ha': 'Hausa',
        'ru': 'Russian',
        'de': 'German',
        'ja': 'Japanese',
        'pt': 'Portuguese'
    }
    
    # Audio output configuration
    TTS_OUTPUT_FORMAT = 'mp3'
    AUDIO_SAMPLE_RATE = 22050
    
    # Processing limits
    MAX_TEXT_LENGTH = 50000  # characters
    MAX_AUDIO_DURATION = 600  # seconds (10 minutes)
    
    # Translation configuration
    TRANSLATION_CACHE_TTL = 3600  # 1 hour
    TRANSLATION_MAX_TEXT_LENGTH = 5000  # characters
    ENABLE_TRANSLATION_CACHE = True

    # ONNX Model configuration
    ONNX_MODEL_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'models', 'onnx')
    LOCAL_ONNX_MODEL_PATH = os.environ.get('LOCAL_ONNX_MODEL_PATH')  # Optional: Path to local ONNX model
    LOCAL_MODEL_PATH = os.environ.get('LOCAL_MODEL_PATH') # Optional: Path to local non-ONNX model

    # Redis configuration (optional)
    REDIS_HOST = 'localhost'
    REDIS_PORT = 6379
    REDIS_DB = 0

    # Flask configuration
    FLASK_PORT = 5000
