# JARVIS Multi-Model Voice AI Platform

A professional, enterprise-grade Voice AI assistant platform integrating high-performance Speech-to-Text (STT), Retrieval-Augmented Generation (RAG), and Agentic Workflows.

---

## Core Capabilities

### 1. Multilingual Voice Interaction
High-fidelity voice conversation support for multiple languages:
- English
- Hindi
- Marathi
The system identifies the language of input and can provide translated responses via the integrated translation layer.

### 2. Retrieval-Augmented Generation (RAG)
The Knowledge Base system allows JARVIS to provide grounded answers based on user-provided documents:
- Supports .txt and .pdf file uploads.
- Automatic document chunking (500-character segments with overlap) for precise retrieval.
- Semantic keyword-based matching with stop-word filtering.
- Visual grounding indicators for verified responses.

### 3. Agentic Workflow (AutoGen & CrewAI)
Advanced task execution using a multi-agent orchestration model:
- Planner: Breaks down complex requests into actionable steps.
- Executor: Navigates the web and uses tools to gather information.
- Evaluator: Ensures the final output satisfies quality and completeness standards.
- Parallel Processing: JARVIS provides immediate verbal feedback while the agent works on deeper tasks in the background.

### 4. Advanced Audio Control
- Granular Text-to-Speech (TTS) speed adjustment (0.5x to 2.0x).
- Support for multiple TTS engines (Edge-TTS, Google TTS, Cloud TTS).
- Multi-model STT fallback (Whisper Tiny/Base/Small/Medium/Large).

---

## System Workflow & Architecture

The system operates on an advanced parallel execution model, providing immediate verbal feedback while simultaneously processing complex agentic tasks.

```mermaid
graph TD
    Input([Voice Input]) --> STT[STT Engine: Whisper/Groq]
    STT --> Router{Agentic Mode?}
    
    %% Normal Path
    Router -- No --> LLM[Groq LLM Response]
    LLM --> TTS[TTS Engine]
    
    %% Parallel Agentic Path
    Router -- Yes --> ParallelProcess[Parallel Workflow Dispatcher]
    
    subgraph "Immediate Response Path"
        ParallelProcess --> QuickLLM[LLM: Immediate Feedback]
        QuickLLM --> TTS_Quick[TTS Engine]
        TTS_Quick --> Audio_Quick([Immediate Voice Feedback])
    end
    
    subgraph "Background Agent Task"
        ParallelProcess --> CrewAI[CrewAI Agent System]
        CrewAI --> Planner[Planner: Task Decomposition]
        Planner --> Executor[Executor: Browser/Web Tools]
        Executor --> Evaluator[Evaluator: Result Verification]
        Evaluator -- Complete --> FinalResult[Final Agent Result]
    end
    
    FinalResult --> TTS_Final[TTS Engine]
    TTS_Final --> Audio_Final([Final Task Audio])

    %% Memory and RAG
    LLM <--> RAG[RAG Knowledge Base]
    QuickLLM <--> RAG
    CrewAI <--> Memory[IndexedDB Session Memory]
```

- **Backend**: FastAPI (Python)
- **LLM**: Groq (Llama 3.3, Llama 3.1)
- **STT**: OpenAI Whisper / Groq Whisper / Reverie
- **TTS**: Microsoft Edge-TTS / Google gTTS / Google Cloud TTS
- **Storage**: JARVIS Memory System (IndexedDB for session persistence)
- **Frontend**: Vanilla JavaScript / HTML5 / CSS3 (Modern Glassmorphism Design)

---

## Installation and Setup

### Prerequisites
- Python 3.10 or higher
- Groq API Key
- pypdf (for PDF support)

### Configuration
1. Clone the repository to your local machine.
2. Create a `.env` file in the root directory.
3. Add your credentials:
   ```env
   GROQ_API_KEY=your_api_key_here
   ```

### Running the Application
Execute the following command in the project root:
```powershell
python app_simple.py
```
The server will start at `http://localhost:5000`.

---

## Vercel Deployment

The project is configured for seamless deployment on Vercel using Python Serverless Functions.

### Deployment Steps
1. Install the Vercel CLI: `npm i -g vercel`
2. Link your project: `vercel link`
3. Add environment variables on the Vercel Dashboard:
   - `GROQ_API_KEY`: Your Groq API key.
4. Deploy: `vercel --prod`

The `vercel.json` file handles all routing and mounts the static assets correctly for the serverless environment.

---

## Interface Access
- **AI Voice Chat**: `http://localhost:5000/ai-talk` (Main interface)
- **Standard Chat**: `http://localhost:5000/`
- **Whisper Testing**: `http://localhost:5000/whisper`
- **TTS Testing**: `http://localhost:5000/tts`

---

## Project Structure
- `app_simple.py`: Core FastAPI application and API routes.
- `voice_pipeline.py`: Main orchestration logic for the voice-to-voice loop.
- `agentic/`: Contains tools, planning engines, and agent configurations.
- `templates/`: HTML5 interface templates with modern UI components.
- `static/`: Visual assets and styling.
- `db/`: Clientside memory and session persistence logic.

---

## License
Proprietary and Confidential.
