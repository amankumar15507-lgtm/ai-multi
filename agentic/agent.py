"""
JARVIS Agent - Orchestrator
Coordinates Planner, Executor, and Evaluator components
"""

from dataclasses import dataclass
from typing import List, Optional, Dict
from enum import Enum
from groq import Groq
from .planner import Planner, Plan
from .executor import Executor, ExecutionResult
from .evaluator import Evaluator, Evaluation


class AgentState(Enum):
    """Agent workflow states"""
    IDLE = "idle"
    LISTENING = "listening"
    PLANNING = "planning"
    EXECUTING = "executing"
    EVALUATING = "evaluating"
    RESPONDING = "responding"
    COMPLETE = "complete"
    ERROR = "error"


@dataclass
class AgentResponse:
    """Complete agent response with metadata"""
    final_response: str
    plan: Plan
    execution_results: List[ExecutionResult]
    evaluation: Evaluation
    iterations: int
    state_trace: List[str]
    metadata: Dict


class JARVISAgentOrchestrator:
    """
    Orchestrates the Planner-Executor-Evaluator loop
    Manages state transitions and iterative refinement
    """
    
    def __init__(
        self,
        groq_client: Groq,
        max_iterations: int = 3,
        quality_threshold: float = 0.85
    ):
        """
        Initialize JARVIS Agent Orchestrator
        
        Args:
            groq_client: Groq API client
            max_iterations: Maximum refinement iterations
            quality_threshold: Minimum quality score to accept
        """
        self.groq_client = groq_client
        self.max_iterations = max_iterations
        self.quality_threshold = quality_threshold
        
        # Initialize components
        self.planner = Planner(groq_client)
        self.executor = Executor(groq_client)
        self.evaluator = Evaluator(groq_client)
        
        # State management
        self.state = AgentState.IDLE
        self.state_history = []
        self.iteration_count = 0
        
        print("✓ JARVIS Agent Orchestrator initialized")
        print(f"  Max iterations: {max_iterations}")
        print(f"  Quality threshold: {quality_threshold}")
    
    def transition_to(self, new_state: AgentState):
        """Transition to new state with logging"""
        old_state = self.state
        self.state = new_state
        self.state_history.append(new_state.value)
        print(f"🔄 State: {old_state.value} → {new_state.value}")
    
    async def process_query(
        self,
        user_query: str,
        language: str = "en",
        conversation_context: Optional[List] = None
    ) -> AgentResponse:
        """
        Process user query through complete agentic workflow
        
        Args:
            user_query: User's question or request
            language: Response language code
            conversation_context: Previous conversation messages
            
        Returns:
            AgentResponse with complete workflow results
        """
        print(f"\n{'='*70}")
        print(f"🤖 JARVIS AGENT: Processing query")
        print(f"{'='*70}")
        print(f"Query: {user_query}")
        print(f"Language: {language}")
        print(f"{'='*70}\n")
        
        self.transition_to(AgentState.LISTENING)
        self.iteration_count = 0
        
        # Set conversation context for executor
        if conversation_context:
            self.executor.set_conversation_history(conversation_context)
        
        # Store original query
        original_query = user_query
        plan = None
        execution_results = None
        evaluation = None
        
        # Iterative refinement loop
        while self.iteration_count < self.max_iterations:
            self.iteration_count += 1
            print(f"\n{'─'*70}")
            print(f"🔁 ITERATION {self.iteration_count}/{self.max_iterations}")
            print(f"{'─'*70}\n")
            
            # PLANNING PHASE
            self.transition_to(AgentState.PLANNING)
            plan = await self.planner.create_plan(user_query, language)
            
            # EXECUTION PHASE
            self.transition_to(AgentState.EXECUTING)
            execution_results = await self.executor.execute_plan(plan, language)
            
            # EVALUATION PHASE
            self.transition_to(AgentState.EVALUATING)
            evaluation = await self.evaluator.evaluate(
                plan=plan,
                results=execution_results,
                original_query=original_query,
                language=language
            )
            
            # Check quality
            if evaluation.success and evaluation.quality_score >= self.quality_threshold:
                print(f"\n✅ Quality threshold met: {evaluation.quality_score:.2f}")
                break
            
            # Check if retry needed
            if not evaluation.retry_needed:
                print(f"\n⚠️ Quality below threshold but no retry needed")
                break
            
            # Refine query for next iteration
            if self.iteration_count < self.max_iterations:
                print(f"\n🔄 Quality: {evaluation.quality_score:.2f} - Retrying with feedback")
                user_query = f"{original_query}\n\nFeedback: {evaluation.feedback_for_planner}"
        
        # FINAL RESPONSE GENERATION
        self.transition_to(AgentState.RESPONDING)
        final_response = await self._generate_final_response(
            original_query=original_query,
            plan=plan,
            results=execution_results,
            language=language
        )
        
        self.transition_to(AgentState.COMPLETE)
        
        # Build metadata
        metadata = {
            "iterations": self.iteration_count,
            "quality_score": evaluation.quality_score if evaluation else 0.0,
            "completeness": evaluation.completeness if evaluation else "unknown",
            "complexity": plan.estimated_complexity if plan else "unknown",
            "steps_completed": sum(1 for r in execution_results if r.success) if execution_results else 0,
            "total_steps": len(plan.steps) if plan else 0,
            "state_trace": self.state_history.copy()
        }
        
        response = AgentResponse(
            final_response=final_response,
            plan=plan,
            execution_results=execution_results,
            evaluation=evaluation,
            iterations=self.iteration_count,
            state_trace=self.state_history.copy(),
            metadata=metadata
        )
        
        print(f"\n{'='*70}")
        print(f"✅ AGENT COMPLETE")
        print(f"{'='*70}")
        print(f"Iterations: {self.iteration_count}")
        print(f"Quality: {evaluation.quality_score:.2f}")
        print(f"Steps: {metadata['steps_completed']}/{metadata['total_steps']}")
        print(f"{'='*70}\n")
        
        return response
    
    async def _generate_final_response(
        self,
        original_query: str,
        plan: Plan,
        results: List[ExecutionResult],
        language: str
    ) -> str:
        """
        Generate polished final response from execution results
        
        Args:
            original_query: User's original question
            plan: Execution plan
            results: Step execution results
            language: Response language
            
        Returns:
            Polished final response string
        """
        print("💬 Generating final response...")
        
        # Combine all successful step outputs
        combined = "\n\n".join([
            f"{r.step_description}: {r.output}"
            for r in results if r.success
        ])
        
        final_prompt = f"""You are JARVIS, an intelligent AI assistant.

Original Question: "{original_query}"

I have completed the following analysis:
{combined}

Now, provide a final, polished response to the user in {language}. 
Make it:
- Natural and conversational
- Clear and well-organized
- Complete and helpful
- In the correct language ({language})

Response:"""
        
        response = self.groq_client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {"role": "system", "content": f"You are JARVIS, an intelligent and helpful AI assistant. Respond in {language}."},
                {"role": "user", "content": final_prompt}
            ],
            temperature=0.8,
            max_tokens=500
        )
        
        final_text = response.choices[0].message.content.strip()
        print(f"✓ Final response generated ({len(final_text)} chars)")
        
        return final_text
    
    def get_metadata(self) -> Dict:
        """Get current workflow metadata"""
        return {
            "state": self.state.value,
            "iteration": self.iteration_count,
            "state_history": self.state_history.copy()
        }
    
    def reset(self):
        """Reset agent to initial state"""
        self.state = AgentState.IDLE
        self.state_history = []
        self.iteration_count = 0
        print("🔄 Agent reset to idle state")
