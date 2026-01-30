"""
JARVIS Agentic Engine - Simplified Interface
Uses modular Planner-Executor-Evaluator architecture
"""

import os
from typing import List, Optional, Dict
from groq import Groq
from dotenv import load_dotenv

# Import modular components
from agentic import JARVISAgentOrchestrator, AgentResponse

# Load environment
load_dotenv()


class JARVISAgent:
    """
    JARVIS Agentic AI Assistant
    Simplified interface using modular Planner-Executor-Evaluator components
    """
    
    def __init__(
        self,
        groq_api_key: Optional[str] = None,
        max_iterations: int = 3,
        quality_threshold: float = 0.85
    ):
        """
        Initialize JARVIS Agent
        
        Args:
            groq_api_key: Groq API key (or use GROQ_API_KEY env var)
            max_iterations: Maximum refinement iterations
            quality_threshold: Minimum quality score
        """
        # Get API key
        api_key = groq_api_key or os.getenv("GROQ_API_KEY")
        if not api_key:
            raise ValueError("GROQ_API_KEY not found")
        
        # Initialize Groq client
        self.groq_client = Groq(api_key=api_key)
        
        # Initialize orchestrator with modular components
        self.orchestrator = JARVISAgentOrchestrator(
            groq_client=self.groq_client,
            max_iterations=max_iterations,
            quality_threshold=quality_threshold
        )
        
        print("\n" + "="*70)
        print("🤖 JARVIS AGENTIC ENGINE - MODULAR ARCHITECTURE")
        print("="*70)
        print("✓ Planner component loaded")
        print("✓ Executor component loaded")
        print("✓ Evaluator component loaded")
        print("✓ Orchestrator initialized")
        print("="*70 + "\n")
    
    async def process_query(
        self,
        user_query: str,
        language: str = "en",
        conversation_context: Optional[List] = None
    ) -> Dict:
        """
        Process user query through agentic workflow
        
        Args:
            user_query: User's question or request
            language: Response language (en, hi, mr)
            conversation_context: Previous conversation history
            
        Returns:
            Dictionary with response and metadata
        """
        # Process through orchestrator
        agent_response: AgentResponse = await self.orchestrator.process_query(
            user_query=user_query,
            language=language,
            conversation_context=conversation_context
        )
        
        # Format response for API
        result = {
            "response": agent_response.final_response,
            "plan": {
                "task": agent_response.plan.task_description,
                "steps": agent_response.plan.steps,
                "complexity": agent_response.plan.estimated_complexity,
                "tools": agent_response.plan.tools_needed
            },
            "execution": [
                {
                    "step": r.step_number,
                    "description": r.step_description,
                    "output": r.output,
                    "success": r.success
                }
                for r in agent_response.execution_results
            ],
            "evaluation": {
                "success": agent_response.evaluation.success,
                "quality_score": agent_response.evaluation.quality_score,
                "completeness": agent_response.evaluation.completeness,
                "issues": agent_response.evaluation.issues
            },
            "metadata": {
                "iterations": agent_response.iterations,
                "quality": agent_response.evaluation.quality_score,
                "steps_completed": agent_response.metadata["steps_completed"],
                "total_steps": agent_response.metadata["total_steps"],
                "complexity": agent_response.plan.estimated_complexity
            }
        }
        
        return result
    
    def reset(self):
        """Reset agent to initial state"""
        self.orchestrator.reset()


# Factory function for backward compatibility
def get_jarvis_agent(
    groq_api_key: Optional[str] = None,
    max_iterations: int = 3,
    quality_threshold: float = 0.85
) -> JARVISAgent:
    """
    Get or create JARVIS Agent instance
    
    Args:
        groq_api_key: Groq API key
        max_iterations: Maximum iterations
        quality_threshold: Quality threshold
        
    Returns:
        JARVISAgent instance
    """
    return JARVISAgent(
        groq_api_key=groq_api_key,
        max_iterations=max_iterations,
        quality_threshold=quality_threshold
    )


# Example usage
if __name__ == "__main__":
    import asyncio
    
    async def test():
        print("Testing JARVIS Agentic Engine...")
        
        # Initialize agent
        agent = JARVISAgent()
        
        # Test query
        result = await agent.process_query(
            user_query="Explain quantum computing in simple terms",
            language="en"
        )
        
        print("\n" + "="*70)
        print("RESPONSE:")
        print("="*70)
        print(result["response"])
        print("\n" + "="*70)
        print("METADATA:")
        print("="*70)
        print(f"Quality: {result['metadata']['quality']:.2f}")
        print(f"Iterations: {result['metadata']['iterations']}")
        print(f"Complexity: {result['metadata']['complexity']}")
        print(f"Steps: {result['metadata']['steps_completed']}/{result['metadata']['total_steps']}")
        print("="*70)
    
    asyncio.run(test())
