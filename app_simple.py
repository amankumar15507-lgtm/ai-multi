"""
Enhanced FastAPI Backend with Groq LLM + Multi-Model STT + Multi-Engine TTS
"""

from fastapi import FastAPI, HTTPException, UploadFile, File, Form, Request
from fastapi.responses import HTMLResponse, FileResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from groq import Groq
import os
import tempfile
from pathlib import Path
from dotenv import load_dotenv
from whisper_stt import get_whisper_instance
from tts import get_tts_instance
from voice_pipeline import get_pipeline_instance
import json
import time

# Load environment variables - override=True ensures it picks up changes from .env
load_dotenv(override=True)

# RAG Knowledge Base Storage
RAG_KNOWLEDGE_BASE = []

# Initialize FastAPI
app = FastAPI(title="Multi-Model Voice AI")

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Paths
templates_path = Path(__file__).parent / "templates"
db_path = Path(__file__).parent / "db"
static_path = Path(__file__).parent / "static"

# Mount static files
app.mount("/static", StaticFiles(directory=str(static_path)), name="static")
app.mount("/db", StaticFiles(directory=str(db_path)), name="db")

# Initialize Groq
from dotenv import dotenv_values
env_vars = dotenv_values(".env")
GROQ_API_KEY = env_vars.get("GROQ_API_KEY") or os.getenv("GROQ_API_KEY")

if GROQ_API_KEY:
    masked_key = f"{GROQ_API_KEY[:6]}...{GROQ_API_KEY[-4:]}"
    print(f"[KEY] Using Groq API Key (forced from .env): {masked_key}")
else:
    print("[WARN] GROQ_API_KEY not found in .env or environment")
    
groq_client = Groq(api_key=GROQ_API_KEY) if GROQ_API_KEY else None

# Request/Response models
class ChatRequest(BaseModel):
    message: str
    language: Optional[str] = "hi"
    conversation_history: Optional[list] = []
    tts_speed: Optional[float] = 1.0
    active_tools: Optional[list] = []
    planner_mode: Optional[bool] = False

class ChatResponse(BaseModel):
    success: bool
    response: str
    error: Optional[str] = None
    rag_grounded: Optional[bool] = False
    is_plan: Optional[bool] = False
    steps: Optional[list] = []

# System prompts
SYSTEM_PROMPTS = {
    "en": "You are JARVIS, an intelligent and helpful AI assistant. You can answer questions on any topic, provide information, help with tasks, and have natural conversations. Be knowledgeable, friendly, and helpful. Remember context from previous messages in the conversation.",
    "hi": "आप JARVIS हैं, एक बुद्धिमान और सहायक AI सहायक। आप किसी भी विषय पर प्रश्नों का उत्तर दे सकते हैं, जानकारी प्रदान कर सकते हैं, कार्यों में मदद कर सकते हैं, और स्वाभाविक बातचीत कर सकते हैं। बातचीत के पिछले संदेशों से संदर्भ याद रखें।",
    "mr": "तुम्ही JARVIS आहात, एक बुद्धिमान आणि उपयुक्त AI सहाय्यक. तुम्ही कोणत्याही विषयावर प्रश्नांची उत्तरे देऊ शकता, माहिती देऊ शकता, कार्यांमध्ये मदत करू शकता आणि नैसर्गिक संभाषण करू शकता. संभाषणातील मागील संदेशांचा संदर्भ लक्षात ठेवा."
}


# Routes
@app.get("/", response_class=HTMLResponse)
async def root():
    """Serve main navigation page"""
    return FileResponse(templates_path / "index.html")

@app.get("/whisper", response_class=HTMLResponse)
async def whisper_page():
    """Serve Whisper transcription page"""
    return FileResponse(templates_path / "whisper.html")

@app.get("/tts", response_class=HTMLResponse)
async def tts_page():
    """Serve TTS page"""
    return FileResponse(templates_path / "tts.html")

@app.get("/ai-talk", response_class=HTMLResponse)
async def ai_talk_page():
    """Serve AI Voice Chat page"""
    return FileResponse(templates_path / "ai_talk.html")

@app.get("/main", response_class=HTMLResponse)
async def main_page():
    """Serve integrated Voice + Agent interface"""
    return FileResponse(templates_path / "main.html")

@app.get("/crewai", response_class=HTMLResponse)
async def crewai_page():
    """Serve CrewAI UI page"""
    return FileResponse(templates_path / "crewai_ui.html")

@app.get("/health")
async def health():
    """Health check"""
    return {"status": "healthy", "groq_configured": GROQ_API_KEY is not None}



# Planner mode system prompt
PLANNER_SYSTEM_PROMPT = """You are JARVIS Task Planner. When user describes a task, create a step-by-step checklist.

IMPORTANT RULES:
1. Return ONLY a numbered checklist - nothing else
2. Each step should be clear and actionable
3. Steps should be in logical order
4. Use this exact format:

1. [First step]
2. [Second step]
3. [Third step]

DO NOT include:
- Explanations before or after the list
- "Here's a plan:" or similar phrases
- Any conversational text
- Just the numbered list of steps

Example input: "Search for Python tutorials and bookmark top 3"
Example output:
1. Open browser
2. Navigate to Google
3. Search for "Python tutorials"
4. Open first result
5. Bookmark the page
6. Return to search results
7. Open second result
8. Bookmark the page
9. Return to search results
10. Open third result
11. Bookmark the page
"""


# Additional models, prompts and configurations can be added here


# Task Tracking for Agents
active_agents = {}
task_results = {}
task_inputs = {}  # Store user inputs for interactive mode
session_memory = {}  # Persistent memory across sessions

@app.post("/api/crewai")
async def run_crewai(request: dict):
    """
    Run Agent Workflow with RL State Engine
    Features:
    - Persistent memory across sessions
    - Human-in-the-loop at every step
    - Browser state persistence
    - Observe-Act-Feedback-Learn loop
    """
    try:
        task = request.get("task")
        if not task:
            return {"success": False, "error": "Task is required"}
        
        agents_to_set = request.get("agents", ["web_specialist"])
        interactive = request.get("interactive", True)  # Default to interactive
        memory = request.get("memory")
        continue_session = request.get("continue_session")  # Session ID to continue from
        use_rl_engine = request.get("use_rl_engine", True)  # Use new RL engine
        
        groq_key = os.getenv("GROQ_API_KEY")
        if not groq_key:
            return {"success": False, "error": "GROQ_API_KEY required"}
        
        # Generate unique task ID
        task_id = f"task_{int(time.time())}"
        
        if use_rl_engine:
            # Use new RL State Engine
            from agentic.rl_state_engine import RLStateEngine
            
            agent = RLStateEngine(groq_api_key=groq_key)
            agent.interactive_mode = interactive
            agent.task_id = task_id
            
            # Load memory from previous session if continuing
            if continue_session and continue_session in session_memory:
                agent.set_memory(session_memory[continue_session])
                print(f"[API] Continuing from session: {continue_session}")
            elif memory:
                # Load provided memory
                memory_data = {
                    'session_id': task_id,
                    'url_mappings': {},
                    'task_history': memory.get('taskHistory', []),
                    'learned_patterns': {},
                    'failed_paths': [],
                    'successful_paths': [],
                    'human_preferences': {}
                }
                if memory.get("learnedUrls"):
                    for item in memory["learnedUrls"]:
                        keyword = item.get("keyword", "").lower()
                        url = item.get("url", "")
                        if keyword and url:
                            memory_data['url_mappings'][keyword] = url
                agent.set_memory(memory_data)
            
            active_agents[task_id] = agent
            
            # Run in background with RL loop
            import threading
            def run_rl_proc():
                try:
                    task_results[task_id] = {"status": "running", "engine": "rl"}
                    res = agent.run_interactive_loop(task=task, max_steps=15)
                    
                    # Save memory for future sessions
                    session_memory[task_id] = res.get('memory', {})
                    
                    task_results[task_id] = {
                        "status": "complete", 
                        "data": res,
                        "memory": res.get('memory'),
                        "session_id": task_id
                    }
                except Exception as e:
                    import traceback
                    traceback.print_exc()
                    task_results[task_id] = {"status": "failed", "error": str(e)}
                finally:
                    if task_id in active_agents:
                        del active_agents[task_id]

            threading.Thread(target=run_rl_proc).start()
        else:
            # Use legacy State Machine Agent
            from agentic.state_machine_agent import StateMachineAgent
            
            agent = StateMachineAgent(groq_api_key=groq_key)
            agent.interactive_mode = interactive
            agent.task_id = task_id
            
            if memory and memory.get("learnedUrls"):
                for item in memory["learnedUrls"]:
                    keyword = item.get("keyword", "").lower()
                    url = item.get("url", "")
                    if keyword and url:
                        agent.URL_MAPPINGS[keyword] = url
            
            active_agents[task_id] = agent
            
            import threading
            def run_legacy_proc():
                try:
                    task_results[task_id] = {"status": "running", "engine": "legacy"}
                    res = agent.run_workflow(task=task, agents_to_use=agents_to_set)
                    task_results[task_id] = {"status": "complete", "data": res}
                except Exception as e:
                    import traceback
                    traceback.print_exc()
                    task_results[task_id] = {"status": "failed", "error": str(e)}
                finally:
                    if task_id in active_agents:
                        del active_agents[task_id]

            threading.Thread(target=run_legacy_proc).start()
        
        return {"success": True, "task_id": task_id, "engine": "rl" if use_rl_engine else "legacy"}
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        return {"success": False, "error": str(e)}

@app.get("/api/crewai/status/{task_id}")
async def get_crewai_status(task_id: str):
    """Get status of a running agent task with step details"""
    if task_id in active_agents:
        agent = active_agents[task_id]
        status_data = {
            "success": True, 
            "status": "running", 
            "latest": agent.latest_status,
            "interactive": agent.interactive_mode
        }
        
        # Add state info based on engine type
        if hasattr(agent, 'state'):  # RL Engine
            status_data["state"] = agent.state
            status_data["step"] = agent.current_step
            status_data["current_plan"] = agent.current_plan if hasattr(agent, 'current_plan') else None
        elif hasattr(agent, 'workflow_sm'):  # Legacy
            status_data["state"] = agent.workflow_sm.state
        
        return status_data
    elif task_id in task_results:
        result = task_results[task_id]
        # Include session ID for continuity
        if 'session_id' not in result and task_id in session_memory:
            result['session_id'] = task_id
        return {"success": True, **result}
    else:
        return {"success": False, "error": "Task not found"}

@app.post("/api/crewai/stop/{task_id}")
async def stop_crewai_task(task_id: str):
    """Signal an agent task to stop"""
    if task_id in active_agents:
        active_agents[task_id].stop_signal = True
        return {"success": True, "message": "Stop signal sent"}
    return {"success": False, "error": "Task not running"}

@app.post("/api/crewai/interact/{task_id}")
async def interact_crewai_task(task_id: str, request: dict):
    """Send user input to a waiting agent (Human-in-the-Loop)"""
    msg = request.get("message")
    if not msg:
        return {"success": False, "error": "Message required"}
    
    if task_id in active_agents:
        task_inputs[task_id] = msg
        return {"success": True, "message": "Instruction sent to agent", "input": msg}
    
    return {"success": False, "error": "Task not active or waiting"}

@app.get("/api/crewai/sessions")
async def list_sessions():
    """List all saved sessions for continuity"""
    sessions = []
    for session_id, memory in session_memory.items():
        sessions.append({
            "session_id": session_id,
            "task_count": len(memory.get('task_history', [])),
            "last_task": memory.get('task_history', [{}])[-1].get('task', 'Unknown') if memory.get('task_history') else 'None',
            "url_mappings": len(memory.get('url_mappings', {}))
        })
    return {"success": True, "sessions": sessions}

@app.post("/api/crewai/continue/{session_id}")
async def continue_session(session_id: str, request: dict):
    """Continue a previous session with new task or resume incomplete task"""
    if session_id not in session_memory:
        return {"success": False, "error": "Session not found"}
    
    new_task = request.get("task")
    
    # Forward to main endpoint with continue_session flag
    return await run_crewai({
        "task": new_task or "",
        "continue_session": session_id,
        "interactive": request.get("interactive", True),
        "use_rl_engine": True
    })

@app.get("/api/crewai/memory/{session_id}")
async def get_session_memory(session_id: str):
    """Get memory from a specific session"""
    if session_id not in session_memory:
        return {"success": False, "error": "Session not found"}
    
    return {"success": True, "memory": session_memory[session_id]}


@app.get("/api/crewai/sessions")
async def list_sessions():
    """List all agent sessions with their memory summary"""
    sessions = []
    for sid, memory in session_memory.items():
        sessions.append({
            "session_id": sid,
            "task_count": len(memory.get('task_history', [])),
            "url_count": len(memory.get('url_mappings', {})),
            "success_count": len(memory.get('successful_paths', []))
        })
    
    return {
        "success": True,
        "sessions": sessions[-10:]  # Return last 10 sessions
    }


# ===== INDEXEDDB MEMORY SYNC ENDPOINTS =====

@app.post("/api/memory/sync")
async def sync_memory_from_indexeddb(request: dict):
    """
    Sync memory from frontend IndexedDB to backend.
    This allows the agent to learn from past interactions stored in the browser.
    """
    try:
        session_id = request.get("session_id", f"sync_{int(time.time())}")
        memory_data = request.get("memory", {})
        
        # Convert IndexedDB format to backend format
        backend_memory = {
            'session_id': session_id,
            'task_history': memory_data.get('taskHistory', []),
            'url_mappings': {},
            'learned_patterns': memory_data.get('learnedPatterns', {}),
            'failed_paths': memory_data.get('failedPaths', []),
            'successful_paths': memory_data.get('successfulPaths', []),
            'human_preferences': memory_data.get('humanPreferences', {}),
            'extracted_info': memory_data.get('extractedInfo', [])
        }
        
        # Parse learned URLs
        if memory_data.get('learnedUrls'):
            for item in memory_data['learnedUrls']:
                key = item.get('keyword', '').lower()
                url = item.get('url', '')
                if key and url:
                    backend_memory['url_mappings'][key] = url
        
        session_memory[session_id] = backend_memory
        print(f"[MEMORY-SYNC] Synced memory with {len(backend_memory['task_history'])} tasks")
        
        return {
            "success": True,
            "session_id": session_id,
            "synced": {
                "tasks": len(backend_memory['task_history']),
                "urls": len(backend_memory['url_mappings']),
                "patterns": len(backend_memory['learned_patterns'])
            }
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


@app.get("/api/memory/retrieve/{session_id}")
async def retrieve_memory_for_llm(session_id: str):
    """
    Retrieve formatted memory for LLM consumption.
    Returns memory in a format the LLM can use for decision making.
    """
    if session_id not in session_memory:
        return {"success": False, "error": "Session not found", "context": ""}
    
    memory = session_memory[session_id]
    
    # Format memory as context string for LLM
    context_parts = []
    
    # Task history summary
    if memory.get('task_history'):
        context_parts.append("PAST TASKS:")
        for task in memory['task_history'][-5:]:
            status = task.get('status', 'unknown')
            context_parts.append(f"  - {task.get('task', 'Unknown')[:60]} [{status}]")
    
    # Learned URL shortcuts
    if memory.get('url_mappings'):
        context_parts.append("\nKNOWN WEBSITES:")
        for key, url in list(memory['url_mappings'].items())[:5]:
            context_parts.append(f"  - '{key}': {url[:60]}")
    
    # Successful paths
    if memory.get('successful_paths'):
        context_parts.append("\nSUCCESSFUL NAVIGATION PATHS:")
        for path in memory['successful_paths'][-5:]:
            context_parts.append(f"  - {path[:60]}")
    
    # Extracted information
    if memory.get('extracted_info'):
        context_parts.append("\nPREVIOUSLY EXTRACTED INFO:")
        for info in memory['extracted_info'][-3:]:
            context_parts.append(f"  - {str(info)[:100]}")
    
    context_string = "\n".join(context_parts) if context_parts else "No previous memory."
    
    return {
        "success": True,
        "session_id": session_id,
        "context": context_string,
        "raw_memory": memory
    }


@app.post("/api/memory/store")
async def store_learned_info(request: dict):
    """
    Store new information learned during agent execution.
    Called by the agent to persist discoveries.
    """
    try:
        session_id = request.get("session_id")
        info_type = request.get("type")  # 'url', 'pattern', 'extraction', 'feedback'
        data = request.get("data")
        
        if not session_id:
            session_id = f"auto_{int(time.time())}"
            session_memory[session_id] = {
                'session_id': session_id,
                'task_history': [],
                'url_mappings': {},
                'learned_patterns': {},
                'failed_paths': [],
                'successful_paths': [],
                'human_preferences': {},
                'extracted_info': []
            }
        
        if session_id not in session_memory:
            session_memory[session_id] = {
                'session_id': session_id,
                'task_history': [],
                'url_mappings': {},
                'learned_patterns': {},
                'failed_paths': [],
                'successful_paths': [],
                'human_preferences': {},
                'extracted_info': []
            }
        
        memory = session_memory[session_id]
        
        if info_type == 'url':
            keyword = data.get('keyword', '').lower()
            url = data.get('url', '')
            if keyword and url:
                memory['url_mappings'][keyword] = url
                
        elif info_type == 'extraction':
            if 'extracted_info' not in memory:
                memory['extracted_info'] = []
            memory['extracted_info'].append({
                'timestamp': time.time(),
                'data': data
            })
            
        elif info_type == 'success_path':
            memory['successful_paths'].append(data)
            
        elif info_type == 'failed_path':
            memory['failed_paths'].append(data)
            
        elif info_type == 'feedback':
            task_key = data.get('task', 'unknown')[:50]
            memory['human_preferences'][task_key] = data.get('feedback', '')
        
        return {"success": True, "session_id": session_id, "stored": info_type}
    except Exception as e:
        return {"success": False, "error": str(e)}


@app.post("/api/rag/upload")
async def upload_rag_content(
    text: Optional[str] = Form(None),
    file: Optional[UploadFile] = File(None),
    title: Optional[str] = Form(None)
):
    """Upload text or document to RAG knowledge base"""
    try:
        content = ""
        doc_title = title or "User Document"
        
        if text:
            content = text
            if not title: doc_title = f"Snippet: {text[:30]}..."
        elif file:
            filename = file.filename
            doc_title = title or filename
            
            # Simple text extraction for .txt and .pdf (if pypdf installed)
            if filename.endswith(".txt"):
                content = (await file.read()).decode("utf-8")
            elif filename.endswith(".pdf"):
                try:
                    import pypdf
                    from io import BytesIO
                    pdf_data = await file.read()
                    reader = pypdf.PdfReader(BytesIO(pdf_data))
                    content = "\n".join([page.extract_text() for page in reader.pages])
                except ImportError:
                    raise HTTPException(status_code=400, detail="PDF processing requires pypdf. Please install it.")
            else:
                raise HTTPException(status_code=400, detail="Unsupported file type. Use .txt or .pdf")
        
        if not content.strip():
            raise HTTPException(status_code=400, detail="No content provided")
            
        # Use RetrievalTool for chunking
        from agentic.tools import RetrievalTool
        retriever = RetrievalTool()
        retriever.knowledge_base = RAG_KNOWLEDGE_BASE
        retriever.add_item(content, doc_title)
        
        return {
            "success": True, 
            "message": f"Successfully added '{doc_title}' to knowledge base",
            "kb_size": len(RAG_KNOWLEDGE_BASE),
            "chunks_added": len(RAG_KNOWLEDGE_BASE) # Just for info
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


def get_groq_completion_with_fallback(messages, temperature=0.7, context=""):
    """Helper to get Groq completion with automatic model fallback and context injection"""
    primary_model = "llama-3.3-70b-versatile"
    fallback_models = [
        "llama-3.1-70b-versatile",
        "llama-3.1-8b-instant",
        "mixtral-8x7b-32768"
    ]
    
    # Inject context if available
    if context:
        # Find system message and append context
        for msg in messages:
            if msg["role"] == "system":
                msg["content"] += f"\n\nGROUNDING CONTEXT:\n{context}\n\nPlease use ONLY this context to answer if possible."
                break
    
    # Try primary
    try:
        completion = groq_client.chat.completions.create(
            model=primary_model,
            messages=messages,
            temperature=temperature,
            max_tokens=1024,
        )
        return completion.choices[0].message.content.strip()
    except Exception as e:
        error_msg = str(e)
        if "rate_limit" in error_msg.lower() or "quota" in error_msg.lower():
            print(f"⚠️ Primary model {primary_model} rate limited, trying fallbacks...")
            for model in fallback_models:
                try:
                    print(f"🔄 Trying model: {model}")
                    completion = groq_client.chat.completions.create(
                        model=model,
                        messages=messages,
                        temperature=temperature,
                        max_tokens=1024,
                    )
                    return completion.choices[0].message.content.strip()
                except Exception as fe:
                    print(f"❌ Model {model} also failed: {fe}")
        
        # If we get here, either it wasn't a rate limit or all fallbacks failed
        raise e


@app.post("/api/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """Chat with Groq LLM using conversation history"""
    if not groq_client:
        return ChatResponse(success=False, response="", error="GROQ_API_KEY not configured")
    
    try:
        # Choose system prompt based on mode
        if request.planner_mode:
            system_prompt = PLANNER_SYSTEM_PROMPT
            print("📋 PLANNER MODE ACTIVATED")
        else:
            system_prompt = SYSTEM_PROMPTS.get(request.language, SYSTEM_PROMPTS["en"])
        
        # Build messages array with conversation history
        messages = [{"role": "system", "content": system_prompt}]
        
        # Add conversation history if provided (only in normal mode)
        if request.conversation_history and not request.planner_mode:
            # Limit to last 10 messages for context
            recent_history = request.conversation_history[-10:]
            messages.extend(recent_history)
        
        # Add current user message with special prefix for planner
        if request.planner_mode:
            user_content = f"Create a step-by-step checklist for this task: {request.message}"
        else:
            user_content = request.message
            
        messages.append({"role": "user", "content": user_content})
        
        # Handle RAG if requested
        retrieved_context = ""
        if "retrieval_system" in (request.active_tools or []) and RAG_KNOWLEDGE_BASE:
            from agentic.tools import RetrievalTool
            retriever = RetrievalTool()
            retriever.knowledge_base = RAG_KNOWLEDGE_BASE
            import asyncio
            retrieval_res = await retriever.execute(query=request.message)
            if retrieval_res["success"] and retrieval_res["results"]:
                retrieved_context = "\n\n".join([r["content"] for r in retrieval_res["results"]])
                print(f"✅ RAG: Injected {len(retrieval_res['results'])} context snippets")

        print(f"💬 Chat with {len(messages)-1} context messages")
        
        # Get response with automatic fallback
        response_text = get_groq_completion_with_fallback(
            messages=messages,
            temperature=0.3 if request.planner_mode else 0.7,
            context=retrieved_context
        )
        
        rag_active = len(retrieved_context) > 0

        if request.planner_mode:
            import re
            # Extract numbered steps (1. , 2. , etc.)
            steps = []
            lines = response_text.split('\n')
            for line in lines:
                line = line.strip()
                # Match lines like "1. Step text" or "1) Step text"
                match = re.match(r'^\d+[\.\)]?\s+(.+)$', line)
                if match:
                    steps.append(match.group(1).strip())
            
            return ChatResponse(
                success=True,
                response=response_text,
                is_plan=True,
                steps=steps if steps else [response_text],
                rag_grounded=rag_active
            )
        else:
            return ChatResponse(
                success=True, 
                response=response_text, 
                rag_grounded=rag_active
            )
    
    except Exception as e:
        return ChatResponse(success=False, response="", error=str(e))


@app.post("/api/transcribe")
async def transcribe(
    audio: UploadFile = File(...), 
    language: str = Form("hi"),
    stt_model: str = Form("whisper-base"),
    stt_engine: str = Form("whisper")
):
    """Transcribe audio using selected STT engine and model"""
    try:
        # Save uploaded file
        with tempfile.NamedTemporaryFile(suffix=".webm", delete=False) as tmp_file:
            content = await audio.read()
            tmp_file.write(content)
            tmp_path = tmp_file.name
        
        try:
            # Select STT engine
            current_key = os.getenv("GROQ_API_KEY", "")
            print(f"🎤 Transcribing using key: {current_key[:6]}...{current_key[-4:] if current_key else ''}")
            
            if stt_engine == "reverie":
                from reverie_stt import get_reverie_instance
                stt = get_reverie_instance()
            elif stt_engine == "groq-whisper":
                from groq_whisper import get_groq_whisper_instance
                stt = get_groq_whisper_instance()
            else:  # whisper (default)
                model_size = stt_model.replace("whisper-", "")
                stt = get_whisper_instance(model_size=model_size)
            
            text, confidence, detected_lang = stt.transcribe_audio_file(tmp_path, language)
            
            return {
                "success": True,
                "text": text,
                "confidence": confidence,
                "detected_language": detected_lang,
                "engine": stt_engine,
                "model": stt_model
            }
        finally:
            # Cleanup
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)
    
    except Exception as e:
        error_msg = str(e)
        print(f"❌ Transcription error: {error_msg}")
        
        if "invalid_api_key" in error_msg.lower() or "api_key_invalid" in error_msg.lower():
            error_msg = "Invalid Groq API Key. Please check your .env file."
        elif "rate_limit" in error_msg.lower() or "quota" in error_msg.lower():
            error_msg = "Groq Rate Limit exceeded. Please try again in 1 minute."
            
        return {
            "success": False,
            "text": "",
            "confidence": 0.0,
            "detected_language": language,
            "error": error_msg
        }


@app.post("/api/speak")
async def speak(
    text: str = Form(...), 
    language: str = Form("hi"), 
    slow: bool = Form(False),
    tts_engine: str = Form("edge"),
    tts_speed: float = Form(1.0)
):
    """Convert text to speech using selected TTS engine"""
    try:
        if not text or not text.strip():
            raise HTTPException(status_code=400, detail="Text cannot be empty")
        
        # Get TTS instance with selected engine
        tts = get_tts_instance(engine=tts_engine)
        audio_file = tts.text_to_speech_file(text, language, slow, rate=tts_speed)
        
        # Return audio file
        return FileResponse(
            audio_file,
            media_type="audio/mpeg",
            headers={"Content-Disposition": "attachment; filename=speech.mp3"}
        )
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/voice-chat")
async def voice_chat(
    audio: UploadFile = File(...),
    language: str = Form("hi"),
    stt_engine: str = Form("whisper"),
    stt_model: str = Form("base"),
    tts_engine: str = Form("edge"),
    tts_speed: float = Form(1.0),
    active_tools: str = Form("[]"),
    conversation_history: str = Form("[]")
):
    """
    Complete voice-to-voice conversation pipeline
    
    Flow: Audio Input → STT → LLM → TTS → Audio Output
    """
    tmp_input_path = None
    
    try:
        # Parse conversation history
        try:
            history = json.loads(conversation_history)
        except:
            history = []
        
        # Save uploaded audio file
        with tempfile.NamedTemporaryFile(suffix=".webm", delete=False) as tmp_file:
            content = await audio.read()
            tmp_file.write(content)
            tmp_input_path = tmp_file.name
        
        # Get pipeline instance
        pipeline = get_pipeline_instance(
            stt_engine=stt_engine,
            stt_model=stt_model.replace("whisper-", ""),
            tts_engine=tts_engine
        )
        
        # Parse tools
        try:
            tools_list = json.loads(active_tools)
        except:
            tools_list = []
            
        # Process voice input through complete pipeline
        result = pipeline.process_voice_input(
            audio_file_path=tmp_input_path,
            language=language,
            conversation_history=history,
            tts_speed=tts_speed,
            rag_active="retrieval_system" in tools_list,
            knowledge_base=RAG_KNOWLEDGE_BASE
        )
        
        # Prepare response
        if result["success"]:
            # Read audio file and convert to base64 for direct transfer
            import base64
            with open(result["audio_file"], 'rb') as audio_file:
                audio_data = audio_file.read()
                audio_base64 = base64.b64encode(audio_data).decode('utf-8')
            
            # Generate data URL for audio
            audio_url = f"data:audio/mpeg;base64,{audio_base64}"
            
            # Clean up the temporary TTS file
            try:
                os.unlink(result["audio_file"])
            except:
                pass
            
            return {
                "success": True,
                "transcription": result["transcription"],
                "transcription_confidence": result["transcription_confidence"],
                "detected_language": result["detected_language"],
                "llm_response": result["llm_response"],
                "audio_url": audio_url,
                "timings": result["timings"],
                "rag_grounded": result.get("rag_grounded", False)
            }
        else:
            return {
                "success": False,
                "error": result.get("error", "Unknown error"),
                "transcription": "",
                "transcription_confidence": 0.0,
                "detected_language": language,
                "llm_response": "",
                "audio_url": None,
                "timings": {}
            }
    
    except Exception as e:
        print(f"Voice chat error: {e}")
        import traceback
        traceback.print_exc()
        
        return {
            "success": False,
            "error": str(e),
            "transcription": "",
            "transcription_confidence": 0.0,
            "detected_language": language,
            "llm_response": "",
            "audio_url": None,
            "timings": {}
        }
    
    finally:
        # Cleanup input file
        if tmp_input_path and os.path.exists(tmp_input_path):
            try:
                os.unlink(tmp_input_path)
            except:
                pass



# Startup
@app.on_event("startup")
async def startup():
    print("=" * 70)
    print("Multi-Model Voice AI Platform")
    print("=" * 70)
    print(f"Groq LLM: {'Configured' if GROQ_API_KEY else 'NOT CONFIGURED'}")
    print("STT: Whisper (tiny/base/small/medium/large), Reverie")
    print("TTS: gTTS (Free), Google Cloud TTS")
    print("=" * 70)
    print("Chat: http://localhost:5000")
    print("STT: http://localhost:5000/whisper")
    print("TTS: http://localhost:5000/tts")
    print("AI Voice Chat: http://localhost:5000/ai-talk")
    print("=" * 70)


if __name__ == "__main__":
    import uvicorn
    # Get port from environment variable for Render/Heroku support
    port = int(os.environ.get("PORT", 5000))
    # Bind to 0.0.0.0 to allow external access in cloud environments
    uvicorn.run("app_simple:app", host="0.0.0.0", port=port, reload=False)
