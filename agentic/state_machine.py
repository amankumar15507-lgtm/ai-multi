"""
True Agentic Workflow with State Machine
Implements Planner → Executor → Evaluator loop with feedback
"""

from enum import Enum
from typing import Dict, List, Optional
from dataclasses import dataclass
import json
from groq import Groq
import os


class AgentState(Enum):
    """States in the agentic workflow"""
    IDLE = "idle"
    PLANNING = "planning"
    EXECUTING = "executing"
    EVALUATING = "evaluating"
    REFINING = "refining"
    COMPLETED = "completed"
    FAILED = "failed"


class Decision(Enum):
    """Evaluator decisions"""
    ACCEPT = "accept"
    REVISE_PLAN = "revise_plan"
    RETRY_EXECUTION = "retry_execution"
    FAILED = "failed"


@dataclass
class WorkflowContext:
    """Context that flows through the state machine"""
    task: str
    current_state: AgentState
    plan: Optional[str] = None
    execution_results: Optional[str] = None
    evaluation: Optional[Dict] = None
    iteration: int = 0
    max_iterations: int = 3
    quality_threshold: float = 7.0
    history: List[Dict] = None
    
    def __post_init__(self):
        if self.history is None:
            self.history = []


class AgenticStateMachine:
    """
    True Agentic Workflow with State Machine
    Planner → Executor → Evaluator with feedback loops
    """
    
    def __init__(self, groq_api_key: str = None, model: str = "llama-3.3-70b-versatile"):
        """Initialize the state machine"""
        self.groq_api_key = groq_api_key or os.getenv("GROQ_API_KEY")
        if not self.groq_api_key:
            raise ValueError("GROQ_API_KEY required")
        
        self.client = Groq(api_key=self.groq_api_key)
        self.model = model
        
        # State transition rules
        self.transitions = {
            AgentState.IDLE: [AgentState.PLANNING],
            AgentState.PLANNING: [AgentState.EXECUTING, AgentState.FAILED],
            AgentState.EXECUTING: [AgentState.EVALUATING, AgentState.FAILED],
            AgentState.EVALUATING: [
                AgentState.COMPLETED,  # Accept
                AgentState.PLANNING,   # Revise plan
                AgentState.EXECUTING,  # Retry execution
                AgentState.FAILED      # Give up
            ],
            AgentState.REFINING: [AgentState.EXECUTING],
            AgentState.COMPLETED: [],
            AgentState.FAILED: []
        }
        
        print("✓ Agentic State Machine initialized")
    
    def _call_llm(self, system_prompt: str, user_message: str) -> str:
        """Call Groq LLM"""
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_message}
                ],
                temperature=0.3,
                max_tokens=2048
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            return f"LLM Error: {str(e)}"
    
    def plan(self, context: WorkflowContext) -> WorkflowContext:
        """PLANNING STATE: Create or revise plan"""
        print(f"\n{'='*70}")
        print(f"📋 STATE: PLANNING (Iteration {context.iteration + 1}/{context.max_iterations})")
        print(f"{'='*70}")
        
        context.current_state = AgentState.PLANNING
        
        system_prompt = """You are an expert Task Planner.
Create detailed, actionable step-by-step plans.

Rules:
1. Return ONLY numbered steps
2. Each step must be specific and executable
3. Steps should be in logical order
4. Consider dependencies
5. Be thorough but concise

Format:
1. First step
2. Second step
3. Third step"""

        # Check if this is a revision
        if context.evaluation:
            user_message = f"""TASK: {context.task}

PREVIOUS PLAN:
{context.plan}

EXECUTION RESULTS:
{context.execution_results}

FEEDBACK FROM EVALUATOR:
{context.evaluation.get('feedback', 'No feedback')}
Issues: {context.evaluation.get('issues', [])}

Create an IMPROVED plan addressing the feedback."""
        else:
            user_message = f"Create a step-by-step plan for: {context.task}"
        
        plan = self._call_llm(system_prompt, user_message)
        context.plan = plan
        
        # Log to history
        context.history.append({
            "state": "PLANNING",
            "iteration": context.iteration,
            "output": plan
        })
        
        print(f"✓ Plan created:\n{plan[:200]}...")
        return context
    
    def execute(self, context: WorkflowContext) -> WorkflowContext:
        """EXECUTING STATE: Execute the plan"""
        print(f"\n{'='*70}")
        print(f"⚙️  STATE: EXECUTING")
        print(f"{'='*70}")
        
        context.current_state = AgentState.EXECUTING
        
        system_prompt = """You are an expert Task Executor.
Execute plans step-by-step and report results.

For each step:
1. Perform the action (simulate with reasoning)
2. Report what you found/did
3. Note any issues

Format:
Step 1: [Description]
Action: [What you did]
Result: [What you found]
Status: [Success/Warning/Failed]

Step 2: ...
"""

        user_message = f"""TASK: {context.task}

PLAN TO EXECUTE:
{context.plan}

Execute each step and report detailed results."""
        
        results = self._call_llm(system_prompt, user_message)
        context.execution_results = results
        
        # Log to history
        context.history.append({
            "state": "EXECUTING",
            "iteration": context.iteration,
            "output": results
        })
        
        print(f"✓ Execution complete:\n{results[:200]}...")
        return context
    
    def evaluate(self, context: WorkflowContext) -> WorkflowContext:
        """EVALUATING STATE: Assess quality and decide next action"""
        print(f"\n{'='*70}")
        print(f"🔍 STATE: EVALUATING")
        print(f"{'='*70}")
        
        context.current_state = AgentState.EVALUATING
        
        system_prompt = """You are a Quality Evaluator.
Assess task completion and decide next action.

Evaluate:
1. Completeness (0-10)
2. Accuracy (0-10)
3. Quality (0-10)
4. Issues found

Return JSON:
{
  "completeness": 8,
  "accuracy": 9,
  "quality": 8.5,
  "overall_score": 8.5,
  "issues": ["list any issues"],
  "feedback": "specific improvement suggestions",
  "decision": "accept|revise_plan|retry_execution|failed"
}

Decisions:
- accept: Quality >= 7.0 and no major issues
- revise_plan: Plan needs improvement
- retry_execution: Execution was poor
- failed: Unsolvable or max iterations reached"""

        user_message = f"""TASK: {context.task}

PLAN:
{context.plan}

EXECUTION RESULTS:
{context.execution_results}

ITERATION: {context.iteration + 1}/{context.max_iterations}
QUALITY THRESHOLD: {context.quality_threshold}

Evaluate and decide."""
        
        eval_response = self._call_llm(system_prompt, user_message)
        
        # Parse evaluation
        try:
            # Try to extract JSON
            import re
            json_match = re.search(r'\{.*\}', eval_response, re.DOTALL)
            if json_match:
                evaluation = json.loads(json_match.group())
            else:
                # Fallback
                evaluation = {
                    "overall_score": 5.0,
                    "decision": "accept",
                    "feedback": eval_response
                }
        except:
            evaluation = {
                "overall_score": 5.0,
                "decision": "accept",
                "feedback": eval_response
            }
        
        context.evaluation = evaluation
        
        # Log to history
        context.history.append({
            "state": "EVALUATING",
            "iteration": context.iteration,
            "output": evaluation
        })
        
        print(f"✓ Evaluation:")
        print(f"   Score: {evaluation.get('overall_score', 'N/A')}/10")
        print(f"   Decision: {evaluation.get('decision', 'N/A')}")
        print(f"   Feedback: {evaluation.get('feedback', 'N/A')[:100]}...")
        
        return context
    
    def transition(self, context: WorkflowContext) -> AgentState:
        """Determine next state based on evaluation"""
        if context.current_state == AgentState.IDLE:
            return AgentState.PLANNING
        
        elif context.current_state == AgentState.PLANNING:
            if context.plan:
                return AgentState.EXECUTING
            else:
                return AgentState.FAILED
        
        elif context.current_state == AgentState.EXECUTING:
            if context.execution_results:
                return AgentState.EVALUATING
            else:
                return AgentState.FAILED
        
        elif context.current_state == AgentState.EVALUATING:
            decision = context.evaluation.get('decision', 'accept')
            score = context.evaluation.get('overall_score', 0)
            
            # Check max iterations
            if context.iteration >= context.max_iterations - 1:
                print(f"⚠️  Max iterations reached ({context.max_iterations})")
                return AgentState.COMPLETED
            
            # Make decision
            if decision == "accept" or score >= context.quality_threshold:
                return AgentState.COMPLETED
            elif decision == "revise_plan":
                context.iteration += 1
                return AgentState.PLANNING
            elif decision == "retry_execution":
                context.iteration += 1
                return AgentState.EXECUTING
            else:
                return AgentState.FAILED
        
        else:
            return AgentState.COMPLETED
    
    def run(self, task: str, max_iterations: int = 3, quality_threshold: float = 7.0) -> Dict:
        """
        Run the complete agentic workflow
        
        Args:
            task: The task to complete
            max_iterations: Maximum refinement iterations
            quality_threshold: Minimum quality score to accept (0-10)
            
        Returns:
            Final workflow context with results
        """
        print(f"\n{'#'*70}")
        print(f"🤖 AGENTIC STATE MACHINE WORKFLOW")
        print(f"{'#'*70}")
        print(f"Task: {task}")
        print(f"Max Iterations: {max_iterations}")
        print(f"Quality Threshold: {quality_threshold}/10")
        print(f"{'#'*70}\n")
        
        # Initialize context
        context = WorkflowContext(
            task=task,
            current_state=AgentState.IDLE,
            max_iterations=max_iterations,
            quality_threshold=quality_threshold
        )
        
        # State machine loop
        while context.current_state not in [AgentState.COMPLETED, AgentState.FAILED]:
            # Execute current state
            if context.current_state == AgentState.IDLE:
                next_state = AgentState.PLANNING
            elif context.current_state == AgentState.PLANNING:
                context = self.plan(context)
                next_state = self.transition(context)
            elif context.current_state == AgentState.EXECUTING:
                context = self.execute(context)
                next_state = self.transition(context)
            elif context.current_state == AgentState.EVALUATING:
                context = self.evaluate(context)
                next_state = self.transition(context)
            else:
                break
            
            # Transition to next state
            print(f"\n🔄 Transition: {context.current_state.value} → {next_state.value}")
            context.current_state = next_state
        
        # Final summary
        print(f"\n{'='*70}")
        print(f"✅ WORKFLOW {context.current_state.value.upper()}")
        print(f"{'='*70}")
        print(f"Total Iterations: {context.iteration + 1}")
        if context.evaluation:
            print(f"Final Score: {context.evaluation.get('overall_score', 'N/A')}/10")
        print(f"{'='*70}\n")
        
        return {
            "success": context.current_state == AgentState.COMPLETED,
            "task": task,
            "plan": context.plan,
            "results": context.execution_results,
            "evaluation": context.evaluation,
            "iterations": context.iteration + 1,
            "final_state": context.current_state.value,
            "history": context.history
        }


# Test the state machine
if __name__ == "__main__":
    import sys
    
    # Check for API key
    if not os.getenv("GROQ_API_KEY"):
        print("❌ GROQ_API_KEY not set!")
        sys.exit(1)
    
    # Initialize
    machine = AgenticStateMachine()
    
    # Run workflow
    task = "Research the top 3 programming languages in 2024 and compare their features"
    results = machine.run(task, max_iterations=3, quality_threshold=7.0)
    
    # Display results
    print("\n" + "="*70)
    print("FINAL RESULTS")
    print("="*70)
    print(f"Success: {results['success']}")
    print(f"Iterations: {results['iterations']}")
    print(f"\nPlan:\n{results['plan']}")
    print(f"\nResults:\n{results['results']}")
    print(f"\nEvaluation: {results['evaluation']}")
