"""
Test all STT and TTS models
"""

import requests
import json

BASE_URL = "http://localhost:5000"

def test_health():
    """Test API health"""
    print("=" * 60)
    print("Testing API Health...")
    response = requests.get(f"{BASE_URL}/health")
    print(f"Status: {response.json()}")
    print("=" * 60)

def test_stt_models():
    """Test different Whisper models"""
    print("\n" + "=" * 60)
    print("Testing STT Models...")
    print("=" * 60)
    
    # Note: This needs an actual audio file to test
    print("ℹ️  STT models implemented:")
    models = ["whisper-tiny", "whisper-base", "whisper-small", "whisper-medium", "whisper-large"]
    for model in models:
        print(f"  ✓ {model}")
    
    print("\nℹ️  STT engines implemented:")
    print("  ✓ whisper (OpenAI Whisper - Local)")
    print("  ✓ reverie (Reverie ASR - API)")
    
    print("\n📝 To test STT, record audio in the UI at:")
    print(f"   {BASE_URL}/whisper")

def test_tts_engines():
    """Test different TTS engines"""
    print("\n" + "=" * 60)
    print("Testing TTS Engines...")
    print("=" * 60)
    
    test_text = "नमस्ते यह एक परीक्षण है"
    engines = ["gtts", "google_cloud"]
    
    for engine in engines:
        print(f"\nTesting {engine}...")
        try:
            response = requests.post(
                f"{BASE_URL}/api/speak",
                data={
                    "text": test_text,
                    "language": "hi",
                    "tts_engine": engine
                }
            )
            
            if response.status_code == 200:
                print(f"  ✓ {engine}: Audio generated ({len(response.content)} bytes)")
                # Save to file
                filename = f"test_{engine}.mp3"
                with open(filename, "wb") as f:
                    f.write(response.content)
                print(f"  📁 Saved to: {filename}")
            else:
                print(f"  ✗ {engine}: Failed - {response.status_code}")
                if engine == "google_cloud":
                    print("     (Google Cloud TTS requires credentials)")
        except Exception as e:
            print(f"  ✗ {engine}: Error - {e}")

def test_chat():
    """Test Groq chat"""
    print("\n" + "=" * 60)
    print("Testing Groq Chat...")
    print("=" * 60)
    
    try:
        response = requests.post(
            f"{BASE_URL}/api/chat",
            json={
                "message": "नमस्ते",
                "language": "hi"
            }
        )
        
        result = response.json()
        if result.get("success"):
            print(f"  ✓ Chat working!")
            print(f"  Response: {result.get('response')[:100]}...")
        else:
            print(f"  ✗ Chat failed: {result.get('error')}")
    except Exception as e:
        print(f"  ✗ Error: {e}")

if __name__ == "__main__":
    print("🧪 Multi-Model Voice AI - Testing Suite")
    print("=" * 60)
    
    try:
        test_health()
        test_stt_models()
        test_tts_engines()
        test_chat()
        
        print("\n" + "=" * 60)
        print("✅ Testing Complete!")
        print("=" * 60)
        print(f"\n📡 Access points:")
        print(f"   Chat: {BASE_URL}/")
        print(f"   STT:  {BASE_URL}/whisper")
        print(f"   TTS:  {BASE_URL}/tts")
        
    except requests.exceptions.ConnectionError:
        print("\n❌ Error: Could not connect to server")
        print("   Make sure the server is running on port 5000")
