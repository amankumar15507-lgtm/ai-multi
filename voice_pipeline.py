"""
Voice-to-Voice AI Pipeline
Orchestrates: Audio Input → STT → LLM → TTS → Audio Output
"""

import os
import tempfile
from typing import Tuple, Optional, Dict
from pathlib import Path
import time
from agentic.tools import RetrievalTool

from whisper_stt import get_whisper_instance
from reverie_stt import get_reverie_instance
from groq_whisper import get_groq_whisper_instance
from tts import get_tts_instance
from groq import Groq
from dotenv import load_dotenv

# Load environment variables - override=True to ensure .env is correctly picked up
load_dotenv(override=True)


class VoicePipeline:
    """End-to-end voice conversation pipeline"""
    
    # System prompts for different languages
    SYSTEM_PROMPTS = {
        "en": "You are JARVIS, an intelligent and helpful AI assistant. You can answer questions on any topic, provide information, help with tasks, and have natural conversations. Be knowledgeable, friendly, and helpful.",
        "hi": "आप JARVIS हैं, एक बुद्धिमान और सहायक AI सहायक। आप किसी भी विषय पर प्रश्नों का उत्तर दे सकते हैं, जानकारी प्रदान कर सकते हैं, कार्यों में मदद कर सकते हैं, और स्वाभाविक बातचीत कर सकते हैं।",
        "mr": "तुम्ही JARVIS आहात, एक बुद्धिमान आणि उपयुक्त AI सहाय्यक. तुम्ही कोणत्याही विषयावर प्रश्नांची उत्तरे देऊ शकता, माहिती देऊ शकता, कार्यांमध्ये मदत करू शकता आणि नैसर्गिक संभाषण करू शकता."
    }
    
    def __init__(
        self,
        stt_engine: str = "whisper",
        stt_model: str = "base",
        tts_engine: str = "gtts",
        llm_model: str = "llama-3.3-70b-versatile"
    ):
        """
        Initialize the voice pipeline
        
        Args:
            stt_engine: STT engine ("whisper", "reverie", or "groq-whisper")
            stt_model: Model size for Whisper ("tiny", "base", "small", etc.)
            tts_engine: TTS engine ("gtts" or "google_cloud")
            llm_model: Groq LLM model name
        """
        self.stt_engine = stt_engine
        self.stt_model = stt_model
        self.tts_engine = tts_engine
        self.llm_model = llm_model
        
        # Initialize Groq client
        from dotenv import dotenv_values
        env_vars = dotenv_values(".env")
        groq_api_key = env_vars.get("GROQ_API_KEY") or os.getenv("GROQ_API_KEY")
        
        if not groq_api_key:
            raise ValueError("GROQ_API_KEY not found in .env or environment")
        
        masked_key = f"{groq_api_key[:6]}...{groq_api_key[-4:]}"
        print(f"[KEY] VoicePipeline using Groq key (forced): {masked_key}")
        
        self.groq_client = Groq(api_key=groq_api_key)
        
        print(f"Voice Pipeline initialized:")
        print(f"  - STT: {stt_engine} ({stt_model})")
        print(f"  - LLM: {llm_model}")
        print(f"  - TTS: {tts_engine}")
    
    def process_voice_input(
        self,
        audio_file_path: str,
        language: str = "hi",
        conversation_history: Optional[list] = None,
        tts_speed: float = 1.0,
        rag_active: bool = False,
        knowledge_base: list = None
    ) -> Dict:
        """
        Process complete voice-to-voice conversation
        
        Args:
            audio_file_path: Path to input audio file
            language: Language code (en, hi, mr)
            conversation_history: Previous conversation messages
            tts_speed: Speed factor for TTS (e.g., 1.0 for normal, 0.8 for slower, 1.2 for faster)
            rag_active: Whether RAG is active for this request
            knowledge_base: List of documents for RAG retrieval
        
        Returns:
            Dict containing transcription, LLM response, audio file, and metadata
        """
        start_time = time.time()
        result = {
            "success": False,
            "transcription": "",
            "transcription_confidence": 0.0,
            "detected_language": language,
            "llm_response": "",
            "audio_file": None,
            "timings": {},
            "error": None
        }
        
        try:
            # Step 1: Speech-to-Text
            print(f"\n{'='*60}")
            print("STEP 1: Speech-to-Text")
            print(f"{'='*60}")
            stt_start = time.time()
            
            if self.stt_engine == "reverie":
                stt = get_reverie_instance()
            elif self.stt_engine == "groq-whisper":
                stt = get_groq_whisper_instance()
            else:
                stt = get_whisper_instance(model_size=self.stt_model)
            
            try:
                transcription, confidence, detected_lang = stt.transcribe_audio_file(
                    audio_file_path, language
                )
            except Exception as stt_err:
                stt_error_msg = str(stt_err)
                print(f"[ERROR] STT Exception: {stt_error_msg}")
                
                if "invalid_api_key" in stt_error_msg.lower() or "api_key_invalid" in stt_error_msg.lower():
                    result["error"] = "Invalid Groq API Key. Please check your .env file."
                elif "rate_limit" in stt_error_msg.lower():
                    result["error"] = "Groq STT Rate Limit reached. Please wait a few seconds."
                else:
                    result["error"] = f"STT Error: {stt_error_msg}"
                return result
            
            stt_time = time.time() - stt_start
            result["timings"]["stt"] = round(stt_time, 2)
            
            if not transcription or not transcription.strip():
                result["error"] = "No speech detected. Please speak clearly and ensure your microphone is working."
                print("[WARN] No speech detected - empty transcription")
                return result
            
            result["transcription"] = transcription
            result["transcription_confidence"] = confidence
            result["detected_language"] = detected_lang
            
            print(f"Transcription: '{transcription}'")
            print(f"Confidence: {confidence:.2%}")
            print(f"Time: {stt_time:.2f}s")
            
            # Step 1.5: RAG Retrieval if active
            retrieved_context = ""
            if rag_active and knowledge_base:
                print(f"[RAG] Searching knowledge base for: '{transcription}'")
                retriever = RetrievalTool()
                retriever.knowledge_base = knowledge_base
                
                # Use a proper async execution
                import asyncio
                retrieval_res = asyncio.run(retriever.execute(query=transcription))
                
                if retrieval_res["success"] and retrieval_res["results"]:
                    retrieved_context = "\n\n".join([r["content"] for r in retrieval_res["results"]])
                    result["rag_grounded"] = True
                    print(f"[RAG] Found {len(retrieval_res['results'])} relevant documents")
                else:
                    result["rag_grounded"] = False
            
            # Step 2: LLM Processing
            print(f"\n{'='*60}")
            print("STEP 2: LLM Processing")
            print(f"{'='*60}")
            llm_start = time.time()
            try:
                llm_response = self._get_llm_response(
                    transcription, 
                    language, 
                    conversation_history,
                    context=retrieved_context
                )
            except Exception as llm_err:
                llm_error_msg = str(llm_err)
                print(f"[ERROR] LLM Exception: {llm_error_msg}")
                
                if "invalid_api_key" in llm_error_msg.lower() or "api_key_invalid" in llm_error_msg.lower():
                    result["error"] = "Invalid Groq API Key. Please check your .env file."
                elif "rate_limit" in llm_error_msg.lower() or "quota" in llm_error_msg.lower():
                    result["error"] = "All Groq models are currently rate limited. Please wait 1 minute before trying again."
                else:
                    result["error"] = f"LLM Error: {llm_error_msg}"
                return result
            
            llm_time = time.time() - llm_start
            result["timings"]["llm"] = round(llm_time, 2)
            
            if not llm_response:
                result["error"] = "LLM failed to generate any response. Your Groq quota may be exhausted."
                return result
            
            result["llm_response"] = llm_response
            
            print(f"✓ Response: '{llm_response[:100]}...'")
            print(f"✓ Time: {llm_time:.2f}s")
            
            # Step 3: Text-to-Speech
            print(f"\n{'='*60}")
            print("STEP 3: Text-to-Speech")
            print(f"{'='*60}")
            tts_start = time.time()
            
            tts = get_tts_instance(engine=self.tts_engine)
            audio_file = tts.text_to_speech_file(llm_response, language, slow=False, rate=tts_speed)
            
            tts_time = time.time() - tts_start
            result["timings"]["tts"] = round(tts_time, 2)
            
            result["audio_file"] = audio_file
            
            print(f"✓ Audio file: {audio_file}")
            print(f"✓ Time: {tts_time:.2f}s")
            
            # Final stats
            total_time = time.time() - start_time
            result["timings"]["total"] = round(total_time, 2)
            result["success"] = True
            
            print(f"\n{'='*60}")
            print("PIPELINE COMPLETE")
            print(f"{'='*60}")
            print(f"Total Time: {total_time:.2f}s")
            print(f"Breakdown: STT={stt_time:.2f}s | LLM={llm_time:.2f}s | TTS={tts_time:.2f}s")
            print(f"{'='*60}\n")
            
            return result
            
        except Exception as e:
            print(f"✗ Pipeline error: {e}")
            import traceback
            traceback.print_exc()
            result["error"] = str(e)
            return result
    
    def _get_llm_response(
        self,
        user_message: str,
        language: str,
        conversation_history: Optional[list] = None,
        context: str = ""
    ) -> str:
        """
        Get response from Groq LLM
        
        Args:
            user_message: User's transcribed message
            language: Language code
            conversation_history: Previous messages
            context: Optional RAG context to ground the LLM response
        
        Returns:
            LLM response text
        """
        try:
            system_prompt = self.SYSTEM_PROMPTS.get(
                language, 
                self.SYSTEM_PROMPTS["en"]
            )
            
            # If context provided, supplement the system prompt
            if context:
                system_prompt += f"\n\nGROUNDING CONTEXT: Use the following information to answer precisely. If the answer isn't in this context, inform the user you are using your general knowledge but mention the missing data:\n{context}"
            
            # Build messages
            messages = [{"role": "system", "content": system_prompt}]
            
            # Add conversation history if provided
            if conversation_history:
                messages.extend(conversation_history)
            
            # Add current user message
            messages.append({"role": "user", "content": user_message})
            
            try:
                # Try primary model
                return self._call_groq_api(messages, self.llm_model)
            except Exception as e:
                error_msg = str(e)
                print(f"⚠️ Primary model {self.llm_model} failed: {error_msg}")
                
                # Fallback models if rate limited
                if "rate_limit" in error_msg.lower() or "quota" in error_msg.lower():
                    fallback_models = [
                        "llama-3.3-70b-versatile",
                        "llama-3.1-70b-versatile",
                        "llama-3.1-8b-instant",
                        "mixtral-8x7b-32768"
                    ]
                    for model in fallback_models:
                        if model == self.llm_model: continue
                        try:
                            print(f"🔄 Retrying with fallback model: {model}...")
                            response = self._call_groq_api(messages, model)
                            print(f"✅ Success with fallback model: {model}")
                            return response
                        except Exception as fe:
                            print(f"❌ Fallback {model} failed: {fe}")
                
                # Re-raise if all models fail or it wasn't a rate limit
                raise e
        except Exception as outer_e:
            print(f"❌ LLM error in _get_llm_response: {outer_e}")
            raise outer_e

    def _call_groq_api(self, messages: list, model: str) -> str:
        """Helper to call Groq API with specific model"""
        completion = self.groq_client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=0.7,
            max_tokens=1024,
        )
        return completion.choices[0].message.content


# Global pipeline instance
_pipeline_instance = None


def get_pipeline_instance(
    stt_engine: str = "whisper",
    stt_model: str = "base",
    tts_engine: str = "gtts"
) -> VoicePipeline:
    """Get or create pipeline instance"""
    global _pipeline_instance
    key = f"{stt_engine}_{stt_model}_{tts_engine}"
    
    # For simplicity, we'll just create a new instance each time
    # In production, you might want to cache by key
    _pipeline_instance = VoicePipeline(
        stt_engine=stt_engine,
        stt_model=stt_model,
        tts_engine=tts_engine
    )
    
    return _pipeline_instance


if __name__ == "__main__":
    print("=== Voice Pipeline Test ===")
    pipeline = VoicePipeline()
    print("✓ Pipeline ready!")
