"""
Planner Component - Agentic AI System
Analyzes queries and creates execution plans
"""

from dataclasses import dataclass
from typing import List
import json
from groq import Groq


@dataclass
class Plan:
    """A plan created by the Planner"""
    task_description: str
    steps: List[str]
    tools_needed: List[str]
    estimated_complexity: str  # "simple", "medium", "complex"
    context_required: bool


class Planner:
    """
    Strategic Planner Component
    Analyzes user queries and creates detailed execution plans
    """
    
    def __init__(self, groq_client: Groq):
        """
        Initialize Planner
        
        Args:
            groq_client: Initialized Groq client for LLM calls
        """
        self.groq_client = groq_client
        print("✓ Planner component initialized")
    
    async def create_plan(self, user_query: str, language: str = "en") -> Plan:
        """
        Analyze query and create execution plan
        
        Args:
            user_query: User's question or request
            language: Response language code
            
        Returns:
            Plan object with steps and metadata
        """
        print("🎯 PLANNER: Creating execution plan...")
        
        planner_prompt = f"""You are a strategic planner for an AI assistant.
Analyze this user query and create a detailed execution plan.

User Query: "{user_query}"
Response Language: {language}

Create a JSON plan with:
1. task_description: What the user is asking
2. steps: List of steps to solve this (max 5 steps)
3. tools_needed: What tools/data sources needed
4. estimated_complexity: "simple" | "medium" | "complex"
5. context_required: true/false - does this need conversation history?

Return ONLY valid JSON, no markdown formatting."""

        response = self.groq_client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {"role": "system", "content": "You are a strategic planner. Always return valid JSON."},
                {"role": "user", "content": planner_prompt}
            ],
            temperature=0.3,
            max_tokens=500
        )
        
        # Parse the plan
        plan_text = response.choices[0].message.content.strip()
        
        # Remove markdown code blocks if present
        if plan_text.startswith("```"):
            plan_text = plan_text.split("```")[1]
            if plan_text.startswith("json"):
                plan_text = plan_text[4:]
            plan_text = plan_text.strip()
        
        plan_data = json.loads(plan_text)
        
        plan = Plan(
            task_description=plan_data["task_description"],
            steps=plan_data["steps"],
            tools_needed=plan_data.get("tools_needed", []),
            estimated_complexity=plan_data.get("estimated_complexity", "medium"),
            context_required=plan_data.get("context_required", False)
        )
        
        print(f"📋 Plan created:")
        print(f"   Task: {plan.task_description}")
        print(f"   Steps: {len(plan.steps)}")
        print(f"   Complexity: {plan.estimated_complexity}")
        
        return plan
