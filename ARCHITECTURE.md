# System Architecture Document

This document details the architectural design, agent lifecycle, decision flows, and memory systems of the JARVIS Multi-Model Voice AI Platform.

---

## 1. High-Level Architecture
The system follows a modular pipeline architecture that decouples input processing, cognitive reasoning, and output generation.

```mermaid
graph TD
    A[User Voice Input] --> B[STT Engine]
    B --> C[Text Transcription]
    C --> D[Cognitive Engine]
    
    subgraph "Cognitive Engine"
        D1[Context Retrieval]
        D2[RAG Knowledge Base]
        D3[LLM Reasoning]
        D1 <--> D2
        D3 <--> D1
    end
    
    D3 --> E[Response Generation]
    E --> F[TTS Engine]
    F --> G[Audio Response]
    
    subgraph "Persistence"
        H[IndexedDB/JARVIS Memory]
    end
    
    D3 <--> H
```

---

## 2. Agent Lifecycle & Decision Flow
The Agentic mode utilizes a Planner-Executor-Evaluator pattern to handle complex, multi-step tasks.

### Decision Flow:
1.  **Intake**: User command is transcribed.
2.  **Phase 1: Planning**: The Planner LLM breaks the task into logical sub-tasks (e.g., Search -> Extract -> Summarize).
3.  **Phase 2: Execution**:
    - The Executor uses the **RL State Engine** to determine the best tool (Web Search, Wikipedia, Browser Control).
    - Results are buffered into the scratchpad memory.
4.  **Phase 3: Evaluation**: The Evaluator checks if the current results satisfy the original user intent.
    - If **Incomplete**: Loop back to Phase 2.
    - If **Complete**: Generate the final verbal and visual response.

---

## 3. Memory System
JARVIS utilizes a dual-layer memory system:

### Layer 1: Short-Term (Context Window)
Managed via the `conversation_history` list passed in each API request. This maintains the immediate flow of the conversation.

### Layer 2: Long-Term (Persistent Memory)
- **Technology**: IndexedDB (browserside via `jarvis_memory.js`).
- **Data Points**: User transcription, AI response, sentiment, timings, and technical metadata.
- **Workflow**: Every interaction is automatically saved. Upon reload, the last 5 sessions are retrieved to restore context.

---

## 4. Prompt Engineering
The system utilizes structured system prompts to define agent behavior:

- **System Prompt**: Defines the persona (Knowledgeable, Professional, JARVIS).
- **RAG Prompt**: Instructs the model to prioritize retrieved context over internal knowledge and to explicitly cite sources.
- **Planner Prompt**: Commands the model to output a strictly formatted JSON plan with discrete execution steps.

---

## 5. Security & Compliance
- **API Key Management**: Forced loading from `.env` with backend masking in logs.
- **Data Privacy**: Conversation history is stored locally in the user's browser (IndexedDB), giving the user direct control over their data footprint.
