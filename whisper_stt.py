"""
Enhanced Whisper STT with multiple model sizes
"""

try:
    import whisper
    HAS_WHISPER = True
except ImportError:
    HAS_WHISPER = False
    print("[WARN] Local Whisper library not found. Falling back to Cloud-based STT.")

import numpy as np
import soundfile as sf
import tempfile
import os
from typing import Tuple, Optional


class WhisperSTT:
    """Speech-to-Text using OpenAI Whisper with model selection"""
    
    LANGUAGE_CODES = {
        "en": "english",
        "hi": "hindi",
        "mr": "marathi"
    }
    
    AVAILABLE_MODELS = ["tiny", "base", "small", "medium", "large"]
    
    def __init__(self, model_size: str = "base"):
        """
        Initialize Whisper STT
        
        Args:
            model_size: Model size (tiny, base, small, medium, large)
        """
        if model_size not in self.AVAILABLE_MODELS:
            print(f"Warning: {model_size} not in available models. Using 'base'")
            model_size = "base"
            
        self.model_size = model_size
        self.sample_rate = 16000
        self.model = None
        print(f"Whisper STT initialized with model: {model_size}")
    
    def load_model(self):
        """Load Whisper model (lazy loading)"""
        if not HAS_WHISPER:
            raise ImportError("Local Whisper library is not installed. Please switch to 'Groq Whisper' or 'Reverie' in the application settings.")
            
        if self.model is None:
            print(f"Loading Whisper '{self.model_size}' model...")
            self.model = whisper.load_model(self.model_size)
            print(f"✓ Whisper '{self.model_size}' loaded")
    
    def transcribe_audio_file(self, audio_file_path: str, language: str = "hi") -> Tuple[str, float, str]:
        """
        Transcribe audio file to text
        
        Args:
            audio_file_path: Path to audio file
            language: Language code (en, hi, mr)
        
        Returns:
            Tuple of (transcribed_text, confidence, detected_language)
        """
        self.load_model()
        lang_name = self.LANGUAGE_CODES.get(language, language)
        
        print(f"🎤 Transcribing: {audio_file_path}")
        print(f"   Language: {lang_name}")
        
        try:
            # Check file exists and has content
            if not os.path.exists(audio_file_path):
                print(f"❌ Audio file not found: {audio_file_path}")
                return "", 0.0, language
            
            file_size = os.path.getsize(audio_file_path)
            print(f"   File size: {file_size} bytes")
            
            if file_size < 100:
                print("❌ Audio file too small")
                return "", 0.0, language
            
            # Use Whisper's built-in audio loading (handles many formats including WebM)
            try:
                audio = whisper.load_audio(audio_file_path)
                duration = len(audio) / 16000  # Whisper uses 16kHz
                print(f"   Duration: {duration:.2f}s")
                
                if duration < 0.3:
                    print("⚠️ Audio very short, but attempting transcription...")
            except Exception as e:
                print(f"⚠️ Could not load with whisper.load_audio: {e}")
                print("   Trying direct transcription...")
            
            # Transcribe with Whisper
            print("   Running Whisper transcription...")
            result = self.model.transcribe(
                audio_file_path,
                language=lang_name,
                fp16=False,
                verbose=False
            )
            
            text = result["text"].strip()
            
            # Calculate confidence
            segments = result.get("segments", [])
            if segments:
                confidences = [1.0 - seg.get("no_speech_prob", 0) for seg in segments]
                avg_confidence = np.mean(confidences)
            else:
                avg_confidence = 0.5
            
            detected_lang = result.get("language", language)
            
            if text:
                print(f"✓ Transcribed: '{text[:80]}...' (conf: {avg_confidence:.2f})")
            else:
                print(f"⚠️ No text transcribed (no_speech_prob may be high)")
                # Check segments for debugging
                if segments:
                    for i, seg in enumerate(segments[:3]):
                        print(f"   Segment {i}: no_speech_prob={seg.get('no_speech_prob', 'N/A')}")
            
            return text, float(avg_confidence), detected_lang
            
        except Exception as e:
            print(f"❌ Transcription failed: {e}")
            raise e


# Global Whisper instances for each model size
_whisper_instances = {}


def get_whisper_instance(model_size: str = "base") -> WhisperSTT:
    """Get or create Whisper instance for specific model size"""
    global _whisper_instances
    if model_size not in _whisper_instances:
        _whisper_instances[model_size] = WhisperSTT(model_size)
    return _whisper_instances[model_size]


if __name__ == "__main__":
    print("=== Whisper STT Test ===")
    print(f"Available models: {WhisperSTT.AVAILABLE_MODELS}")
    stt = WhisperSTT(model_size="base")
    print("✓ Whisper initialized!")
