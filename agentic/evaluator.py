"""
Evaluator Component - Agentic AI System
Evaluates execution quality and provides feedback
"""

from dataclasses import dataclass
from typing import List, Optional
import json
from groq import Groq
from .planner import Plan
from .executor import ExecutionResult


@dataclass
class Evaluation:
    """Evaluation of execution results"""
    success: bool
    quality_score: float  # 0.0 to 1.0
    completeness: str  # "complete", "partial", "incomplete"
    issues: List[str]
    retry_needed: bool
    feedback_for_planner: Optional[str] = None


class Evaluator:
    """
    Evaluator Component
    Assesses quality of execution and provides feedback
    """
    
    def __init__(self, groq_client: Groq):
        """
        Initialize Evaluator
        
        Args:
            groq_client: Initialized Groq client for LLM calls
        """
        self.groq_client = groq_client
        print("✓ Evaluator component initialized")
    
    async def evaluate(
        self,
        plan: Plan,
        results: List[ExecutionResult],
        original_query: str,
        language: str = "en"
    ) -> Evaluation:
        """
        Evaluate execution results
        
        Args:
            plan: Original plan
            results: Execution results from each step
            original_query: User's original query
            language: Response language code
            
        Returns:
            Evaluation object with quality metrics
        """
        print("\n🔍 EVALUATOR: Assessing execution quality...")
        
        # Combine all successful results
        combined_output = "\n\n".join([
            f"Step {r.step_number}: {r.output}" 
            for r in results if r.success
        ])
        
        evaluator_prompt = f"""You are a quality evaluator for an AI assistant.

Original Query: "{original_query}"
Planned Steps: {json.dumps(plan.steps)}
Execution Results:
{combined_output}

Evaluate the quality of these results and return JSON with:
{{
    "success": true/false,
    "quality_score": 0.0-1.0,
    "completeness": "complete" | "partial" | "incomplete",
    "issues": ["list", "of", "issues"],
    "retry_needed": true/false,
    "feedback_for_planner": "what to improve if retry needed"
}}

Consider:
1. Did we answer the original query?
2. Is the answer complete and accurate?
3. Is it in the correct language ({language})?
4. Are there any gaps or errors?

Return ONLY valid JSON."""

        response = self.groq_client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {"role": "system", "content": "You are a quality evaluator. Return only JSON."},
                {"role": "user", "content": evaluator_prompt}
            ],
            temperature=0.2,
            max_tokens=300
        )
        
        eval_text = response.choices[0].message.content.strip()
        
        # Clean JSON
        if eval_text.startswith("```"):
            eval_text = eval_text.split("```")[1]
            if eval_text.startswith("json"):
                eval_text = eval_text[4:]
            eval_text = eval_text.strip()
        
        eval_data = json.loads(eval_text)
        
        evaluation = Evaluation(
            success=eval_data["success"],
            quality_score=eval_data["quality_score"],
            completeness=eval_data["completeness"],
            issues=eval_data.get("issues", []),
            retry_needed=eval_data.get("retry_needed", False),
            feedback_for_planner=eval_data.get("feedback_for_planner")
        )
        
        print(f"📊 Evaluation:")
        print(f"   Success: {evaluation.success}")
        print(f"   Quality: {evaluation.quality_score:.2f}")
        print(f"   Completeness: {evaluation.completeness}")
        if evaluation.issues:
            print(f"   Issues: {', '.join(evaluation.issues)}")
        
        return evaluation
