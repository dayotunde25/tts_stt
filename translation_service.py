import os
import json
import time
import hashlib
import tempfile
import warnings
from typing import Dict, List, Optional, Tuple
from googletrans import Translator
# import torch
# from transformers import T5ForConditionalGeneration, T5Tokenizer
# from optimum.onnxruntime import ORTModelForSeq2SeqLM
import redis
from config import Config

# Suppress warnings
warnings.filterwarnings("ignore", category=UserWarning)
warnings.filterwarnings("ignore", category=FutureWarning)

class TranslationCache:
    """Redis-based caching for translations"""
    
    def __init__(self):
        self.redis_client = None
        self.use_redis = False
        self._init_redis()
    
    def _init_redis(self):
        """Initialize Redis connection"""
        try:
            self.redis_client = redis.Redis(
                host='localhost', 
                port=6379, 
                db=0, 
                decode_responses=True,
                socket_connect_timeout=2,
                socket_timeout=2
            )
            # Test connection
            self.redis_client.ping()
            self.use_redis = True
            print("✅ Redis cache initialized successfully")
        except Exception as e:
            print(f"⚠️  Redis not available, using in-memory cache: {str(e)}")
            self.use_redis = False
            self._memory_cache = {}
    
    def _get_cache_key(self, text: str, source_lang: str, target_lang: str) -> str:
        """Generate cache key for translation"""
        content = f"{text}:{source_lang}:{target_lang}"
        return f"translation:{hashlib.md5(content.encode()).hexdigest()}"
    
    def get(self, text: str, source_lang: str, target_lang: str) -> Optional[str]:
        """Get cached translation"""
        key = self._get_cache_key(text, source_lang, target_lang)
        
        if self.use_redis:
            try:
                return self.redis_client.get(key)
            except:
                return None
        else:
            return self._memory_cache.get(key)
    
    def set(self, text: str, source_lang: str, target_lang: str, translation: str, ttl: int = 3600):
        """Cache translation"""
        key = self._get_cache_key(text, source_lang, target_lang)
        
        if self.use_redis:
            try:
                self.redis_client.setex(key, ttl, translation)
            except:
                pass
        else:
            self._memory_cache[key] = translation

class ONNXFlanT5Translator:
    """ONNX-optimized Flan-T5 translator for fallback"""
    
    def __init__(self):
        self.model = None
        self.tokenizer = None
        self.model_name = "google/flan-t5-base"
        self.onnx_model_path = os.path.join("models", "onnx", "flan-t5-base")
        self.is_loaded = False
        
    def _download_and_convert_model(self):
        """Download and convert Flan-T5 to ONNX format"""
        try:
            # Create models directory
            os.makedirs(self.onnx_model_path, exist_ok=True)

            model_to_convert = Config.LOCAL_MODEL_PATH or self.model_name
            
            print(f"📥 Loading model from {model_to_convert}...")

            # Load the original model and tokenizer
            model = T5ForConditionalGeneration.from_pretrained(model_to_convert)
            tokenizer = T5Tokenizer.from_pretrained(model_to_convert)
            
            print("🔄 Converting to ONNX format...")
            
            # Convert to ONNX
            onnx_model = ORTModelForSeq2SeqLM.from_pretrained(
                model_to_convert, 
                from_transformers=True,
                export=True
            )
            
            # Save ONNX model and tokenizer
            onnx_model.save_pretrained(self.onnx_model_path)
            tokenizer.save_pretrained(self.onnx_model_path)
            
            print("✅ ONNX model conversion completed")
            return True
            
        except Exception as e:
            print(f"❌ Failed to download/convert model: {str(e)}")
            return False
    
    def load_model(self):
        """Load ONNX model for inference"""
        if self.is_loaded:
            return True
            
        try:
            # Check if ONNX model exists, if not download and convert
            if not os.path.exists(os.path.join(self.onnx_model_path, "decoder_model.onnx")):
                if not self._download_and_convert_model():
                    return False
            
            print("🔄 Loading ONNX Flan-T5 model...")
            
            # Load ONNX model and tokenizer
            self.model = ORTModelForSeq2SeqLM.from_pretrained(self.onnx_model_path)
            self.tokenizer = T5Tokenizer.from_pretrained(self.onnx_model_path)
            
            self.is_loaded = True
            print("✅ ONNX Flan-T5 model loaded successfully")
            return True
            
        except Exception as e:
            print(f"❌ Failed to load ONNX model: {str(e)}")
            return False
    
    def translate(self, text: str, target_language: str) -> str:
        """Translate text using ONNX Flan-T5"""
        if not self.is_loaded:
            if not self.load_model():
                raise Exception("ONNX model not available")
        
        try:
            # Format prompt for translation
            prompt = f"Translate to {target_language}: {text}"
            
            # Tokenize input
            inputs = self.tokenizer(prompt, return_tensors="pt", max_length=512, truncation=True)
            
            # Generate translation
            with torch.no_grad():
                outputs = self.model.generate(
                    **inputs,
                    max_length=512,
                    num_beams=4,
                    early_stopping=True,
                    temperature=0.7
                )
            
            # Decode output
            translation = self.tokenizer.decode(outputs[0], skip_special_tokens=True)
            
            return translation.strip()
            
        except Exception as e:
            raise Exception(f"ONNX translation failed: {str(e)}")

class TranslationService:
    """Hybrid translation service with online primary and ONNX fallback"""
    
    def __init__(self):
        self.google_translator = Translator()
        # self.onnx_translator = ONNXFlanT5Translator()  # Disabled for now
        self.onnx_translator = None
        self.cache = TranslationCache()
        
        # Language mapping for different services
        self.language_mapping = {
            'en': {'google': 'en', 'flan': 'English'},
            'es': {'google': 'es', 'flan': 'Spanish'},
            'fr': {'google': 'fr', 'flan': 'French'},
            'de': {'google': 'de', 'flan': 'German'},
            'zh': {'google': 'zh', 'flan': 'Chinese'},
            'ja': {'google': 'ja', 'flan': 'Japanese'},
            'pt': {'google': 'pt', 'flan': 'Portuguese'},
            'ru': {'google': 'ru', 'flan': 'Russian'},
            'ar': {'google': 'ar', 'flan': 'Arabic'},
            'ha': {'google': 'ha', 'flan': 'Hausa'},
            'it': {'google': 'it', 'flan': 'Italian'}
        }
    
    def _detect_language(self, text: str) -> str:
        """Detect source language of text"""
        try:
            detection = self.google_translator.detect(text)
            return detection.lang
        except Exception as e:
            print(f"Language detection failed: {str(e)}")
            return 'en'  # Default to English
    
    def _translate_with_google(self, text: str, target_lang: str, source_lang: str = 'auto') -> str:
        """Translate using Google Translate API"""
        try:
            google_target = self.language_mapping.get(target_lang, {}).get('google', target_lang)
            
            # Fix source language parameter
            src_param = None if source_lang == 'auto' else source_lang

            result = self.google_translator.translate(
                text,
                src=src_param,
                dest=google_target
            )

            if result and result.text:
                return result.text
            else:
                raise Exception(f"Google Translate returned empty result: {result}")
            
        except Exception as e:
            raise Exception(f"Google Translate failed: {str(e)}")
    
    def _translate_with_onnx(self, text: str, target_lang: str) -> str:
        """Translate using ONNX Flan-T5 fallback"""
        try:
            flan_target = self.language_mapping.get(target_lang, {}).get('flan', target_lang)
            return self.onnx_translator.translate(text, flan_target)
        except Exception as e:
            raise Exception(f"ONNX translation failed: {str(e)}")
    
    def translate(self, text: str, target_lang: str, source_lang: str = 'auto') -> Dict:
        """
        Translate text with hybrid approach
        Returns: {'text': translated_text, 'source_lang': detected_lang, 'method': 'google'|'onnx'}
        """
        if not text.strip():
            raise ValueError("Text cannot be empty")
        
        if target_lang not in self.language_mapping:
            raise ValueError(f"Unsupported target language: {target_lang}")
        
        # Check cache first
        detected_source = source_lang
        if source_lang == 'auto':
            detected_source = self._detect_language(text)
        
        cached_result = self.cache.get(text, detected_source, target_lang)
        if cached_result:
            return {
                'text': cached_result,
                'source_lang': detected_source,
                'method': 'cache'
            }
        
        # Try Google Translate first
        try:
            translation = self._translate_with_google(text, target_lang, source_lang)
            
            # Cache the result
            self.cache.set(text, detected_source, target_lang, translation)
            
            return {
                'text': translation,
                'source_lang': detected_source,
                'method': 'google'
            }
            
        except Exception as google_error:
            print(f"⚠️  Google Translate failed: {str(google_error)}")
            print("🔄 Falling back to ONNX Flan-T5...")
            
            # ONNX Fallback disabled for now
            raise Exception(f"Translation failed: {str(google_error)}")
    
    def translate_to_multiple_languages(self, text: str, target_languages: List[str], source_lang: str = 'auto') -> Dict[str, Dict]:
        """Translate text to multiple languages"""
        results = {}
        
        for target_lang in target_languages:
            try:
                result = self.translate(text, target_lang, source_lang)
                results[target_lang] = result
            except Exception as e:
                results[target_lang] = {
                    'text': f"Translation failed: {str(e)}",
                    'source_lang': source_lang,
                    'method': 'error'
                }
        
        return results
    
    def get_supported_languages(self) -> Dict[str, str]:
        """Get list of supported languages"""
        return {code: Config.SUPPORTED_LANGUAGES[code] for code in self.language_mapping.keys()}
