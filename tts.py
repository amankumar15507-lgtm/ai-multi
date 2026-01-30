"""
Enhanced TTS with multiple engines including FAST Edge-TTS
Supports: gTTS (Google), Google Cloud TTS, and Edge-TTS (Microsoft - FAST & FREE)
"""

from gtts import gTTS
import tempfile
import os
from typing import Optional
import asyncio


class EdgeTTSEngine:
    """Microsoft Edge TTS (FREE & FAST!)"""
    
    VOICE_CODES = {
        "en": "en-US-AriaNeural",           # US English - Female
        "hi": "hi-IN-SwaraNeural",          # Hindi - Female
        "mr": "mr-IN-AarohiNeural",         # Marathi - Female
        "en-gb": "en-GB-SoniaNeural",       # UK English
        "en-au": "en-AU-NatashaNeural",     # Australian
    }
    
    def __init__(self):
        try:
            import edge_tts
            self.edge_tts = edge_tts
            self.available = True
            print("✓ Edge-TTS (Microsoft - Free & Fast) initialized")
        except ImportError:
            self.available = False
            print("⚠️ Edge-TTS not available. Install with: pip install edge-tts")
    
    def text_to_speech_file(self, text: str, language: str = "hi", slow: bool = False, rate: str = "+0%") -> str:
        """
        Convert text to speech using Edge-TTS
        Args:
            rate: Speed of speech (e.g. "+10%", "-20%")
        """
        if not self.available:
            raise Exception("Edge-TTS not installed. Run: pip install edge-tts")
        
        voice = self.VOICE_CODES.get(language, "hi-IN-SwaraNeural")
        
        try:
            # Create async function
            async def generate():
                communicate = self.edge_tts.Communicate(
                    text=text,
                    voice=voice,
                    rate="-20%" if slow else rate  # Use granular rate if slow is False
                )
                
                temp_file = tempfile.NamedTemporaryFile(suffix=".mp3", delete=False)
                temp_path = temp_file.name
                temp_file.close()
                
                await communicate.save(temp_path)
                return temp_path
            
            # Handle event loop properly
            try:
                # Try to get existing loop
                loop = asyncio.get_running_loop()
                # If we're already in an async context, use nest_asyncio
                try:
                    import nest_asyncio
                    nest_asyncio.apply()
                    temp_path = asyncio.run(generate())
                except ImportError:
                    # Fallback: run in thread
                    import concurrent.futures
                    with concurrent.futures.ThreadPoolExecutor() as executor:
                        future = executor.submit(asyncio.run, generate())
                        temp_path = future.result()
            except RuntimeError:
                # No loop running, safe to create new one
                temp_path = asyncio.run(generate())
            
            print(f"✓ Edge-TTS: Generated {len(text)} chars → {temp_path} (FAST!)")
            return temp_path
            
        except Exception as e:
            print(f"✗ Edge-TTS failed: {e}")
            raise


class GTTSEngine:
    """Google Text-to-Speech (Free but slower)"""
    
    LANGUAGE_CODES = {"en": "en", "hi": "hi", "mr": "mr"}
    
    def __init__(self):
        print("✓ gTTS (Google TTS - Free) initialized")
    
    def text_to_speech_file(self, text: str, language: str = "hi", slow: bool = False, rate: float = 1.0) -> str:
        """Convert text to speech using gTTS"""
        lang_code = self.LANGUAGE_CODES.get(language, "hi")
        
        try:
            tts = gTTS(text=text, lang=lang_code, slow=slow)
            temp_file = tempfile.NamedTemporaryFile(suffix=".mp3", delete=False)
            tts.save(temp_file.name)
            print(f"✓ gTTS: Generated {len(text)} chars → {temp_file.name}")
            return temp_file.name
        except Exception as e:
            print(f"✗ gTTS failed: {e}")
            raise


class GoogleCloudTTS:
    """Google Cloud Text-to-Speech (Premium, requires API key)"""
    
    LANGUAGE_CODES = {
        "en": "en-US",
        "hi": "hi-IN",
        "mr": "mr-IN"
    }
    
    VOICE_NAMES = {
        "en": "en-US-Standard-A",
        "hi": "hi-IN-Standard-A",
        "mr": "mr-IN-Standard-A"
    }
    
    def __init__(self, credentials_path: str = None):
        """
        Initialize Google Cloud TTS
        
        Args:
            credentials_path: Path to Google Cloud credentials JSON
        """
        try:
            from google.cloud import texttospeech
            
            if credentials_path:
                os.environ['GOOGLE_APPLICATION_CREDENTIALS'] = credentials_path
            
            self.client = texttospeech.TextToSpeechClient()
            print("✓ Google Cloud TTS initialized")
            self.available = True
        except Exception as e:
            print(f"⚠️ Google Cloud TTS not available: {e}")
            self.available = False
    
    def text_to_speech_file(self, text: str, language: str = "hi", slow: bool = False, rate: float = 1.0) -> str:
        """Convert text to speech using Google Cloud TTS"""
        if not self.available:
            raise Exception("Google Cloud TTS not initialized")
        
        from google.cloud import texttospeech
        
        lang_code = self.LANGUAGE_CODES.get(language, "hi-IN")
        voice_name = self.VOICE_NAMES.get(language, "hi-IN-Standard-A")
        
        try:
            synthesis_input = texttospeech.SynthesisInput(text=text)
            
            voice = texttospeech.VoiceSelectionParams(
                language_code=lang_code,
                name=voice_name
            )
            
            audio_config = texttospeech.AudioConfig(
                audio_encoding=texttospeech.AudioEncoding.MP3,
                speaking_rate=0.75 if slow else rate
            )
            
            response = self.client.synthesize_speech(
                input=synthesis_input,
                voice=voice,
                audio_config=audio_config
            )
            
            # Save to temp file
            temp_file = tempfile.NamedTemporaryFile(suffix=".mp3", delete=False)
            temp_file.write(response.audio_content)
            temp_file.close()
            
            print(f"✓ Google Cloud TTS: Generated {len(text)} chars → {temp_file.name}")
            return temp_file.name
            
        except Exception as e:
            print(f"✗ Google Cloud TTS failed: {e}")
            raise


class TextToSpeech:
    """Unified TTS interface with multiple engines"""
    
    def __init__(self, engine: str = "edge", google_cloud_credentials: str = None):
        """
        Initialize TTS with selected engine
        
        Args:
            engine: "edge" (FASTEST & FREE), "gtts", or "google_cloud"
            google_cloud_credentials: Path to Google Cloud credentials (if using google_cloud)
        """
        self.engine_name = engine
        
        if engine == "edge":
            self.engine = EdgeTTSEngine()
            if not self.engine.available:
                print("Edge-TTS not available, falling back to gTTS")
                self.engine = GTTSEngine()
                self.engine_name = "gtts"
        elif engine == "google_cloud":
            self.engine = GoogleCloudTTS(google_cloud_credentials)
            if not self.engine.available:
                print("Falling back to Edge-TTS")
                self.engine = EdgeTTSEngine()
                self.engine_name = "edge"
                if not self.engine.available:
                    print("Falling back to gTTS")
                    self.engine = GTTSEngine()
                    self.engine_name = "gtts"
        else:  # gtts
            self.engine = GTTSEngine()
    
    def text_to_speech_file(self, text: str, language: str = "hi", slow: bool = False, rate: any = None) -> str:
        """Convert text to speech"""
        # Auto-convert rate to engine-specific format
        if rate is not None:
            if self.engine_name == "edge":
                # Convert numeric rate (e.g. 1.2) to percentage (e.g. "+20%")
                try:
                    factor = float(rate)
                    percent = int((factor - 1.0) * 100)
                    rate_str = f"{'+' if percent >= 0 else ''}{percent}%"
                    return self.engine.text_to_speech_file(text, language, slow, rate=rate_str)
                except:
                    return self.engine.text_to_speech_file(text, language, slow)
            else:
                return self.engine.text_to_speech_file(text, language, slow, rate=float(rate))
        
        return self.engine.text_to_speech_file(text, language, slow)
    
    def cleanup_file(self, file_path: str):
        """Delete temporary audio file"""
        try:
            if os.path.exists(file_path):
                os.unlink(file_path)
        except Exception as e:
            print(f"Warning: Could not delete {file_path}: {e}")


# Global TTS instances
_tts_instances = {}


def get_tts_instance(engine: str = "edge", google_cloud_credentials: str = None) -> TextToSpeech:
    """Get or create TTS instance (defaults to Edge-TTS for speed)"""
    global _tts_instances
    key = f"{engine}_{google_cloud_credentials or 'none'}"
    if key not in _tts_instances:
        _tts_instances[key] = TextToSpeech(engine, google_cloud_credentials)
    return _tts_instances[key]


if __name__ == "__main__":
    print("=== TTS Test ===")
    print("\nTesting Edge-TTS (FAST)...")
    tts = TextToSpeech(engine="edge")
    audio_file = tts.text_to_speech_file("यह एक परीक्षण है। This is fast!", language="hi")
    print(f"Audio saved to: {audio_file}")
    tts.cleanup_file(audio_file)
    print("✓ Test complete!")
