"""
Language Pair Service Module
Provides direct conversion between specific language pairs without using the main translation interface
"""

import os
import uuid
from datetime import datetime
from services import TTSService, STTService, FileService
from translation_service import TranslationService
from config import Config

class LanguagePairService:
    """Service for direct language pair conversions"""
    
    # Supported language pairs
    SUPPORTED_PAIRS = {
        'tts': {
            # English to other languages
            'en-es': {'source': 'en', 'target': 'es', 'name': 'English → Spanish'},
            'en-fr': {'source': 'en', 'target': 'fr', 'name': 'English → French'},
            'en-de': {'source': 'en', 'target': 'de', 'name': 'English → German'},
            'en-zh': {'source': 'en', 'target': 'zh', 'name': 'English → Chinese'},
            'en-ja': {'source': 'en', 'target': 'ja', 'name': 'English → Japanese'},
            'en-pt': {'source': 'en', 'target': 'pt', 'name': 'English → Portuguese'},
            'en-ru': {'source': 'en', 'target': 'ru', 'name': 'English → Russian'},
            'en-ar': {'source': 'en', 'target': 'ar', 'name': 'English → Arabic'},
            'en-it': {'source': 'en', 'target': 'it', 'name': 'English → Italian'},
            'en-ko': {'source': 'en', 'target': 'ko', 'name': 'English → Korean'},
            'en-hi': {'source': 'en', 'target': 'hi', 'name': 'English → Hindi'},
            'en-th': {'source': 'en', 'target': 'th', 'name': 'English → Thai'},
            'en-vi': {'source': 'en', 'target': 'vi', 'name': 'English → Vietnamese'},
            'en-nl': {'source': 'en', 'target': 'nl', 'name': 'English → Dutch'},
            'en-sv': {'source': 'en', 'target': 'sv', 'name': 'English → Swedish'},
            'en-no': {'source': 'en', 'target': 'no', 'name': 'English → Norwegian'},
            'en-da': {'source': 'en', 'target': 'da', 'name': 'English → Danish'},
            'en-fi': {'source': 'en', 'target': 'fi', 'name': 'English → Finnish'},
            'en-pl': {'source': 'en', 'target': 'pl', 'name': 'English → Polish'},
            'en-tr': {'source': 'en', 'target': 'tr', 'name': 'English → Turkish'},

            # Other languages to English
            'es-en': {'source': 'es', 'target': 'en', 'name': 'Spanish → English'},
            'fr-en': {'source': 'fr', 'target': 'en', 'name': 'French → English'},
            'de-en': {'source': 'de', 'target': 'en', 'name': 'German → English'},
            'zh-en': {'source': 'zh', 'target': 'en', 'name': 'Chinese → English'},
            'ja-en': {'source': 'ja', 'target': 'en', 'name': 'Japanese → English'},
            'pt-en': {'source': 'pt', 'target': 'en', 'name': 'Portuguese → English'},
            'ru-en': {'source': 'ru', 'target': 'en', 'name': 'Russian → English'},
            'ar-en': {'source': 'ar', 'target': 'en', 'name': 'Arabic → English'},
            'it-en': {'source': 'it', 'target': 'en', 'name': 'Italian → English'},
            'ko-en': {'source': 'ko', 'target': 'en', 'name': 'Korean → English'},

            # Popular cross-language pairs
            'es-fr': {'source': 'es', 'target': 'fr', 'name': 'Spanish → French'},
            'fr-es': {'source': 'fr', 'target': 'es', 'name': 'French → Spanish'},
            'es-pt': {'source': 'es', 'target': 'pt', 'name': 'Spanish → Portuguese'},
            'pt-es': {'source': 'pt', 'target': 'es', 'name': 'Portuguese → Spanish'},
            'de-fr': {'source': 'de', 'target': 'fr', 'name': 'German → French'},
            'fr-de': {'source': 'fr', 'target': 'de', 'name': 'French → German'},
            'zh-ja': {'source': 'zh', 'target': 'ja', 'name': 'Chinese → Japanese'},
            'ja-zh': {'source': 'ja', 'target': 'zh', 'name': 'Japanese → Chinese'},
        },
        'stt': {
            # English to other languages
            'en-es': {'source': 'en', 'target': 'es', 'name': 'English → Spanish'},
            'en-fr': {'source': 'en', 'target': 'fr', 'name': 'English → French'},
            'en-de': {'source': 'en', 'target': 'de', 'name': 'English → German'},
            'en-zh': {'source': 'en', 'target': 'zh', 'name': 'English → Chinese'},
            'en-ja': {'source': 'en', 'target': 'ja', 'name': 'English → Japanese'},
            'en-pt': {'source': 'en', 'target': 'pt', 'name': 'English → Portuguese'},
            'en-ru': {'source': 'en', 'target': 'ru', 'name': 'English → Russian'},
            'en-ar': {'source': 'en', 'target': 'ar', 'name': 'English → Arabic'},
            'en-it': {'source': 'en', 'target': 'it', 'name': 'English → Italian'},
            'en-ko': {'source': 'en', 'target': 'ko', 'name': 'English → Korean'},
            'en-hi': {'source': 'en', 'target': 'hi', 'name': 'English → Hindi'},
            'en-th': {'source': 'en', 'target': 'th', 'name': 'English → Thai'},
            'en-vi': {'source': 'en', 'target': 'vi', 'name': 'English → Vietnamese'},
            'en-nl': {'source': 'en', 'target': 'nl', 'name': 'English → Dutch'},
            'en-tr': {'source': 'en', 'target': 'tr', 'name': 'English → Turkish'},

            # Auto-detect to various languages
            'auto-es': {'source': 'auto', 'target': 'es', 'name': 'Auto-detect → Spanish'},
            'auto-fr': {'source': 'auto', 'target': 'fr', 'name': 'Auto-detect → French'},
            'auto-en': {'source': 'auto', 'target': 'en', 'name': 'Auto-detect → English'},
            'auto-de': {'source': 'auto', 'target': 'de', 'name': 'Auto-detect → German'},
            'auto-zh': {'source': 'auto', 'target': 'zh', 'name': 'Auto-detect → Chinese'},
            'auto-ja': {'source': 'auto', 'target': 'ja', 'name': 'Auto-detect → Japanese'},
            'auto-pt': {'source': 'auto', 'target': 'pt', 'name': 'Auto-detect → Portuguese'},
            'auto-ru': {'source': 'auto', 'target': 'ru', 'name': 'Auto-detect → Russian'},
            'auto-ar': {'source': 'auto', 'target': 'ar', 'name': 'Auto-detect → Arabic'},
            'auto-it': {'source': 'auto', 'target': 'it', 'name': 'Auto-detect → Italian'},
            'auto-ko': {'source': 'auto', 'target': 'ko', 'name': 'Auto-detect → Korean'},
            'auto-hi': {'source': 'auto', 'target': 'hi', 'name': 'Auto-detect → Hindi'},

            # Other specific pairs
            'es-en': {'source': 'es', 'target': 'en', 'name': 'Spanish → English'},
            'fr-en': {'source': 'fr', 'target': 'en', 'name': 'French → English'},
            'de-en': {'source': 'de', 'target': 'en', 'name': 'German → English'},
            'zh-en': {'source': 'zh', 'target': 'en', 'name': 'Chinese → English'},
            'ja-en': {'source': 'ja', 'target': 'en', 'name': 'Japanese → English'},
            'pt-en': {'source': 'pt', 'target': 'en', 'name': 'Portuguese → English'},
            'ru-en': {'source': 'ru', 'target': 'en', 'name': 'Russian → English'},
        }
    }
    
    @classmethod
    def get_supported_pairs(cls, service_type):
        """Get supported language pairs for a service type"""
        return cls.SUPPORTED_PAIRS.get(service_type, {})
    
    @classmethod
    def is_valid_pair(cls, service_type, pair_id):
        """Check if a language pair is valid"""
        return pair_id in cls.SUPPORTED_PAIRS.get(service_type, {})
    
    @classmethod
    def get_pair_info(cls, service_type, pair_id):
        """Get information about a language pair"""
        return cls.SUPPORTED_PAIRS.get(service_type, {}).get(pair_id)
    
    @staticmethod
    def tts_convert_pair(text, pair_id, output_format='mp3'):
        """
        Convert text to speech with direct language pair translation
        Returns only the target language output
        """
        try:
            # Get pair information
            pair_info = LanguagePairService.get_pair_info('tts', pair_id)
            if not pair_info:
                raise ValueError(f"Invalid language pair: {pair_id}")
            
            source_lang = pair_info['source']
            target_lang = pair_info['target']
            
            # Initialize translation service
            translation_service = TranslationService()
            
            # Translate text to target language
            translation_result = translation_service.translate(text, target_lang, source_lang)
            translated_text = translation_result['text']
            
            if not translated_text:
                raise ValueError("Translation failed")
            
            # Convert translated text to speech
            audio_file_path = TTSService.text_to_speech(translated_text, target_lang, output_format)

            # Read audio file and encode as base64
            import base64
            with open(audio_file_path, 'rb') as audio_file:
                audio_data = base64.b64encode(audio_file.read()).decode('utf-8')

            # Get file size
            file_size = os.path.getsize(audio_file_path)

            # Clean up temporary file
            try:
                os.remove(audio_file_path)
            except:
                pass

            # Create audio result dictionary
            audio_result = {
                'audio_data': audio_data,
                'format': output_format,
                'file_size': file_size
            }

            # Return result with pair information
            return {
                'success': True,
                'pair_id': pair_id,
                'pair_name': pair_info['name'],
                'source_language': source_lang,
                'target_language': target_lang,
                'original_text': text,
                'translated_text': translated_text,
                'audio': audio_result,
                'translation_method': translation_result.get('method', 'Google Translate')
            }
            
        except Exception as e:
            return {
                'success': False,
                'error': str(e),
                'pair_id': pair_id
            }
    
    @staticmethod
    def stt_convert_pair(audio_path, pair_id):
        """
        Convert speech to text with direct language pair translation
        Returns only the target language output
        """
        try:
            # Get pair information
            pair_info = LanguagePairService.get_pair_info('stt', pair_id)
            if not pair_info:
                raise ValueError(f"Invalid language pair: {pair_id}")
            
            source_lang = pair_info['source']
            target_lang = pair_info['target']
            
            # Convert speech to text
            stt_result = STTService.speech_to_text(audio_path, source_lang)
            original_text = stt_result['text']
            detected_language = stt_result['language']
            
            if not original_text:
                raise ValueError("Speech recognition failed")
            
            # If target language is same as detected language, no translation needed
            if target_lang == detected_language:
                return {
                    'success': True,
                    'pair_id': pair_id,
                    'pair_name': pair_info['name'],
                    'source_language': detected_language,
                    'target_language': target_lang,
                    'original_text': original_text,
                    'translated_text': original_text,
                    'translation_method': 'No translation needed'
                }
            
            # Initialize translation service
            translation_service = TranslationService()
            
            # Translate to target language
            translation_result = translation_service.translate(original_text, target_lang, detected_language)
            translated_text = translation_result['text']
            
            if not translated_text:
                raise ValueError("Translation failed")
            
            return {
                'success': True,
                'pair_id': pair_id,
                'pair_name': pair_info['name'],
                'source_language': detected_language,
                'target_language': target_lang,
                'original_text': original_text,
                'translated_text': translated_text,
                'translation_method': translation_result.get('method', 'Google Translate')
            }
            
        except Exception as e:
            return {
                'success': False,
                'error': str(e),
                'pair_id': pair_id
            }
    
    @staticmethod
    def tts_file_convert_pair(file_path, pair_id, output_format='mp3'):
        """
        Convert file text to speech with direct language pair translation
        """
        try:
            # Extract text from file
            text = FileService.extract_text_from_file(file_path)
            if not text:
                raise ValueError("Could not extract text from file")
            
            # Use regular TTS pair conversion
            return LanguagePairService.tts_convert_pair(text, pair_id, output_format)
            
        except Exception as e:
            return {
                'success': False,
                'error': str(e),
                'pair_id': pair_id
            }
    
    @staticmethod
    def get_language_name(lang_code):
        """Get human-readable language name"""
        language_names = {
            'en': 'English',
            'es': 'Spanish',
            'fr': 'French',
            'de': 'German',
            'zh': 'Chinese',
            'ja': 'Japanese',
            'pt': 'Portuguese',
            'ru': 'Russian',
            'ar': 'Arabic',
            'auto': 'Auto-detect'
        }
        return language_names.get(lang_code, lang_code.upper())
