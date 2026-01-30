# Agentic AI Components 🤖

Modular architecture for intelligent task execution using the Planner-Executor-Evaluator pattern.

---

## 📁 Structure

```
agentic/
├── __init__.py      # Package initialization
├── planner.py       # Strategic planning component
├── executor.py      # Step execution component
└── evaluator.py     # Quality evaluation component
```

---

## 🎯 Components

### 1. **Planner** (`planner.py`)

**Purpose:** Analyzes queries and creates execution plans

**Key Features:**
- Breaks down complex queries into steps
- Estimates task complexity
- Identifies required tools/resources
- Determines context requirements

**Usage:**
```python
from agentic import Planner, Plan

planner = Planner(groq_client)
plan = await planner.create_plan("Plan a trip to Japan", language="en")

print(plan.steps)  # List of execution steps
print(plan.complexity)  # "simple", "medium", or "complex"
```

**Output Example:**
```python
Plan(
    task_description="Plan a trip to Japan",
    steps=[
        "Research flight options",
        "Find accommodation in Tokyo",
        "List must-see attractions",
        "Create 7-day itinerary",
        "Calculate budget"
    ],
    estimated_complexity="complex",
    tools_needed=["web_search", "booking_apis"],
    context_required=False
)
```

---

### 2. **Executor** (`executor.py`)

**Purpose:** Executes plan steps systematically

**Key Features:**
- Executes each step sequentially
- Maintains context between steps
- Handles errors gracefully
- Builds cumulative knowledge

**Usage:**
```python
from agentic import Executor, ExecutionResult

executor = Executor(groq_client)
executor.set_conversation_history(history)  # Optional

results = await executor.execute_plan(plan, language="en")

for result in results:
    print(f"Step {result.step_number}: {result.output}")
```

**Output Example:**
```python
[
    ExecutionResult(
        step_number=1,
        step_description="Research flight options",
        output="Direct flights from major US cities to Tokyo...",
        success=True
    ),
    ExecutionResult(
        step_number=2,
        step_description="Find accommodation",
        output="Top hotels in Tokyo: Hyatt Regency...",
        success=True
    ),
    # ... more results
]
```

---

### 3. **Evaluator** (`evaluator.py`)

**Purpose:** Evaluates execution quality and provides feedback

**Key Features:**
- Assesses answer completeness
- Calculates quality score (0.0-1.0)
- Identifies issues and gaps
- Provides improvement feedback
- Determines if retry needed

**Usage:**
```python
from agentic import Evaluator, Evaluation

evaluator = Evaluator(groq_client)
evaluation = await evaluator.evaluate(
    plan=plan,
    results=results,
    original_query="Plan a trip to Japan",
    language="en"
)

print(f"Quality: {evaluation.quality_score}")
print(f"Complete: {evaluation.completeness}")
print(f"Retry needed: {evaluation.retry_needed}")
```

**Output Example:**
```python
Evaluation(
    success=True,
    quality_score=0.94,
    completeness="complete",
    issues=[],
    retry_needed=False,
    feedback_for_planner=None
)
```

---

## 🔄 Complete Workflow

### **Basic Loop:**

```python
from groq import Groq
from agentic import Planner, Executor, Evaluator

# Initialize
groq_client = Groq(api_key=os.getenv("GROQ_API_KEY"))
planner = Planner(groq_client)
executor = Executor(groq_client)
evaluator = Evaluator(groq_client)

# User query
query = "Explain quantum computing and its applications"

# 1. PLAN
plan = await planner.create_plan(query, language="en")

# 2. EXECUTE
results = await executor.execute_plan(plan, language="en")

# 3. EVALUATE
evaluation = await evaluator.evaluate(
    plan=plan,
    results=results,
    original_query=query,
    language="en"
)

# 4. ITERATE if needed
if evaluation.retry_needed:
    # Refine query with feedback
    refined_query = f"{query}\n\nImprove: {evaluation.feedback_for_planner}"
    plan = await planner.create_plan(refined_query, language="en")
    # ... repeat execution and evaluation
```

---

## 🔁 Iterative Refinement Loop

```python
max_iterations = 3
iteration = 0

while iteration < max_iterations:
    iteration += 1
    
    # Plan
    plan = await planner.create_plan(query, language)
    
    # Execute
    results = await executor.execute_plan(plan, language)
    
    # Evaluate
    evaluation = await evaluator.evaluate(plan, results, query, language)
    
    # Check if good enough
    if evaluation.quality_score > 0.9 and not evaluation.retry_needed:
        break  # Success!
    
    # Refine for next iteration
    if evaluation.retry_needed:
        query = f"{query}\n\nFeedback: {evaluation.feedback_for_planner}"
```

---

## 📊 Data Flow

```
User Query
    ↓
┌─────────────┐
│  PLANNER    │ → Plan (steps, complexity, tools)
└─────────────┘
    ↓
┌─────────────┐
│  EXECUTOR   │ → ExecutionResults (outputs per step)
└─────────────┘
    ↓
┌─────────────┐
│ EVALUATOR   │ → Evaluation (quality, feedback)
└─────────────┘
    ↓
┌─────────────┐
│   LOOP?     │ → If quality low, refine and retry
└─────────────┘
    ↓
Final Response
```

---

## 🎨 Design Patterns

### **1. Separation of Concerns**
- Each component has one responsibility
- Clean interfaces between components
- Easy to test and maintain

### **2. Strategy Pattern**
- Planner creates strategy (plan)
- Executor implements strategy
- Evaluator validates strategy

### **3. Chain of Responsibility**
- Each component processes and passes to next
- Can add/remove components easily
- Flexible workflow

---

## 🔧 Advanced Features

### **Context Management:**
```python
# Pass conversation history
executor.set_conversation_history([
    {"role": "user", "content": "Previous question"},
    {"role": "assistant", "content": "Previous answer"}
])
```

### **Error Handling:**
```python
for result in results:
    if not result.success:
        print(f"Step {result.step_number} failed: {result.error}")
```

### **Quality Thresholds:**
```python
if evaluation.quality_score < 0.7:
    print("Low quality - retrying")
elif evaluation.completeness == "partial":
    print("Partial answer - refining")
else:
    print("Success!")
```

---

## 📈 Benefits

### **Modularity:**
✅ Each component can be updated independently
✅ Easy to add new features
✅ Clean, maintainable code

### **Quality:**
✅ Self-evaluating responses
✅ Iterative improvement
✅ Transparent workflow

### **Flexibility:**
✅ Can swap components
✅ Can add new evaluation criteria
✅ Can integrate external tools

---

## 🧪 Testing

### **Test Individual Components:**
```python
# Test planner
plan = await planner.create_plan("Test query", "en")
assert len(plan.steps) > 0
assert plan.complexity in ["simple", "medium", "complex"]

# Test executor
results = await executor.execute_plan(plan, "en")
assert all(r.success for r in results)

# Test evaluator
evaluation = await evaluator.evaluate(plan, results, "query", "en")
assert 0.0 <= evaluation.quality_score <= 1.0
```

---

## 🚀 Integration Example

### **With Voice Pipeline:**
```python
# In voice_pipeline.py or agentic_engine.py
from agentic import Planner, Executor, Evaluator

class JARVISAgent:
    def __init__(self, groq_client):
        self.planner = Planner(groq_client)
        self.executor = Executor(groq_client)
        self.evaluator = Evaluator(groq_client)
    
    async def process_query(self, query, language):
        plan = await self.planner.create_plan(query, language)
        results = await self.executor.execute_plan(plan, language)
        evaluation = await self.evaluator.evaluate(
            plan, results, query, language
        )
        return plan, results, evaluation
```

---

## 📝 Summary

| Component | Input | Output | Purpose |
|-----------|-------|--------|---------|
| **Planner** | Query | Plan | Break down task |
| **Executor** | Plan | Results | Execute steps |
| **Evaluator** | Plan + Results | Evaluation | Assess quality |

---

**Modular, scalable, and production-ready!** ✅

Each component can be used independently or together in the complete Planner-Executor-Evaluator loop. 🚀
