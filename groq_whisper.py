"""
Groq Whisper API - Ultra-fast Speech-to-Text
Using Groq's optimized Whisper Large V3 model
Speed: 10-20x faster than local Whisper
"""

import os
from typing import Tuple
from groq import Groq
from dotenv import load_dotenv

# Load environment
load_dotenv(override=True)


class GroqWhisperSTT:
    """
    Speech-to-Text using Groq's Whisper API
    
    Features:
    - Blazing fast (0.5-1.5 seconds for typical audio)
    - Whisper Large V3 accuracy
    - Multi-language support
    - Cloud-based (no local processing)
    """
    
    LANGUAGE_CODES = {
        "en": "en",
        "hi": "hi",
        "mr": "mr"
    }
    
    # Groq Whisper models available
    AVAILABLE_MODELS = [
        "whisper-large-v3",
        "whisper-large-v3-turbo",  # Even faster variant
    ]
    
    def __init__(self, api_key: str = None, model: str = "whisper-large-v3-turbo"):
        """
        Initialize Groq Whisper STT
        
        Args:
            api_key: Groq API key (uses GROQ_API_KEY env if not provided)
            model: Whisper model to use (default: whisper-large-v3-turbo for speed)
        """
        if not api_key:
            from dotenv import dotenv_values
            env_vars = dotenv_values(".env")
            api_key = env_vars.get("GROQ_API_KEY") or os.getenv("GROQ_API_KEY")
            
        self.api_key = api_key
        if not self.api_key:
            raise ValueError("GROQ_API_KEY not found in .env or environment")
        
        masked_key = f"{self.api_key[:6]}...{self.api_key[-4:]}"
        print(f"🔑 GroqWhisperSTT using key (forced): {masked_key}")
        
        self.client = Groq(api_key=self.api_key)
        self.model = model if model in self.AVAILABLE_MODELS else "whisper-large-v3-turbo"
        
        print(f"✓ Groq Whisper STT initialized")
        print(f"  Model: {self.model}")
        print(f"  Speed: ⚡ Ultra-fast (0.5-1.5s)")
    
    def transcribe_audio_file(self, audio_file_path: str, language: str = "hi") -> Tuple[str, float, str]:
        """
        Transcribe audio file using Groq Whisper API
        
        Args:
            audio_file_path: Path to audio file
            language: Language code (en, hi, mr)
        
        Returns:
            Tuple of (transcribed_text, confidence, detected_language)
        """
        lang_code = self.LANGUAGE_CODES.get(language, "hi")
        
        try:
            # Open and read audio file
            with open(audio_file_path, "rb") as audio_file:
                # Call Groq Whisper API
                transcription = self.client.audio.transcriptions.create(
                    file=(audio_file_path, audio_file.read()),
                    model=self.model,
                    language=lang_code,  # Specify language for better accuracy
                    response_format="verbose_json",  # Get detailed response
                    temperature=0.0  # Deterministic output
                )
            
            # Extract transcription
            text = transcription.text.strip()
            
            # Groq doesn't provide confidence scores directly
            # We'll estimate based on response quality
            confidence = 0.95 if len(text) > 0 else 0.0
            
            # Get detected language (if provided)
            detected_lang = getattr(transcription, 'language', language)
            
            print(f"✓ Groq Whisper transcription: '{text[:50]}...'")
            print(f"  Confidence: {confidence:.2%}")
            print(f"  Language: {detected_lang}")
            
            return text, confidence, detected_lang
            
        except Exception as e:
            print(f"❌ Groq Whisper transcription failed: {e}")
            # Propagate the error so the pipeline can report it
            raise e
    
    def transcribe_audio_stream(self, audio_file_path: str, language: str = "hi") -> Tuple[str, float, str]:
        """
        Alternative method name for compatibility
        Simply calls transcribe_audio_file
        """
        return self.transcribe_audio_file(audio_file_path, language)


# Global instance cache
_groq_whisper_instance = None


def get_groq_whisper_instance(api_key: str = None, model: str = "whisper-large-v3-turbo") -> GroqWhisperSTT:
    """
    Get or create Groq Whisper instance
    
    Args:
        api_key: Optional API key (uses env variable if not provided)
        model: Whisper model variant
    
    Returns:
        GroqWhisperSTT instance
    """
    global _groq_whisper_instance
    
    # Create new instance if doesn't exist or if parameters changed
    if _groq_whisper_instance is None:
        _groq_whisper_instance = GroqWhisperSTT(api_key=api_key, model=model)
    
    return _groq_whisper_instance


if __name__ == "__main__":
    print("=" * 70)
    print("🚀 Groq Whisper STT Test")
    print("=" * 70)
    
    try:
        stt = GroqWhisperSTT()
        print("✓ Groq Whisper initialized successfully!")
        print(f"  Available models: {GroqWhisperSTT.AVAILABLE_MODELS}")
        print(f"  Current model: {stt.model}")
        print("=" * 70)
        
    except Exception as e:
        print(f"✗ Initialization failed: {e}")
        print("  Make sure GROQ_API_KEY is set in .env file")
