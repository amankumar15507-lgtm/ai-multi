"""
Reverie ASR (Automatic Speech Recognition)
Hindi/Indian language speech recognition using Reverie API
"""

import requests
from typing import Tuple
import tempfile


class ReverieSTT:
    """Speech-to-Text using Reverie ASR API"""
    
    LANGUAGE_CODES = {
        "en": "en",
        "hi": "hi",
        "mr": "mr"
    }
    
    def __init__(self, api_key: str = None):
        """
        Initialize Reverie STT
        
        Args:
            api_key: Reverie API key (optional, uses demo if not provided)
        """
        self.api_key = api_key or "demo"
        self.api_url = "https://api.reverieinc.com/asr/v1/transcribe"
        print(f"✓ Reverie STT initialized")
    
    def transcribe_audio_file(self, audio_file_path: str, language: str = "hi") -> Tuple[str, float, str]:
        """
        Transcribe audio file using Reverie ASR
        
        Args:
            audio_file_path: Path to audio file
            language: Language code
        
        Returns:
            Tuple of (transcribed_text, confidence, detected_language)
        """
        lang_code = self.LANGUAGE_CODES.get(language, "hi")
        
        try:
            # Read audio file
            with open(audio_file_path, 'rb') as audio_file:
                files = {'audio': audio_file}
                data = {
                    'language': lang_code,
                    'api_key': self.api_key
                }
                
                # Make API request
                response = requests.post(self.api_url, files=files, data=data, timeout=30)
                
                if response.status_code == 200:
                    result = response.json()
                    text = result.get('transcript', '')
                    confidence = result.get('confidence', 0.8)
                    return text, float(confidence), lang_code
                else:
                    print(f"Reverie API error: {response.status_code}")
                    return "", 0.0, lang_code
        
        except Exception as e:
            print(f"✗ Reverie transcription failed: {e}")
            return "", 0.0, language


def get_reverie_instance(api_key: str = None) -> ReverieSTT:
    """Get Reverie STT instance"""
    return ReverieSTT(api_key)


if __name__ == "__main__":
    print("=== Reverie STT Test ===")
    stt = ReverieSTT()
    print("✓ Reverie STT ready!")
