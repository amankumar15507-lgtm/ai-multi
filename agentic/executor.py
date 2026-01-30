"""
Executor Component - Agentic AI System  
Executes plan steps using REAL TOOLS (web search, browser, calculator, etc.)
"""

from dataclasses import dataclass
from typing import List, Optional
from groq import Groq
from .planner import Plan
from .tools import get_tool_registry
import json


@dataclass
class ExecutionResult:
    """Result from executing a plan step"""
    step_number: int
    step_description: str
    output: str
    success: bool
    tool_used: Optional[str] = None
    error: Optional[str] = None


class Executor:
    """
    Executor Component with REAL TOOL CAPABILITIES
    Can execute steps using actual tools: web search, Wikipedia, calculator, etc.
    """
    
    def __init__(self, groq_client: Groq):
        """
        Initialize Executor with tools
        
        Args:
            groq_client: Initialized Groq client for LLM calls
        """
        self.groq_client = groq_client
        self.conversation_history = []
        self.tool_registry = get_tool_registry()
        print("✓ Executor component initialized with real tools")
    
    def set_conversation_history(self, history: List):
        """Set conversation history for context"""
        self.conversation_history = history
    
    async def execute_plan(self, plan: Plan, language: str = "en") -> List[ExecutionResult]:
        """
        Execute all steps in a plan using REAL TOOLS when appropriate
        
        Args:
            plan: Plan object with steps to execute
            language: Response language code
            
        Returns:
            List of ExecutionResult objects
        """
        print(f"\n⚙️ EXECUTOR: Executing {len(plan.steps)} steps with REAL TOOLS...")
        
        results = []
        context_so_far = ""
        
        for i, step in enumerate(plan.steps, 1):
            print(f"\n   Step {i}/{len(plan.steps)}: {step}")
            
            # Determine if we should use a tool
            tool_decision = await self._decide_tool_usage(step, plan.tools_needed)
            
            if tool_decision["use_tool"]:
                # Execute using REAL TOOL
                result = await self._execute_with_tool(
                    step=step,
                    tool_name=tool_decision["tool_name"],
                    tool_params=tool_decision["params"],
                    step_number=i
                )
            else:
                # Execute using LLM reasoning
                result = await self._execute_with_llm(
                    step=step,
                    step_number=i,
                    context=context_so_far,
                    plan=plan,
                    language=language
                )
            
            # Add to context for next steps
            if result.success:
                context_so_far += f"\nStep {i} result: {result.output}"
            
            results.append(result)
            
            # Log result
            if result.success:
                tool_msg = f" (tool: {result.tool_used})" if result.tool_used else ""
                print(f"   ✅ Completed{tool_msg}: {result.output[:100]}...")
            else:
                print(f"   ❌ Failed: {result.error}")
        
        successful_steps = sum(1 for r in results if r.success)
        print(f"\n✅ Execution complete: {successful_steps}/{len(plan.steps)} steps successful")
        
        return results
   
    async def _decide_tool_usage(self, step: str, tools_needed: List[str]) -> dict:
        """
        Decide if we should use a tool for this step
        
        Args:
            step: Step description
            tools_needed: Tools suggested by planner
            
        Returns:
            Dictionary with tool decision
        """
        # Get available tools
        available_tools = self.tool_registry.list_tools()
        tools_desc = "\n".join([f"- {t['name']}: {t['description']}" for t in available_tools])
        
        decision_prompt = f"""You are deciding whether to use a REAL TOOL or LLM reasoning.

Available Tools:
{tools_desc}

Step to execute: "{step}"
Suggested tools: {tools_needed}

Should we use a real tool? Respond with JSON:
{{
    "use_tool": true/false,
    "tool_name": "tool_name" or null,
    "params": {{"param": "value"}} or null,
    "reasoning": "why or why not"
}}

Use tools for:
- Web searches (web_search)
- Wikipedia lookups (wikipedia)
- Math calculations (calculator)
- Weather info (weather)
- Web browsing (browser)

Use LLM reasoning for:
- Explanations
- Opinions
- General knowledge
- Summarization

Return ONLY valid JSON."""

        try:
            response = self.groq_client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[
                    {"role": "system", "content": "You are a tool selector. Return only JSON."},
                    {"role": "user", "content": decision_prompt}
                ],
                temperature=0.2,
                max_tokens=200
            )
            
            decision_text = response.choices[0].message.content.strip()
            
            # Clean JSON
            if decision_text.startswith("```"):
                decision_text = decision_text.split("```")[1]
                if decision_text.startswith("json"):
                    decision_text = decision_text[4:]
                decision_text = decision_text.strip()
            
            decision = json.loads(decision_text)
            
            if decision.get("use_tool"):
                print(f"   🛠️  Using tool: {decision['tool_name']}")
            else:
                print(f"   🧠 Using LLM reasoning")
            
            return decision
            
        except Exception as e:
            print(f"   ⚠️  Tool decision failed, using LLM: {e}")
            return {"use_tool": False, "tool_name": None, "params": None}
    
    async def _execute_with_tool(
        self,
        step: str,
        tool_name: str,
        tool_params: dict,
        step_number: int
    ) -> ExecutionResult:
        """
        Execute step using a REAL TOOL
        
        Args:
            step: Step description
            tool_name: Name of tool to use
            tool_params: Parameters for tool
            step_number: Step number
            
        Returns:
            ExecutionResult
        """
        try:
            # Execute the actual tool
            tool_result = await self.tool_registry.execute_tool(
                tool_name=tool_name,
                **tool_params
            )
            
            if tool_result["success"]:
                return ExecutionResult(
                    step_number=step_number,
                    step_description=step,
                    output=tool_result["output"],
                    success=True,
                    tool_used=tool_name
                )
            else:
                # Tool failed, fallback to LLM
                print(f"   ⚠️  Tool {tool_name} failed, falling back to LLM")
                return await self._execute_with_llm(step, step_number, "", None, "en")
                
        except Exception as e:
            print(f"   ❌ Tool execution error: {e}")
            return ExecutionResult(
                step_number=step_number,
                step_description=step,
                output="",
                success=False,
                tool_used=tool_name,
                error=str(e)
            )
    
    async def _execute_with_llm(
        self,
        step: str,
        step_number: int,
        context: str,
        plan: Optional[Plan],
        language: str
    ) -> ExecutionResult:
        """
        Execute step using LLM reasoning (fallback or for conceptual tasks)
        
        Args:
            step: Step description
            step_number: Step number
            context: Previous context
            plan: Original plan
            language: Response language
            
        Returns:
            ExecutionResult
        """
        execution_prompt = f"""Execute this step:

Step {step_number}: {step}

{f"Original task: {plan.task_description}" if plan else ""}
{f"Previous steps context: {context}" if context else ""}

Provide a focused answer for THIS STEP ONLY in {language}.
Be concise and specific."""

        try:
            response = self.groq_client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[
                    {"role": "system", "content": f"You are executing a step in a plan. Answer in {language}."},
                    {"role": "user", "content": execution_prompt}
                ],
                temperature=0.7,
                max_tokens=300
            )
            
            step_output = response.choices[0].message.content.strip()
            
            return ExecutionResult(
                step_number=step_number,
                step_description=step,
                output=step_output,
                success=True,
                tool_used=None  # LLM, not a tool
            )
            
        except Exception as e:
            return ExecutionResult(
                step_number=step_number,
                step_description=step,
                output="",
                success=False,
                error=str(e)
            )
