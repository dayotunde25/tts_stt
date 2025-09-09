import warnings

# Suppress specific FutureWarning from transformers
warnings.filterwarnings("ignore", category=FutureWarning, module="transformers.utils.generic")

from flask import Flask, request, jsonify, render_template, redirect, url_for, flash, session, send_file, make_response
import jwt
import os
import uuid
from datetime import datetime, timedelta
from database import Database
from services import FileService, TTSService, STTService, AuthService, EnhancedTTSService, EnhancedSTTService
from config import Config
from language_pair_service import LanguagePairService
import json
import bcrypt

app = Flask(__name__)
app.config['SECRET_KEY'] = Config.SECRET_KEY
app.config['MAX_CONTENT_LENGTH'] = Config.MAX_CONTENT_LENGTH

# Initialize database
db = Database()

@app.after_request
def add_cors_headers(response):
    response.headers['Access-Control-Allow-Origin'] = '*'
    response.headers['Access-Control-Allow-Headers'] = 'Content-Type,Authorization'
    response.headers['Access-Control-Allow-Methods'] = 'GET,POST,PUT,DELETE,OPTIONS'
    return response

def generate_token(user_id):
    """Generate JWT token for user authentication"""
    payload = {
        'user_id': user_id,
        'exp': datetime.utcnow() + Config.JWT_ACCESS_TOKEN_EXPIRES,
        'iat': datetime.utcnow()
    }
    return jwt.encode(payload, Config.JWT_SECRET_KEY, algorithm='HS256')

def verify_token(token):
    """Verify JWT token and return user_id"""
    try:
        payload = jwt.decode(token, Config.JWT_SECRET_KEY, algorithms=['HS256'])
        return payload['user_id']
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None

def login_required(f):
    """Decorator to require login"""
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in to access this page.', 'error')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    decorated_function.__name__ = f.__name__
    return decorated_function

def api_login_required(f):
    """Decorator to require login for API endpoints"""
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return jsonify({'error': 'Authentication required'}), 401
        return f(*args, **kwargs)
    decorated_function.__name__ = f.__name__
    return decorated_function

def admin_required(f):
    """Decorator to require admin privileges"""
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in to access this page.', 'error')
            return redirect(url_for('login'))

        user = db.get_user_by_id(session['user_id'])
        if not user or not user.get('is_admin'):
            flash('Admin privileges required.', 'error')
            return redirect(url_for('dashboard'))
        return f(*args, **kwargs)
    decorated_function.__name__ = f.__name__
    return decorated_function

def service_required(service_name):
    """Decorator to require specific service access"""
    def decorator(f):
        def decorated_function(*args, **kwargs):
            if 'user_id' not in session:
                flash('Please log in to access this page.', 'error')
                return redirect(url_for('login'))

            user = db.get_user_by_id(session['user_id'])
            if not user:
                flash('User not found.', 'error')
                return redirect(url_for('login'))

            if not user.get('is_active'):
                flash('Your account is inactive. Please contact admin.', 'error')
                return redirect(url_for('dashboard'))

            allowed_services = user.get('allowed_services', 'tts,stt').split(',')
            if service_name not in allowed_services:
                flash(f'You do not have access to {service_name.upper()} service.', 'error')
                return redirect(url_for('dashboard'))

            return f(*args, **kwargs)
        decorated_function.__name__ = f.__name__
        return decorated_function
    return decorator

def api_service_required(service_name):
    """Decorator to require specific service access for API endpoints"""
    def decorator(f):
        def decorated_function(*args, **kwargs):
            if 'user_id' not in session:
                return jsonify({'error': 'Authentication required'}), 401

            user = db.get_user_by_id(session['user_id'])
            if not user:
                return jsonify({'error': 'User not found'}), 401

            if not user.get('is_active'):
                return jsonify({'error': 'Account is inactive'}), 403

            allowed_services = user.get('allowed_services', 'tts,stt').split(',')
            if service_name not in allowed_services:
                return jsonify({'error': f'Access denied to {service_name.upper()} service'}), 403

            return f(*args, **kwargs)
        decorated_function.__name__ = f.__name__
        return decorated_function
    return decorator

# Web Routes (Frontend)
@app.route('/')
def index():
    """Home page"""
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return render_template('index.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    """Login page"""
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')

        if not email or not password:
            flash('Please fill in all fields', 'error')
            return render_template('login.html')

        user = db.authenticate_user(email, password)
        if user:
            session['user_id'] = user['id']
            session['username'] = user['username']
            session['is_admin'] = user.get('is_admin', False)
            flash(f'Welcome back, {user["username"]}!', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid email or password', 'error')
    
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    """Registration page"""
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')
        
        # Validation
        if not all([username, email, password, confirm_password]):
            flash('Please fill in all fields', 'error')
            return render_template('register.html')
        
        if password != confirm_password:
            flash('Passwords do not match', 'error')
            return render_template('register.html')
        
        if len(username) < 3:
            flash('Username must be at least 3 characters long', 'error')
            return render_template('register.html')
        
        if len(password) < 8:
            flash('Password must be at least 8 characters long', 'error')
            return render_template('register.html')
        
        if not AuthService.validate_email(email):
            flash('Please enter a valid email address', 'error')
            return render_template('register.html')
        
        is_valid, message = AuthService.validate_password(password)
        if not is_valid:
            flash(message, 'error')
            return render_template('register.html')
        
        user_id = db.create_user(username, email, password)
        if user_id:
            session['user_id'] = user_id
            session['username'] = username
            flash(f'Welcome to TTS-STT, {username}!', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Username or email already exists', 'error')
    
    return render_template('register.html')

@app.route('/logout')
def logout():
    """Logout"""
    session.clear()
    flash('You have been logged out successfully', 'info')
    return redirect(url_for('index'))

@app.route('/dashboard')
@login_required
def dashboard():
    """User dashboard"""
    user_id = session['user_id']
    
    # Get user statistics
    stats = db.get_user_stats(user_id)
    recent_conversions = db.get_user_conversions(user_id)[:5]  # Last 5
    
    return render_template('dashboard.html', 
                         username=session['username'],
                         stats=stats, 
                         recent_conversions=recent_conversions)

@app.route('/tts')
@login_required
@service_required('tts')
def tts():
    """Text to Speech page"""
    return render_template('tts.html',
                         username=session['username'],
                         languages=Config.SUPPORTED_LANGUAGES)

@app.route('/stt')
@login_required
@service_required('stt')
def stt():
    """Speech to Text page"""
    languages = Config.SUPPORTED_LANGUAGES.copy()
    languages['auto'] = 'Auto-detect'
    return render_template('stt.html',
                         username=session['username'],
                         languages=languages)

@app.route('/files')
@login_required
def files():
    """File management page"""
    user_id = session['user_id']
    file_type = request.args.get('type')
    user_files = db.get_user_files(user_id, file_type)
    
    return render_template('files.html',
                         username=session['username'],
                         files=user_files)

@app.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    """User profile page"""
    user_id = session['user_id']

    if request.method == 'POST':
        # Handle profile update
        username = request.form.get('username')
        email = request.form.get('email')
        current_password = request.form.get('current_password')
        new_password = request.form.get('new_password')

        # Get current user data
        user = db.get_user_by_id(user_id)
        if not user:
            flash('User not found', 'error')
            return redirect(url_for('profile'))

        # Verify current password if changing password
        if new_password:
            if not current_password:
                flash('Current password required to change password', 'error')
                return redirect(url_for('profile'))

            if not bcrypt.checkpw(current_password.encode('utf-8'), user['password_hash'].encode('utf-8')):
                flash('Current password is incorrect', 'error')
                return redirect(url_for('profile'))

            # Update user with new password
            success = db.update_user(user_id, username, email, new_password)
        else:
            # Update user without changing password
            success = db.update_user(user_id, username, email)

        if success:
            session['username'] = username  # Update session
            flash('Profile updated successfully', 'success')
        else:
            flash('Failed to update profile', 'error')

        return redirect(url_for('profile'))

    # GET request - show profile
    user = db.get_user_by_id(user_id)
    stats = db.get_user_stats(user_id)

    return render_template('profile.html',
                         user=user,
                         stats=stats,
                         username=session['username'])

# API Routes (Backend)
@app.route('/api/tts/convert', methods=['POST'])
@login_required
def api_tts_convert():
    """Convert text to speech API"""
    try:
        user_id = session['user_id']
        data = request.get_json()
        
        text = data.get('text', '').strip()
        language = data.get('language', 'en')
        output_format = data.get('output_format', 'mp3')
        file_id = data.get('file_id')
        
        # Get text content
        if file_id:
            file_record = db.get_file(file_id, user_id)
            if not file_record:
                return jsonify({'error': 'File not found'}), 404
            text = FileService.extract_text_from_file(file_record['file_path'])
        
        if not text:
            return jsonify({'error': 'Text is required'}), 400
        
        # Create conversion record
        conversion_id = db.create_conversion(user_id, 'tts', language, text, file_id)
        
        try:
            # Convert text to speech
            audio_path = TTSService.text_to_speech(text, language, output_format)
            
            # Save output file
            output_info = TTSService.save_audio_output(audio_path, f"tts_output_{conversion_id}.{output_format}")
            
            # Create output file record
            output_file_id = db.create_file(
                user_id,
                output_info['filename'],
                output_info['original_filename'],
                output_info['file_path'],
                'output',
                output_info['file_size'],
                f'audio/{output_format}'
            )
            
            # Update conversion
            db.update_conversion(conversion_id, 'completed', output_file_id=output_file_id)
            
            # Clean up temporary file
            if os.path.exists(audio_path):
                os.unlink(audio_path)
            
            return jsonify({
                'success': True,
                'message': 'Text converted to speech successfully',
                'conversion_id': conversion_id,
                'output_file_id': output_file_id
            })
            
        except Exception as e:
            db.update_conversion(conversion_id, 'failed', error_message=str(e))
            return jsonify({'error': f'TTS conversion failed: {str(e)}'}), 500
            
    except Exception as e:
        return jsonify({'error': f'Request failed: {str(e)}'}), 500

@app.route('/api/stt/convert', methods=['GET', 'POST'])
@login_required
def api_stt_convert():
    """Convert speech to text API"""
    try:
        user_id = session['user_id']
        data = request.get_json()
        
        file_id = data.get('file_id')
        language = data.get('language', 'auto')
        output_format = data.get('output_format', 'txt')
        
        if not file_id:
            return jsonify({'error': 'file_id is required'}), 400
        
        # Get audio file
        file_record = db.get_file(file_id, user_id)
        if not file_record:
            return jsonify({'error': 'File not found'}), 404
        
        # Create conversion record
        conversion_id = db.create_conversion(user_id, 'stt', language, input_file_id=file_id)
        
        try:
            app.logger.info(f"Starting STT conversion for file: {file_record['file_path']}")
            
            # Process audio file
            processed_path = STTService.process_audio_file(file_record['file_path'])
            app.logger.info(f"Audio file processed: {processed_path}")
            
            # Convert to text
            result = STTService.speech_to_text(processed_path, language)
            app.logger.info(f"STT conversion completed with {len(result['text'])} characters")
            
            # Save output file
            output_info = STTService.save_text_output(
                result['text'],
                f"stt_output_{conversion_id}.{output_format}",
                output_format
            )
            app.logger.info(f"Output file saved: {output_info['file_path']}")
            
            # Create output file record
            output_file_id = db.create_file(
                user_id,
                output_info['filename'],
                output_info['original_filename'],
                output_info['file_path'],
                'output',
                output_info['file_size'],
                f'text/{output_format}'
            )
            app.logger.info(f"Output file record created with ID: {output_file_id}")
            
            # Update conversion
            db.update_conversion(conversion_id, 'completed', result['text'], output_file_id)
            
            # Clean up processed file if different
            if processed_path != file_record['file_path'] and os.path.exists(processed_path):
                os.unlink(processed_path)
                app.logger.info(f"Cleaned up temporary file: {processed_path}")
            
            return jsonify({
                'success': True,
                'message': 'Speech converted to text successfully',
                'conversion_id': conversion_id,
                'output_file_id': output_file_id,
                'text': result['text'],
                'detected_language': result['language']
            })
            
        except Exception as e:
            app.logger.error(f"STT conversion failed: {str(e)}", exc_info=True)
            db.update_conversion(conversion_id, 'failed', error_message=str(e))
            return jsonify({'error': f'STT conversion failed: {str(e)}'}), 500
            
    except Exception as e:
        return jsonify({'error': f'Request failed: {str(e)}'}), 500

@app.route('/api/files/upload', methods=['POST'])
@login_required
def api_upload_file():
    """Upload file API"""
    try:
        user_id = session['user_id']
        app.logger.info(f"📤 Upload request from user {user_id}")

        if 'file' not in request.files:
            app.logger.error("❌ No file in request")
            return jsonify({'error': 'No file provided'}), 400

        file = request.files['file']
        file_type = request.form.get('type', 'text')
        app.logger.info(f"📁 File: {file.filename}, Type: {file_type}")

        if file.filename == '':
            app.logger.error("❌ Empty filename")
            return jsonify({'error': 'No file selected'}), 400

        # Validate file type
        if not FileService.allowed_file(file.filename, file_type):
            app.logger.error(f"❌ File type not allowed: {file.filename} for {file_type}")
            return jsonify({'error': f'File type not allowed for {file_type} files'}), 400

        # Save file
        file_content = file.read()
        app.logger.info(f"📊 File size: {len(file_content)} bytes")

        if len(file_content) == 0:
            app.logger.error("❌ File is empty")
            return jsonify({'error': 'File is empty'}), 400

        try:
            file_info = FileService.save_file(file_content, file.filename, file_type)
            app.logger.info(f"💾 File saved: {file_info}")
        except Exception as e:
            app.logger.error(f"❌ Failed to save file: {e}")
            return jsonify({'error': f'Failed to save file: {str(e)}'}), 500

        # Create file record
        try:
            file_id = db.create_file(
                user_id,
                file_info['filename'],
                file_info['original_filename'],
                file_info['file_path'],
                file_type,
                file_info['file_size'],
                file.mimetype or 'application/octet-stream'
            )
            app.logger.info(f"✅ File record created with ID: {file_id}")
        except Exception as e:
            app.logger.error(f"❌ Failed to create file record: {e}")
            # Clean up saved file
            if os.path.exists(file_info['file_path']):
                os.unlink(file_info['file_path'])
            return jsonify({'error': f'Failed to create file record: {str(e)}'}), 500

        return jsonify({
            'success': True,
            'message': 'File uploaded successfully',
            'file_id': file_id,
            'filename': file_info['original_filename']
        })
        
    except Exception as e:
        app.logger.error(f"❌ File upload failed: {str(e)}")
        return jsonify({'error': f'File upload failed: {str(e)}'}), 500

@app.route('/api/files/<int:file_id>/download')
@login_required
def api_download_file(file_id):
    """Download file API"""
    try:
        user_id = session['user_id']

        file_record = db.get_file(file_id, user_id)
        if not file_record:
            return jsonify({'error': 'File not found'}), 404

        if not os.path.exists(file_record['file_path']):
            return jsonify({'error': 'File not found on disk'}), 404

        return send_file(
            file_record['file_path'],
            as_attachment=True,
            download_name=file_record['original_filename']
        )

    except Exception as e:
        return jsonify({'error': f'Download failed: {str(e)}'}), 500

@app.route('/api/files/<int:file_id>/preview')
@login_required
def api_preview_file(file_id):
    """Preview file API (for audio/video streaming)"""
    try:
        user_id = session['user_id']

        file_record = db.get_file(file_id, user_id)
        if not file_record:
            return jsonify({'error': 'File not found'}), 404

        if not os.path.exists(file_record['file_path']):
            return jsonify({'error': 'File not found on disk'}), 404

        # Determine MIME type
        file_ext = file_record['original_filename'].split('.')[-1].lower()
        mime_types = {
            'mp3': 'audio/mpeg',
            'wav': 'audio/wav',
            'ogg': 'audio/ogg',
            'flac': 'audio/flac',
            'm4a': 'audio/mp4'
        }

        mime_type = mime_types.get(file_ext, 'application/octet-stream')

        return send_file(
            file_record['file_path'],
            mimetype=mime_type,
            as_attachment=False
        )

    except Exception as e:
        return jsonify({'error': f'Preview failed: {str(e)}'}), 500

@app.route('/api/files/<int:file_id>/delete', methods=['DELETE'])
@login_required
def api_delete_file(file_id):
    """Delete file API"""
    try:
        user_id = session['user_id']

        # Get file record
        file_record = db.get_file(file_id, user_id)
        if not file_record:
            return jsonify({'error': 'File not found'}), 404

        # Delete physical file
        if os.path.exists(file_record['file_path']):
            os.unlink(file_record['file_path'])

        # Delete database record
        success = db.delete_file(file_id, user_id)

        if success:
            return jsonify({
                'success': True,
                'message': 'File deleted successfully'
            })
        else:
            return jsonify({'error': 'Failed to delete file'}), 500

    except Exception as e:
        return jsonify({'error': f'Delete failed: {str(e)}'}), 500

@app.route('/tts/languages', methods=['GET'])
def tts_languages():
    """Return supported TTS languages"""
    return jsonify({'languages': Config.TTS_SUPPORTED_LANGUAGES})

@app.route('/stt/languages', methods=['GET'])
def stt_languages():
    """Return supported STT languages"""
    languages = Config.SUPPORTED_LANGUAGES.copy()
    languages['auto'] = 'Auto-detect'
    return jsonify({'languages': languages})

# Translation API Routes
@app.route('/api/translate', methods=['POST'])
@login_required
def api_translate():
    """Translate text to target language(s)"""
    try:
        data = request.get_json()

        if not data:
            return jsonify({'error': 'No data provided'}), 400

        text = data.get('text', '').strip()
        target_lang = data.get('target_lang')
        source_lang = data.get('source_lang', 'auto')

        if not text:
            return jsonify({'error': 'Text is required'}), 400

        if not target_lang:
            return jsonify({'error': 'Target language is required'}), 400

        # Import translation service
        try:
            from translation_service import TranslationService
            translation_service = TranslationService()
        except ImportError:
            return jsonify({'error': 'Translation service not available'}), 503

        # Perform translation
        result = translation_service.translate(text, target_lang, source_lang)

        return jsonify({
            'success': True,
            'original_text': text,
            'translated_text': result['text'],
            'source_language': result['source_lang'],
            'target_language': target_lang,
            'translation_method': result['method']
        })

    except Exception as e:
        return jsonify({'error': f'Translation failed: {str(e)}'}), 500

@app.route('/api/translate/multiple', methods=['POST'])
@login_required
def api_translate_multiple():
    """Translate text to multiple target languages"""
    try:
        data = request.get_json()

        if not data:
            return jsonify({'error': 'No data provided'}), 400

        text = data.get('text', '').strip()
        target_langs = data.get('target_languages', [])
        source_lang = data.get('source_lang', 'auto')

        if not text:
            return jsonify({'error': 'Text is required'}), 400

        if not target_langs:
            return jsonify({'error': 'Target languages are required'}), 400

        # Import translation service
        try:
            from translation_service import TranslationService
            translation_service = TranslationService()
        except ImportError:
            return jsonify({'error': 'Translation service not available'}), 503

        # Perform translations
        results = translation_service.translate_to_multiple_languages(text, target_langs, source_lang)

        return jsonify({
            'success': True,
            'original_text': text,
            'source_language': source_lang,
            'translations': results
        })

    except Exception as e:
        return jsonify({'error': f'Multiple translation failed: {str(e)}'}), 500

@app.route('/api/tts/convert/enhanced', methods=['POST'])
@login_required
def api_tts_convert_enhanced():
    """Enhanced TTS conversion with translation support"""
    try:
        user_id = session['user_id']
        data = request.get_json()

        if not data:
            return jsonify({'error': 'No data provided'}), 400

        text = data.get('text', '').strip()
        file_id = data.get('file_id')
        source_language = data.get('source_language', 'auto')
        target_languages = data.get('target_languages', [])
        output_format = data.get('output_format', 'mp3')

        # Handle file upload or direct text
        if file_id:
            # Get file info from database
            file_info = db.get_file(file_id)
            if not file_info or file_info['user_id'] != user_id:
                return jsonify({'error': 'File not found'}), 404

            # Extract text from file
            text = TTSService.extract_text_from_file(file_info['file_path'])
            if not text:
                return jsonify({'error': 'Could not extract text from file'}), 400
        elif not text:
            return jsonify({'error': 'Text or file_id is required'}), 400

        # Perform enhanced TTS with translation
        results = EnhancedTTSService.text_to_speech_with_translation(
            text, source_language, target_languages, output_format
        )

        # Save conversion record to database
        conversion_data = {
            'user_id': user_id,
            'conversion_type': 'tts_enhanced',
            'input_text': text,
            'language': results['original']['language'],
            'source_language': results['original']['language'],
            'target_languages': ','.join(target_languages) if target_languages else '',
            'output_format': output_format,
            'file_size': results['original']['audio']['file_size'],
            'created_at': datetime.utcnow().isoformat()
        }

        conversion_id = db.add_conversion(conversion_data)

        # Create file records for all generated audio
        if 'original' in results and 'audio' in results['original']:
            audio_info = results['original']['audio']
            file_id = db.create_file(
                user_id,
                audio_info['filename'],
                audio_info['original_filename'],
                audio_info['file_path'],
                'output',
                audio_info['file_size'],
                f'audio/{output_format}'
            )
            results['original']['audio']['file_id'] = file_id

        if 'translations' in results:
            for lang, translation in results['translations'].items():
                if 'audio' in translation and translation['audio']:
                    audio_info = translation['audio']
                    file_id = db.create_file(
                        user_id,
                        audio_info['filename'],
                        audio_info['original_filename'],
                        audio_info['file_path'],
                        'output',
                        audio_info['file_size'],
                        f'audio/{output_format}'
                    )
                    translation['audio']['file_id'] = file_id

        return jsonify({
            'success': True,
            'conversion_id': conversion_id,
            'results': results
        })

    except Exception as e:
        print(f"Enhanced TTS conversion error: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': f'Enhanced TTS conversion failed: {str(e)}'}), 500

@app.route('/api/stt/convert/enhanced', methods=['POST'])
@login_required
def api_stt_convert_enhanced():
    """Enhanced STT conversion with translation support"""
    try:
        user_id = session['user_id']
        data = request.get_json()

        if not data:
            return jsonify({'error': 'No data provided'}), 400

        file_id = data.get('file_id')
        source_language = data.get('source_language', 'auto')
        target_languages = data.get('target_languages', [])

        if not file_id:
            return jsonify({'error': 'File ID is required'}), 400

        # Get file info from database
        file_info = db.get_file(file_id)
        if not file_info or file_info['user_id'] != user_id:
            return jsonify({'error': 'File not found'}), 404

        # Perform enhanced STT with translation
        results = EnhancedSTTService.speech_to_text_with_translation(
            file_info['file_path'], source_language, target_languages
        )

        # Save conversion record to database
        conversion_data = {
            'user_id': user_id,
            'conversion_type': 'stt_enhanced',
            'file_id': file_id,
            'source_language': results['original']['language'],
            'target_languages': ','.join(target_languages) if target_languages else '',
            'transcribed_text': results['original']['text'],
            'created_at': datetime.utcnow().isoformat()
        }

        conversion_id = db.add_conversion(conversion_data)

        return jsonify({
            'success': True,
            'conversion_id': conversion_id,
            'results': results
        })

    except Exception as e:
        print(f"Enhanced STT conversion error: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': f'Enhanced STT conversion failed: {str(e)}'}), 500

# Admin Routes
@app.route('/admin')
@admin_required
def admin_dashboard():
    """Admin dashboard"""
    stats = db.get_system_stats()
    return render_template('admin/dashboard.html', stats=stats)

@app.route('/admin/users')
@admin_required
def admin_users():
    """Admin user management"""
    users = db.get_all_users()
    return render_template('admin/users.html', users=users)

@app.route('/admin/feedback')
@admin_required
def admin_feedback():
    """Admin feedback management"""
    feedback = db.get_all_feedback()
    return render_template('admin/feedback.html', feedback=feedback)

@app.route('/api/admin/user/<int:user_id>/status', methods=['POST'])
@admin_required
def update_user_status(user_id):
    """Update user status"""
    data = request.get_json()
    is_active = data.get('is_active', True)

    if db.update_user_status(user_id, is_active):
        return jsonify({'success': True})
    return jsonify({'error': 'Failed to update user status'}), 500

@app.route('/api/admin/user/<int:user_id>/services', methods=['POST'])
@admin_required
def update_user_services(user_id):
    """Update user allowed services"""
    data = request.get_json()
    allowed_services = ','.join(data.get('services', []))

    if db.update_user_services(user_id, allowed_services):
        return jsonify({'success': True})
    return jsonify({'error': 'Failed to update user services'}), 500

@app.route('/api/admin/feedback/<int:feedback_id>/respond', methods=['POST'])
@admin_required
def respond_to_feedback(feedback_id):
    """Respond to user feedback"""
    data = request.get_json()
    response = data.get('response', '')

    if db.update_feedback_response(feedback_id, response):
        return jsonify({'success': True})
    return jsonify({'error': 'Failed to update feedback'}), 500

# User Profile and Feedback Routes
@app.route('/profile')
@login_required
def user_profile():
    """User profile page"""
    user = db.get_user_by_id(session['user_id'])
    import json
    profile_data = json.loads(user.get('profile_data', '{}'))
    user_feedback = db.get_user_feedback(session['user_id'])
    return render_template('profile.html', user=user, profile_data=profile_data, feedback=user_feedback)

@app.route('/api/profile/update', methods=['POST'])
@login_required
def update_profile():
    """Update user profile"""
    data = request.get_json()
    user_id = session['user_id']

    if db.update_user_profile(user_id, data):
        return jsonify({'success': True})
    return jsonify({'error': 'Failed to update profile'}), 500

@app.route('/api/feedback/submit', methods=['POST'])
@login_required
def submit_feedback():
    """Submit user feedback"""
    data = request.get_json()
    user_id = session['user_id']
    subject = data.get('subject', '')
    message = data.get('message', '')

    if not subject or not message:
        return jsonify({'error': 'Subject and message are required'}), 400

    feedback_id = db.add_feedback(user_id, subject, message)
    if feedback_id:
        return jsonify({'success': True, 'feedback_id': feedback_id})
    return jsonify({'error': 'Failed to submit feedback'}), 500

# Language Pair Routes
@app.route('/language-pairs/<service_type>')
@login_required
def language_pairs_info(service_type):
    """Get supported language pairs for a service"""
    try:
        if service_type not in ['tts', 'stt']:
            return jsonify({'error': 'Invalid service type'}), 400

        pairs = LanguagePairService.get_supported_pairs(service_type)
        return jsonify({'pairs': pairs})

    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/tts/pair/<pair_id>')
@login_required
@service_required('tts')
def tts_language_pair(pair_id):
    """TTS Language Pair Conversion Page"""
    pair_info = LanguagePairService.get_pair_info('tts', pair_id)
    if not pair_info:
        flash('Invalid language pair', 'error')
        return redirect(url_for('tts'))

    return render_template('tts_pair.html',
                         username=session['username'],
                         pair_id=pair_id,
                         pair_info=pair_info)

@app.route('/stt/pair/<pair_id>')
@login_required
@service_required('stt')
def stt_language_pair(pair_id):
    """STT Language Pair Conversion Page"""
    pair_info = LanguagePairService.get_pair_info('stt', pair_id)
    if not pair_info:
        flash('Invalid language pair', 'error')
        return redirect(url_for('stt'))

    return render_template('stt_pair.html',
                         username=session['username'],
                         pair_id=pair_id,
                         pair_info=pair_info)

@app.route('/api/tts/pair/<pair_id>/convert', methods=['POST'])
@api_login_required
@api_service_required('tts')
def api_tts_pair_convert(pair_id):
    """Convert text using specific language pair"""
    try:
        data = request.get_json()
        text = data.get('text', '').strip()
        output_format = data.get('output_format', 'mp3')

        if not text:
            return jsonify({'error': 'Text is required'}), 400

        # Perform language pair conversion
        result = LanguagePairService.tts_convert_pair(text, pair_id, output_format)

        if result['success']:
            try:
                # Save conversion to database
                user_id = session['user_id']
                conversion_data = {
                    'user_id': user_id,
                    'service_type': 'tts_pair',
                    'input_text': text,
                    'source_language': result['source_language'],
                    'target_languages': result['target_language'],
                    'output_format': output_format,
                    'file_size': result['audio']['file_size'],
                    'created_at': datetime.utcnow().isoformat(),
                    'pair_id': pair_id
                }

                conversion_id = db.add_conversion(conversion_data)
                result['conversion_id'] = conversion_id

                return jsonify(result)
            except Exception as db_error:
                print(f"Database error in TTS pair: {db_error}")
                # Still return the result even if database save fails
                return jsonify(result)
        else:
            return jsonify(result), 500

    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/tts/pair/<pair_id>/convert/file', methods=['POST'])
@api_login_required
@api_service_required('tts')
def api_tts_pair_convert_file(pair_id):
    """Convert file text using specific language pair"""
    try:
        if 'file' not in request.files:
            return jsonify({'error': 'No file provided'}), 400

        file = request.files['file']
        if file.filename == '':
            return jsonify({'error': 'No file selected'}), 400

        output_format = request.form.get('output_format', 'mp3')

        # Save uploaded file
        file_id = str(uuid.uuid4())
        filename = f"{file_id}_{file.filename}"
        file_path = os.path.join(Config.UPLOAD_FOLDER, filename)
        file.save(file_path)

        # Perform language pair conversion
        result = LanguagePairService.tts_file_convert_pair(file_path, pair_id, output_format)

        if result['success']:
            try:
                # Save conversion to database
                user_id = session['user_id']
                conversion_data = {
                    'user_id': user_id,
                    'service_type': 'tts_pair_file',
                    'input_text': result['original_text'][:500],  # Truncate for database
                    'source_language': result['source_language'],
                    'target_languages': result['target_language'],
                    'output_format': output_format,
                    'file_size': result['audio']['file_size'],
                    'created_at': datetime.utcnow().isoformat(),
                    'pair_id': pair_id,
                    'original_filename': file.filename
                }

                conversion_id = db.add_conversion(conversion_data)
                result['conversion_id'] = conversion_id

                # Clean up uploaded file
                try:
                    os.remove(file_path)
                except:
                    pass

                return jsonify(result)
            except Exception as db_error:
                print(f"Database error in file upload: {db_error}")
                # Still return the result even if database save fails
                try:
                    os.remove(file_path)
                except:
                    pass
                return jsonify(result)
        else:
            # Clean up uploaded file on error
            try:
                os.remove(file_path)
            except:
                pass
            return jsonify(result), 500

    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/stt/pair/<pair_id>/convert', methods=['POST'])
@api_login_required
@api_service_required('stt')
def api_stt_pair_convert(pair_id):
    """Convert speech using specific language pair"""
    try:
        if 'audio' not in request.files:
            return jsonify({'error': 'No audio file provided'}), 400

        audio_file = request.files['audio']
        if audio_file.filename == '':
            return jsonify({'error': 'No file selected'}), 400

        # Save uploaded file
        file_id = str(uuid.uuid4())
        filename = f"{file_id}_{audio_file.filename}"
        file_path = os.path.join(Config.UPLOAD_FOLDER, filename)
        audio_file.save(file_path)

        # Perform language pair conversion
        result = LanguagePairService.stt_convert_pair(file_path, pair_id)

        if result['success']:
            try:
                # Save conversion to database
                user_id = session['user_id']
                conversion_data = {
                    'user_id': user_id,
                    'service_type': 'stt_pair',
                    'source_language': result['source_language'],
                    'target_languages': result['target_language'],
                    'transcribed_text': result['translated_text'],
                    'created_at': datetime.utcnow().isoformat(),
                    'pair_id': pair_id
                }

                conversion_id = db.add_conversion(conversion_data)
                result['conversion_id'] = conversion_id

                # Clean up uploaded file
                try:
                    os.remove(file_path)
                except:
                    pass

                return jsonify(result)
            except Exception as db_error:
                print(f"Database error in STT pair: {db_error}")
                # Still return the result even if database save fails
                try:
                    os.remove(file_path)
                except:
                    pass
                return jsonify(result)
        else:
            # Clean up uploaded file on error
            try:
                os.remove(file_path)
            except:
                pass
            return jsonify(result), 500

    except Exception as e:
        return jsonify({'error': str(e)}), 500

# Public API endpoints for homepage demo (no login required)
@app.route('/api/demo/tts/convert', methods=['POST'])
def api_demo_tts_convert():
    """Public TTS conversion with single language pair support for homepage demo"""
    try:
        data = request.get_json()

        text = data.get('text', '').strip()
        source_language = data.get('source_language', 'auto')
        target_language = data.get('target_language', 'en')  # Single target language
        output_format = data.get('output_format', 'mp3')

        if not text:
            return jsonify({'error': 'Text is required'}), 400

        if len(text) > Config.MAX_TEXT_LENGTH:
            return jsonify({'error': f'Text too long. Maximum {Config.MAX_TEXT_LENGTH} characters allowed'}), 400

        # Generate session ID for tracking
        session_id = request.cookies.get('demo_session_id')
        if not session_id:
            import uuid
            session_id = str(uuid.uuid4())

        # Use enhanced TTS service with single language pair
        results = EnhancedTTSService.text_to_speech_with_translation(
            text, source_language, [target_language], output_format
        )

        # Track demo activity
        db.create_demo_activity(
            session_id=session_id,
            conversion_type='tts_pair',
            input_text=text[:100] + '...' if len(text) > 100 else text,
            output_filename=f'tts_{source_language}_to_{target_language}.{output_format}',
            language=f"{source_language}->{target_language}"
        )

        # Return the translated audio if available, otherwise original
        audio_to_return = None
        download_name = None

        # Prefer translation if available and different from source
        if 'translations' in results and target_language in results['translations']:
            translation = results['translations'][target_language]
            if translation.get('audio'):
                audio_info = translation['audio']
                audio_to_return = audio_info['file_path']
                download_name = audio_info['original_filename']
        # Fallback to original if no translation or same language
        elif 'original' in results and results['original'].get('audio'):
            audio_info = results['original']['audio']
            audio_to_return = audio_info['file_path']
            download_name = audio_info['original_filename']

        if audio_to_return and os.path.exists(audio_to_return):
            response = send_file(
                audio_to_return,
                as_attachment=True,
                download_name=download_name,
                mimetype=f'audio/{output_format}'
            )

            # Set session cookie for tracking
            response.set_cookie('demo_session_id', session_id, max_age=86400*7)  # 7 days

            return response
        else:
            return jsonify({'error': 'No audio file was generated'}), 500

    except Exception as e:
        return jsonify({'error': f'TTS language pair conversion failed: {str(e)}'}), 500

@app.route('/api/demo/stt/convert', methods=['POST'])
def api_demo_stt_convert():
    """Public STT conversion with single language pair support for homepage demo"""
    try:
        if 'audio' not in request.files:
            return jsonify({'error': 'No audio file provided'}), 400

        audio_file = request.files['audio']
        source_language = request.form.get('source_language', 'auto')
        target_language = request.form.get('target_language', 'en')  # Single target language

        if audio_file.filename == '':
            return jsonify({'error': 'No audio file selected'}), 400

        # Validate file type
        if not FileService.allowed_file(audio_file.filename, 'audio'):
            return jsonify({'error': 'Invalid audio file format'}), 400

        # Generate session ID for tracking
        session_id = request.cookies.get('demo_session_id')
        if not session_id:
            import uuid
            session_id = str(uuid.uuid4())

        # Save uploaded file temporarily
        file_content = audio_file.read()
        if len(file_content) == 0:
            return jsonify({'error': 'Audio file is empty'}), 400

        # Save to temporary location
        temp_filename = f"temp_{os.urandom(8).hex()}_{audio_file.filename}"
        temp_path = os.path.join(Config.UPLOAD_FOLDER, 'audio', temp_filename)

        with open(temp_path, 'wb') as f:
            f.write(file_content)

        try:
            # Use enhanced STT service with single language pair
            results = EnhancedSTTService.speech_to_text_with_translation(
                temp_path, source_language, [target_language]
            )

            # Track demo activity
            original_lang = results['original']['language']
            db.create_demo_activity(
                session_id=session_id,
                conversion_type='stt_pair',
                input_filename=audio_file.filename,
                output_filename=f"stt_{source_language}_to_{target_language}.txt",
                language=f"{source_language}->{target_language}"
            )

            # Clean up temporary files
            if os.path.exists(temp_path):
                os.unlink(temp_path)

            # Prepare response with original and single translation
            response_data = {
                'success': True,
                'original': results['original'],
                'translation': None
            }

            # Add translation if available and different from source
            if 'translations' in results and target_language in results['translations']:
                translation = results['translations'][target_language]
                if translation.get('text') and not translation.get('error'):
                    response_data['translation'] = {
                        'language': target_language,
                        'text': translation['text']
                    }

            response = jsonify(response_data)

            # Set session cookie for tracking
            response.set_cookie('demo_session_id', session_id, max_age=86400*7)  # 7 days

            return response

        except Exception as e:
            # Clean up on error
            if os.path.exists(temp_path):
                os.unlink(temp_path)
            raise e

    except Exception as e:
        return jsonify({'error': f'STT language pair conversion failed: {str(e)}'}), 500

@app.route('/api/demo/activity', methods=['GET'])
def api_get_demo_activity():
    """Get recent demo activity"""
    try:
        limit = int(request.args.get('limit', 5))
        if limit > 20:  # Max limit to prevent abuse
            limit = 20

        activities = db.get_recent_demo_activity(limit)
        return jsonify({'activities': activities})

    except Exception as e:
        return jsonify({'error': f'Failed to get demo activity: {str(e)}'}), 500

if __name__ == '__main__':
    # Create templates directory if it doesn't exist
    os.makedirs('templates', exist_ok=True)
    os.makedirs('static', exist_ok=True)
    
    app.run(debug=False, use_reloader=False, host='0.0.0.0', port=Config.FLASK_PORT)
