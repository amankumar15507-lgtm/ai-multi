# Evaluation Transcripts

This document contains a representative set of interactions including successful completions, handled failures, and edge-case scenarios for the JARVIS platform.

---

## 1. Successful Interactions

### Scenario: RAG Grounded Query
- **User**: "What are the eligibility criteria mentioned in the uploaded PDF?"
- **System (Internal)**: RetrievalTool found 3 chunks in 'document.pdf'.
- **JARVIS**: "Based on the documents provided, you are eligible if you are above 18 years of age and a resident of Maharashtra. [GROUNDED]"
- **Result**: PASS.

### Scenario: Multi-Step Agentic Task
- **User**: "Find the latest gold prices in Mumbai and convert 10 grams to USD."
- **Planner**: [Step 1: Search gold price Mumbai, Step 2: Search USD/INR rate, Step 3: Calculate]
- **Executor**: Found 10g = 75,000 INR; 1 USD = 83 INR.
- **JARVIS**: "The current gold price in Mumbai is 75,000 rupees for 10 grams. At an exchange rate of 83 rupees per dollar, this is approximately 903 USD."
- **Result**: PASS.

---

## 2. Failed & Handled Scenarios

### Scenario: Empty Speech Detection
- **User**: (Silence)
- **STT**: No audio detected.
- **JARVIS**: [SYSTEM ALERT] "No speech detected. Please speak clearly and ensure your microphone is working."
- **Result**: HANDLED (User prompted to retry).

### Scenario: Invalid API Key
- **System**: Groq API returns 401 Unauthorized.
- **JARVIS**: [SYSTEM ALERT] "Invalid Groq API Key. Please check your .env file."
- **Result**: HANDLED (Clear error message provided).

---

## 3. Edge-Case Interactions

### Scenario: Language Code Switching (Hinglish)
- **User**: "JARVIS, mera application status check karo."
- **STT**: Detected 'hi'.
- **JARVIS**: "जी हाँ, मैं आपका आवेदन स्थिति (application status) चेक कर रहा हूँ। कृपया एक क्षण रुकें।"
- **Result**: PASS (Correct language handling).

### Scenario: Out-of-Scope RAG Request
- **User**: "Who won the World Cup in 1930?" (When Knowledge Base only contains Loan documents)
- **RAG**: No relevant results found.
- **JARVIS**: "I couldn't find information about the 1930 World Cup in your uploaded documents, but based on my general knowledge, Uruguay won the first FIFA World Cup."
- **Result**: PASS (Graceful fallback from RAG to general LLM knowledge).
