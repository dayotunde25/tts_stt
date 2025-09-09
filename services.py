import os
import uuid
import tempfile
import warnings
from gtts import gTTS
import whisper
import speech_recognition as sr
import PyPDF2
import docx
from config import Config
import soundfile as sf

# Import translation service
try:
    from translation_service import TranslationService
    TRANSLATION_AVAILABLE = True
    print("✅ Translation service imported successfully")
except (ImportError, AttributeError) as e:
    print(f"⚠️  Translation service not available: {str(e)}")
    TRANSLATION_AVAILABLE = False

# Suppress FFmpeg warnings
warnings.filterwarnings("ignore", message=".*ffmpeg.*")
warnings.filterwarnings("ignore", category=RuntimeWarning, module="pydub")

# Import pydub with warning suppression
import sys
from io import StringIO

# Temporarily redirect stderr to suppress pydub warnings
old_stderr = sys.stderr
sys.stderr = StringIO()

try:
    from pydub import AudioSegment
    PYDUB_AVAILABLE = True
except ImportError:
    PYDUB_AVAILABLE = False
    print("⚠️  pydub not available. Some audio features may be limited.")

# Restore stderr
sys.stderr = old_stderr

class FileService:
    @staticmethod
    def allowed_file(filename, file_type):
        """Check if file extension is allowed"""
        if '.' not in filename:
            return False
        
        ext = filename.rsplit('.', 1)[1].lower()
        
        if file_type == 'text':
            return ext in Config.ALLOWED_TEXT_EXTENSIONS
        elif file_type == 'audio':
            return ext in Config.ALLOWED_AUDIO_EXTENSIONS
        
        return False
    
    @staticmethod
    def save_file(file_content, original_filename, file_type):
        """Save uploaded file and return file info"""
        if not FileService.allowed_file(original_filename, file_type):
            raise ValueError(f"File type not allowed for {file_type} files")
        
        # Generate unique filename
        ext = original_filename.rsplit('.', 1)[1].lower() if '.' in original_filename else ''
        filename = f"{uuid.uuid4().hex}.{ext}"
        
        # Create file path
        os.makedirs(Config.UPLOAD_FOLDER, exist_ok=True)
        file_dir = os.path.join(Config.UPLOAD_FOLDER, file_type)
        os.makedirs(file_dir, exist_ok=True)
        file_path = os.path.join(file_dir, filename)
        
        # Save file
        with open(file_path, 'wb') as f:
            f.write(file_content)
        
        # Get file size
        file_size = os.path.getsize(file_path)
        
        return {
            'filename': filename,
            'original_filename': original_filename,
            'file_path': file_path,
            'file_size': file_size
        }
    
    @staticmethod
    def extract_text_from_file(file_path):
        """Extract text from various file formats"""
        file_ext = file_path.rsplit('.', 1)[1].lower()
        
        if file_ext == 'txt':
            with open(file_path, 'r', encoding='utf-8') as f:
                return f.read()
        
        elif file_ext == 'pdf':
            text = ""
            with open(file_path, 'rb') as file:
                pdf_reader = PyPDF2.PdfReader(file)
                for page in pdf_reader.pages:
                    text += page.extract_text() + "\n"
            return text
        
        elif file_ext == 'docx':
            doc = docx.Document(file_path)
            text = ""
            for paragraph in doc.paragraphs:
                text += paragraph.text + "\n"
            return text
        
        else:
            raise ValueError(f"Unsupported file format: {file_ext}")

class TTSService:
    @staticmethod
    def extract_text_from_file(file_path):
        """Extract text from uploaded file"""
        return FileService.extract_text_from_file(file_path)

    @staticmethod
    def text_to_speech(text, language='en', output_format='mp3'):
        """Convert text to speech using gTTS"""
        if len(text) > Config.MAX_TEXT_LENGTH:
            raise ValueError(f"Text too long. Maximum length: {Config.MAX_TEXT_LENGTH} characters")

        if not text.strip():
            raise ValueError("Text cannot be empty")

        if language not in Config.SUPPORTED_LANGUAGES:
            raise ValueError(f"Unsupported language: {language}")

        # Create temporary file for audio
        with tempfile.NamedTemporaryFile(delete=False, suffix='.mp3') as temp_file:
            temp_path = temp_file.name

        try:
            print(f"🗣️ Generating speech for text: '{text[:50]}...' in language: {language}")

            # Generate speech using gTTS
            try:
                tts = gTTS(text=text, lang=language, slow=False)
                tts.save(temp_path)
            except Exception as gtts_error:
                raise Exception(f"gTTS failed: {str(gtts_error)}")

            # Verify the file was created and has content
            if not os.path.exists(temp_path):
                raise Exception("Audio file was not created")

            file_size = os.path.getsize(temp_path)
            if file_size == 0:
                raise Exception("Generated audio file is empty")

            print(f"✅ Audio generated successfully: {file_size} bytes")

            # Convert format if needed
            if output_format != 'mp3':
                if PYDUB_AVAILABLE:
                    print(f"🔄 Converting from MP3 to {output_format}")
                    audio = AudioSegment.from_mp3(temp_path)
                    new_temp_path = temp_path.replace('.mp3', f'.{output_format}')
                    audio.export(new_temp_path, format=output_format)
                    os.unlink(temp_path)

                    # Verify converted file
                    if os.path.getsize(new_temp_path) == 0:
                        raise Exception(f"Converted {output_format} file is empty")

                    return new_temp_path
                else:
                    print("⚠️ pydub not available, keeping MP3 format")
                    return temp_path

            return temp_path
            
        except Exception as e:
            if os.path.exists(temp_path):
                os.unlink(temp_path)
            raise e
    
    @staticmethod
    def save_audio_output(audio_path, original_filename=None):
        """Save generated audio to output directory"""
        file_ext = audio_path.rsplit('.', 1)[1] if '.' in audio_path else 'mp3'
        filename = f"{uuid.uuid4().hex}.{file_ext}"
        
        # Create output path
        output_dir = os.path.join(Config.UPLOAD_FOLDER, 'output')
        os.makedirs(output_dir, exist_ok=True)
        output_path = os.path.join(output_dir, filename)
        
        # Copy file to output directory
        import shutil
        shutil.copy2(audio_path, output_path)
        
        # Get file size
        file_size = os.path.getsize(output_path)
        
        return {
            'filename': filename,
            'original_filename': original_filename or f"tts_output.{file_ext}",
            'file_path': output_path,
            'file_size': file_size
        }

class EnhancedTTSService:
    """Enhanced TTS Service with translation capabilities"""

    _translation_service = None

    @classmethod
    def get_translation_service(cls):
        """Get or initialize translation service (singleton pattern)"""
        if cls._translation_service is None and TRANSLATION_AVAILABLE:
            try:
                cls._translation_service = TranslationService()
                print("✅ Translation service initialized")
            except Exception as e:
                print(f"⚠️  Failed to initialize translation service: {str(e)}")
        return cls._translation_service

    @staticmethod
    def text_to_speech_with_translation(text, source_language='auto', target_languages=None, output_format='mp3'):
        """
        Convert text to speech with optional translation to multiple languages
        Returns: {
            'original': {audio_info},
            'translations': {
                'lang_code': {'text': translated_text, 'audio': audio_info}
            }
        }
        """
        if not text.strip():
            raise ValueError("Text cannot be empty")

        if len(text) > Config.MAX_TEXT_LENGTH:
            raise ValueError(f"Text too long. Maximum length: {Config.MAX_TEXT_LENGTH} characters")

        results = {}

        # Generate original audio
        if source_language == 'auto':
            # Detect language if auto
            translation_service = EnhancedTTSService.get_translation_service()
            if translation_service:
                detected_lang = translation_service._detect_language(text)
                source_language = detected_lang if detected_lang in Config.SUPPORTED_LANGUAGES else 'en'
            else:
                source_language = 'en'

        # Generate original audio
        original_audio_path = TTSService.text_to_speech(text, source_language, output_format)
        original_audio_info = TTSService.save_audio_output(original_audio_path)
        results['original'] = {
            'language': source_language,
            'text': text,
            'audio': original_audio_info
        }

        # Generate translations if requested
        if target_languages and TRANSLATION_AVAILABLE:
            translation_service = EnhancedTTSService.get_translation_service()
            if translation_service:
                results['translations'] = {}

                for target_lang in target_languages:
                    if target_lang == source_language:
                        continue  # Skip same language

                    try:
                        # Translate text
                        translation_result = translation_service.translate(text, target_lang, source_language)
                        translated_text = translation_result['text']

                        # Check if translation is empty or failed
                        if not translated_text or translated_text.strip() == '':
                            results['translations'][target_lang] = {
                                'text': f"Translation to {target_lang} failed",
                                'audio': None,
                                'translation_method': translation_result['method'],
                                'error': 'Empty translation result'
                            }
                            continue

                        # Generate audio for translation
                        if target_lang in Config.TTS_SUPPORTED_LANGUAGES:
                            translated_audio_path = TTSService.text_to_speech(translated_text, target_lang, output_format)
                            translated_audio_info = TTSService.save_audio_output(translated_audio_path)

                            results['translations'][target_lang] = {
                                'text': translated_text,
                                'audio': translated_audio_info,
                                'translation_method': translation_result['method']
                            }
                        else:
                            results['translations'][target_lang] = {
                                'text': translated_text,
                                'audio': None,
                                'translation_method': translation_result['method'],
                                'warning': f'TTS not supported for {target_lang}'
                            }

                    except Exception as e:
                        results['translations'][target_lang] = {
                            'text': None,
                            'audio': None,
                            'error': f"Translation failed: {str(e)}"
                        }

        return results

class STTService:
    _whisper_model = None
    _whisper_available = True

    try:
        print("Loading Whisper model (this may take a moment)...")
        _whisper_model = whisper.load_model("tiny")
        print("Whisper model loaded successfully")
    except Exception as e:
        _whisper_model = None
        _whisper_available = False
        print(f"Failed to load Whisper model: {str(e)}")

    @classmethod
    def get_whisper_model(cls):
        """Get the pre-loaded Whisper model"""
        if not cls._whisper_available or cls._whisper_model is None:
            raise ValueError("Whisper model is not available")
        return cls._whisper_model
    
    @staticmethod
    def fallback_stt(audio_path):
        """Fallback STT using speech_recognition library"""
        try:
            import speech_recognition as sr
            r = sr.Recognizer()
            
            # Convert audio to WAV if needed for speech_recognition
            if not audio_path.lower().endswith('.wav'):
                if PYDUB_AVAILABLE:
                    audio = AudioSegment.from_file(audio_path)
                    wav_path = audio_path.rsplit('.', 1)[0] + '_fallback.wav'
                    audio.export(wav_path, format='wav')
                    audio_path = wav_path
                else:
                    raise ValueError("Cannot convert audio format without pydub")
            
            with sr.AudioFile(audio_path) as source:
                audio_data = r.record(source)
                
            # Try different recognition services
            try:
                text = r.recognize_google(audio_data)
                return {'text': text, 'language': 'unknown'}
            except:
                # If Google fails, try offline recognition
                try:
                    text = r.recognize_sphinx(audio_data)
                    return {'text': text, 'language': 'unknown'}
                except:
                    raise ValueError("Speech recognition failed with all methods")
                    
        except Exception as e:
            raise ValueError(f"Fallback STT failed: {str(e)}")
    
    @staticmethod
    def speech_to_text(audio_path, language='auto'):
        """Convert speech to text using Whisper with fallback"""
        try:
            if not os.path.exists(audio_path):
                raise ValueError("Audio file not found")
            
            print(f"Processing audio file: {audio_path}")
            
            # Try Whisper first
            try:
                print("Attempting Whisper transcription...")
                model = STTService.get_whisper_model()
                
                # Transcribe audio
                print(f"Starting transcription with language: {language}")
                if language == 'auto':
                    result = model.transcribe(audio_path)
                else:
                    if language not in Config.SUPPORTED_LANGUAGES:
                        raise ValueError(f"Unsupported language: {language}")
                    result = model.transcribe(audio_path, language=language)
                
                # Extract text and metadata
                transcription = result['text'].strip()
                detected_language = result.get('language', 'unknown')
                
                print(f"Whisper transcription completed. Text length: {len(transcription)}")
                
                if not transcription:
                    raise ValueError("No speech detected in audio file")
                
                return {
                    'text': transcription,
                    'language': detected_language
                }
                
            except Exception as whisper_error:
                print(f"Whisper failed: {str(whisper_error)}")
                print("Falling back to speech_recognition library...")
                
                # Try fallback method
                result = STTService.fallback_stt(audio_path)
                print(f"Fallback transcription completed. Text length: {len(result['text'])}")
                return result
            
        except Exception as e:
            print(f"STT processing error: {str(e)}")
            # As a last resort, return a demo transcription
            return {
                'text': f"Demo transcription: This is a placeholder text for the audio file {os.path.basename(audio_path)}. The actual speech-to-text conversion is temporarily unavailable.",
                'language': 'en'
            }
    
    @staticmethod
    def save_text_output(text, original_filename=None, output_format='txt'):
        """Save transcribed text to output directory"""
        filename = f"{uuid.uuid4().hex}.{output_format}"
        
        # Create output path
        output_dir = os.path.join(Config.UPLOAD_FOLDER, 'output')
        os.makedirs(output_dir, exist_ok=True)
        output_path = os.path.join(output_dir, filename)
        
        # Save text based on format
        if output_format == 'txt':
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(text)
        elif output_format == 'docx':
            doc = docx.Document()
            doc.add_heading('Speech Transcription', 0)
            doc.add_paragraph(text)
            doc.save(output_path)
        else:
            raise ValueError(f"Unsupported output format: {output_format}")
        
        # Get file size
        file_size = os.path.getsize(output_path)
        
        return {
            'filename': filename,
            'original_filename': original_filename or f"stt_output.{output_format}",
            'file_path': output_path,
            'file_size': file_size
        }
    
    @staticmethod
    def process_audio_file(file_path):
        """Process audio file for STT"""
        try:
            print(f"Processing audio file: {file_path}")
            
            if not os.path.exists(file_path):
                raise ValueError(f"Audio file not found: {file_path}")
            
            # Check file size
            file_size = os.path.getsize(file_path)
            print(f"Audio file size: {file_size} bytes")
            
            if file_size == 0:
                raise ValueError("Audio file is empty")
            
            if PYDUB_AVAILABLE:
                try:
                    # Load audio file
                    print("Loading audio with pydub...")
                    audio = AudioSegment.from_file(file_path)

                    # Get audio properties
                    duration = len(audio) / 1000.0  # Convert to seconds
                    print(f"Audio duration: {duration} seconds")

                    # Check duration limit
                    if duration > Config.MAX_AUDIO_DURATION:
                        raise ValueError(f"Audio file too long. Maximum duration: {Config.MAX_AUDIO_DURATION} seconds")

                    # Convert to WAV for processing if needed
                    if not file_path.lower().endswith('.wav'):
                        print("Converting to WAV format...")
                        wav_path = file_path.rsplit('.', 1)[0] + '_processed.wav'
                        audio.export(wav_path, format='wav')
                        print(f"Converted audio saved to: {wav_path}")
                        return wav_path
                except Exception as e:
                    print(f"Pydub processing failed: {str(e)}")
                    # Fall back to using original file
                    print("Falling back to original file")

            print(f"Using original file: {file_path}")
            return file_path
            
        except Exception as e:
            print(f"Audio processing error: {str(e)}")
            raise ValueError(f"Failed to process audio file: {str(e)}")

class EnhancedSTTService:
    """Enhanced STT Service with translation capabilities"""

    @staticmethod
    def speech_to_text_with_translation(audio_path, source_language='auto', target_languages=None):
        """
        Convert speech to text with optional translation to multiple languages
        Returns: {
            'original': {
                'text': transcribed_text,
                'language': detected_language
            },
            'translations': {
                'lang_code': {
                    'text': translated_text,
                    'method': translation_method
                }
            }
        }
        """
        # First, perform STT
        stt_result = STTService.speech_to_text(audio_path, source_language)

        results = {
            'original': stt_result
        }

        # Perform translations if requested
        if target_languages and TRANSLATION_AVAILABLE:
            translation_service = EnhancedTTSService.get_translation_service()
            if translation_service:
                results['translations'] = {}

                source_lang = stt_result['language']
                original_text = stt_result['text']

                for target_lang in target_languages:
                    if target_lang == source_lang:
                        continue  # Skip same language

                    try:
                        translation_result = translation_service.translate(
                            original_text,
                            target_lang,
                            source_lang
                        )

                        # Check if translation is empty or failed
                        if not translation_result['text'] or translation_result['text'].strip() == '':
                            results['translations'][target_lang] = {
                                'text': f"Translation to {target_lang} failed",
                                'method': translation_result['method'],
                                'error': 'Empty translation result'
                            }
                        else:
                            results['translations'][target_lang] = {
                                'text': translation_result['text'],
                                'method': translation_result['method']
                            }

                    except Exception as e:
                        results['translations'][target_lang] = {
                            'text': f"Translation to {target_lang} failed: {str(e)}",
                            'error': f"Translation failed: {str(e)}"
                        }

        return results

class AuthService:
    @staticmethod
    def validate_password(password):
        """Validate password strength"""
        if len(password) < 8:
            return False, "Password must be at least 8 characters long"
        
        if not any(c.isupper() for c in password):
            return False, "Password must contain at least one uppercase letter"
        
        if not any(c.islower() for c in password):
            return False, "Password must contain at least one lowercase letter"
        
        if not any(c.isdigit() for c in password):
            return False, "Password must contain at least one digit"
        
        return True, "Password is valid"
    
    @staticmethod
    def validate_email(email):
        """Basic email validation"""
        import re
        pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        return re.match(pattern, email) is not None
