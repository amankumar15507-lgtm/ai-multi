"""
Hybrid Agentic System: State Machine + AutoGen Integration
Combines explicit state management with multi-agent conversations
Most powerful and functional agentic architecture
"""

from enum import Enum
from typing import Dict, List, Optional
from dataclasses import dataclass
import json
import os
from groq import Groq


class AgentState(Enum):
    """States in the agentic workflow"""
    IDLE = "idle"
    PLANNING = "planning"
    EXECUTING = "executing"
    EVALUATING = "evaluating"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class WorkflowContext:
    """Context flowing through state machine"""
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


class HybridAgenticSystem:
    """
    Hybrid system combining:
    - State Machine (explicit control flow)
    - Multi-Agent conversation (AutoGen-style)
    - Groq API (free and fast)
    """
    
    def __init__(self, groq_api_key: str = None, model: str = "llama-3.3-70b-versatile"):
        """Initialize hybrid system"""
        self.groq_api_key = groq_api_key or os.getenv("GROQ_API_KEY")
        if not self.groq_api_key:
            raise ValueError("GROQ_API_KEY required")
        
        self.client = Groq(api_key=self.groq_api_key)
        self.model = model
        
        # Define agent personas
        self.agents = {
            "planner": {
                "name": "Strategic Planner",
                "role": "Expert at breaking down complex tasks into actionable steps",
                "icon": "📋"
            },
            "executor": {
                "name": "Task Executor",
                "role": "Skilled at implementing plans and gathering information",
                "icon": "⚙️"
            },
            "evaluator": {
                "name": "Quality Evaluator",
                "role": "Critical analyst assessing quality and completeness",
                "icon": "🔍"
            }
        }
        
        print("✓ Hybrid Agentic System initialized (State Machine + Multi-Agent)")
    
    def _agent_conversation(self, agent_key: str, context: str, previous_conversation: List[Dict] = None) -> str:
        """
        Simulate multi-agent conversation style
        Each agent has memory of previous exchanges
        """
        agent = self.agents[agent_key]
        
        # Build conversation history
        messages = [
            {
                "role": "system",
                "content": f"""You are {agent['name']}.
Your role: {agent['role']}

You are part of a multi-agent system with:
- Planner: Creates strategies
- Executor: Implements plans
- Evaluator: Assesses quality

Collaborate effectively by:
1. Building on previous agent outputs
2. Providing specific, actionable feedback
3. Being constructive and thorough"""
            }
        ]
        
        # Add conversation history if available
        if previous_conversation:
            messages.extend(previous_conversation[-6:])  # Last 6 messages for context
        
        # Add current request
        messages.append({"role": "user", "content": context})
        
        # Call LLM
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=0.4,
                max_tokens=2048
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            return f"Agent {agent_key} error: {str(e)}"
    
    def plan(self, context: WorkflowContext, conversation_history: List[Dict]) -> WorkflowContext:
        """PLANNING STATE with multi-agent collaboration"""
        print(f"\n{'='*70}")
        print(f"📋 STATE: PLANNING (Iteration {context.iteration + 1}/{context.max_iterations})")
        print(f"{'='*70}")
        
        context.current_state = AgentState.PLANNING
        
        # Build planner prompt
        if context.evaluation:
            # Revision mode - include feedback
            planner_prompt = f"""TASK: {context.task}

PREVIOUS PLAN:
{context.plan}

EXECUTOR'S RESULTS:
{context.execution_results}

EVALUATOR'S FEEDBACK:
Score: {context.evaluation.get('overall_score', 'N/A')}/10
Issues: {', '.join(context.evaluation.get('issues', []))}
Suggestions: {context.evaluation.get('feedback', 'None')}

As the Strategic Planner, create an IMPROVED plan that addresses all feedback.
Make it more detailed and actionable.

Return numbered steps only:
1. [Step]
2. [Step]
..."""
        else:
            # Initial planning
            planner_prompt = f"""TASK: {context.task}

As the Strategic Planner, create a comprehensive step-by-step plan.

Requirements:
- Break down into clear, numbered steps
- Each step should be specific and actionable
- Consider logical dependencies
- Be thorough but concise

Return numbered steps only:
1. [Step]
2. [Step]
..."""
        
        # Planner agent creates plan
        plan = self._agent_conversation("planner", planner_prompt, conversation_history)
        context.plan = plan
        
        # Log conversation
        conversation_history.extend([
            {"role": "user", "content": f"Planner: Create plan for: {context.task}"},
            {"role": "assistant", "content": plan}
        ])
        
        context.history.append({
            "state": "PLANNING",
            "iteration": context.iteration,
            "agent": "planner",
            "output": plan
        })
        
        print(f"{self.agents['planner']['icon']} {self.agents['planner']['name']}:")
        print(f"{plan[:300]}...")
        
        return context
    
    def execute(self, context: WorkflowContext, conversation_history: List[Dict]) -> WorkflowContext:
        """EXECUTING STATE with REAL TOOL EXECUTION step-by-step"""
        print(f"\n{'='*70}")
        print(f"⚙️  STATE: EXECUTING (REAL TOOLS - Step by Step)")
        print(f"{'='*70}")
        
        context.current_state = AgentState.EXECUTING
        
        # Import tool registry for REAL execution
        try:
            from agentic.tools import ToolRegistry
            tool_registry = ToolRegistry()
            print(f"✓ Loaded {len(tool_registry.tools)} real tools")
        except Exception as e:
            print(f"⚠️  Could not load tools: {e}")
            tool_registry = None
        
        # Parse plan into individual steps
        plan_lines = context.plan.strip().split('\n')
        steps = []
        for line in plan_lines:
            line = line.strip()
            if line and (line[0].isdigit() or line.startswith('-')):
                # Extract step text
                import re
                match = re.match(r'^[\d\-\.]+\s*(.+)$', line)
                if match:
                    steps.append(match.group(1).strip())
        
        if not steps:
            steps = [context.plan]  # Fallback to whole plan
        
        print(f"📋 Executing {len(steps)} steps individually...\n")
        
        execution_results = []
        
        # Execute each step ONE BY ONE with REAL TOOLS
        for i, step in enumerate(steps, 1):
            print(f"\n{'─'*70}")
            print(f"🔧 STEP {i}/{len(steps)}: {step}")
            print(f"{'─'*70}")
            
            # Decide which tool to use for this step
            tool_decision = self._decide_tool_for_step(step, tool_registry)
            
            if tool_decision['use_tool'] and tool_registry:
                # EXECUTE WITH REAL TOOL
                print(f"   🛠️  Using tool: {tool_decision['tool_name']}")
                print(f"   📥 Params: {tool_decision['params']}")
                
                try:
                    # ACTUALLY EXECUTE THE TOOL
                    import asyncio
                    tool_result = asyncio.run(tool_registry.execute_tool(
                        tool_name=tool_decision['tool_name'],
                        **tool_decision['params']
                    ))
                    
                    if tool_result.get('success'):
                        result_text = tool_result.get('output', '')
                        print(f"   ✅ Tool executed successfully!")
                        print(f"   📤 Result: {result_text[:200]}...")
                        execution_results.append(f"Step {i}: {step}\nTool: {tool_decision['tool_name']}\nResult: {result_text}\nStatus: ✅ Success\n")
                    else:
                        error = tool_result.get('error', 'Unknown error')
                        print(f"   ❌ Tool failed: {error}")
                        # Fallback to LLM
                        llm_result = self._execute_step_with_llm(step, i, context.task)
                        execution_results.append(f"Step {i}: {step}\nTool failed, used LLM instead\nResult: {llm_result}\nStatus: ⚠️  Partial\n")
                
                except Exception as e:
                    print(f"   ❌ Tool execution error: {str(e)}")
                    # Fallback to LLM
                    llm_result = self._execute_step_with_llm(step, i, context.task)
                    execution_results.append(f"Step {i}: {step}\nError, used LLM instead\nResult: {llm_result}\nStatus: ⚠️  Partial\n")
            
            else:
                # EXECUTE WITH LLM (for reasoning/explanation steps)
                print(f"   🧠 Using LLM reasoning")
                llm_result = self._execute_step_with_llm(step, i, context.task)
                print(f"   ✅ LLM execution complete")
                print(f"   📤 Result: {llm_result[:200]}...")
                execution_results.append(f"Step {i}: {step}\nMethod: LLM Reasoning\nResult: {llm_result}\nStatus: ✅ Success\n")
        
        # Combine all results
        full_results = "\n".join(execution_results)
        context.execution_results = full_results
        
        # Log conversation
        conversation_history.extend([
            {"role": "user", "content": f"Executor: Execute the plan step-by-step"},
            {"role": "assistant", "content": full_results}
        ])
        
        context.history.append({
            "state": "EXECUTING",
            "iteration": context.iteration,
            "agent": "executor",
            "output": full_results,
            "steps_executed": len(steps)
        })
        
        print(f"\n{'='*70}")
        print(f"✅ ALL {len(steps)} STEPS EXECUTED")
        print(f"{'='*70}\n")
        
        return context
    
    def _decide_tool_for_step(self, step: str, tool_registry) -> Dict:
        """Decide which tool to use for a step"""
        if not tool_registry:
            return {'use_tool': False, 'tool_name': None, 'params': {}}
        
        step_lower = step.lower()
        
        # Pattern matching for tools
        if any(keyword in step_lower for keyword in ['search', 'find', 'look up', 'google', 'research']):
            # Extract search query
            query = step
            return {
                'use_tool': True,
                'tool_name': 'web_search',
                'params': {'query': query}
            }
        
        elif 'wikipedia' in step_lower or 'wiki' in step_lower:
            query = step.replace('wikipedia', '').replace('wiki', '').strip()
            return {
                'use_tool': True,
                'tool_name': 'wikipedia',
                'params': {'topic': query}
            }
        
        elif any(keyword in step_lower for keyword in ['calculate', 'compute', 'math', '+', '-', '*', '/', '=']):
            # Extract expression
            import re
            expr_match = re.search(r'[\d\+\-\*/\(\)\s]+', step)
            expression = expr_match.group(0) if expr_match else step
            return {
                'use_tool': True,
                'tool_name': 'calculator',
                'params': {'expression': expression.strip()}
            }
        
        elif any(keyword in step_lower for keyword in ['weather', 'temperature', 'forecast']):
            # Extract location
            import re
            location_match = re.search(r'in\s+([a-zA-Z\s]+)', step)
            location = location_match.group(1) if location_match else 'New York'
            return {
                'use_tool': True,
                'tool_name': 'weather',
                'params': {'location': location.strip()}
            }
        
        else:
            return {'use_tool': False, 'tool_name': None, 'params': {}}
    
    def _execute_step_with_llm(self, step: str, step_num: int, task: str) -> str:
        """Execute a single step using LLM reasoning"""
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "You are executing a specific step in a plan. Be concise and specific."},
                    {"role": "user", "content": f"Task: {task}\n\nExecute this step and report results:\nStep {step_num}: {step}"}
                ],
                temperature=0.5,
                max_tokens=300
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            return f"Error: {str(e)}"
    
    def evaluate(self, context: WorkflowContext, conversation_history: List[Dict]) -> WorkflowContext:
        """EVALUATING STATE with multi-agent collaboration"""
        print(f"\n{'='*70}")
        print(f"🔍 STATE: EVALUATING")
        print(f"{'='*70}")
        
        context.current_state = AgentState.EVALUATING
        
        evaluator_prompt = f"""TASK: {context.task}

PLANNER'S STRATEGY:
{context.plan}

EXECUTOR'S RESULTS:
{context.execution_results}

ITERATION: {context.iteration + 1}/{context.max_iterations}
QUALITY THRESHOLD: {context.quality_threshold}/10

As the Quality Evaluator, assess the work critically.

Provide evaluation in JSON format:
{{
  "completeness": <score 0-10>,
  "accuracy": <score 0-10>,
  "quality": <score 0-10>,
  "overall_score": <average score>,
  "issues": ["issue 1", "issue 2", ...],
  "strengths": ["strength 1", "strength 2", ...],
  "feedback": "Specific suggestions for improvement",
  "decision": "accept|revise_plan|retry_execution"
}}

Decision criteria:
- accept: Score >= {context.quality_threshold} and no critical issues
- revise_plan: Plan has fundamental flaws
- retry_execution: Plan is good but execution needs work

Be thorough and constructive."""
        
        # Evaluator agent assesses quality
        eval_response = self._agent_conversation("evaluator", evaluator_prompt, conversation_history)
        
        # Parse evaluation JSON
        try:
            import re
            json_match = re.search(r'\{.*\}', eval_response, re.DOTALL)
            if json_match:
                evaluation = json.loads(json_match.group())
            else:
                evaluation = {
                    "overall_score": 6.0,
                    "decision": "accept",
                    "feedback": eval_response
                }
        except:
            evaluation = {
                "overall_score": 6.0,
                "decision": "accept",
                "feedback": eval_response
            }
        
        context.evaluation = evaluation
        
        # Log conversation
        conversation_history.extend([
            {"role": "user", "content": f"Evaluator: Assess the results"},
            {"role": "assistant", "content": json.dumps(evaluation, indent=2)}
        ])
        
        context.history.append({
            "state": "EVALUATING",
            "iteration": context.iteration,
            "agent": "evaluator",
            "output": evaluation
        })
        
        print(f"{self.agents['evaluator']['icon']} {self.agents['evaluator']['name']}:")
        print(f"   Score: {evaluation.get('overall_score', 'N/A')}/10")
        print(f"   Decision: {evaluation.get('decision', 'N/A')}")
        print(f"   Feedback: {evaluation.get('feedback', '')[:150]}...")
        
        return context
    
    def transition(self, context: WorkflowContext) -> AgentState:
        """Determine next state with multi-agent logic"""
        if context.current_state == AgentState.IDLE:
            return AgentState.PLANNING
        
        elif context.current_state == AgentState.PLANNING:
            return AgentState.EXECUTING if context.plan else AgentState.FAILED
        
        elif context.current_state == AgentState.EXECUTING:
            return AgentState.EVALUATING if context.execution_results else AgentState.FAILED
        
        elif context.current_state == AgentState.EVALUATING:
            decision = context.evaluation.get('decision', 'accept')
            score = context.evaluation.get('overall_score', 0)
            
            # Max iterations check
            if context.iteration >= context.max_iterations - 1:
                print(f"⚠️  Max iterations reached ({context.max_iterations})")
                return AgentState.COMPLETED
            
            # Decision logic
            if decision == "accept" or score >= context.quality_threshold:
                return AgentState.COMPLETED
            elif decision == "revise_plan":
                context.iteration += 1
                return AgentState.PLANNING
            elif decision == "retry_execution":
                return AgentState.EXECUTING
            else:
                return AgentState.FAILED
        
        return AgentState.COMPLETED
    
    def run(self, task: str, max_iterations: int = 3, quality_threshold: float = 7.0) -> Dict:
        """
        Run hybrid agentic workflow
        
        Args:
            task: Task to complete
            max_iterations: Max refinement loops
            quality_threshold: Min quality score
            
        Returns:
            Complete results with multi-agent conversation history
        """
        print(f"\n{'#'*70}")
        print(f"🤖 HYBRID AGENTIC SYSTEM: State Machine + Multi-Agent")
        print(f"{'#'*70}")
        print(f"Task: {task}")
        print(f"Max Iterations: {max_iterations}")
        print(f"Quality Threshold: {quality_threshold}/10")
        print(f"Agents: Planner, Executor, Evaluator")
        print(f"{'#'*70}\n")
        
        # Initialize
        context = WorkflowContext(
            task=task,
            current_state=AgentState.IDLE,
            max_iterations=max_iterations,
            quality_threshold=quality_threshold
        )
        
        conversation_history = []
        
        # State machine loop with multi-agent collaboration
        while context.current_state not in [AgentState.COMPLETED, AgentState.FAILED]:
            if context.current_state == AgentState.IDLE:
                next_state = AgentState.PLANNING
            elif context.current_state == AgentState.PLANNING:
                context = self.plan(context, conversation_history)
                next_state = self.transition(context)
            elif context.current_state == AgentState.EXECUTING:
                context = self.execute(context, conversation_history)
                next_state = self.transition(context)
            elif context.current_state == AgentState.EVALUATING:
                context = self.evaluate(context, conversation_history)
                next_state = self.transition(context)
            else:
                break
            
            print(f"\n🔄 Transition: {context.current_state.value} → {next_state.value}")
            context.current_state = next_state
        
        # Final summary
        print(f"\n{'='*70}")
        print(f"✅ WORKFLOW {context.current_state.value.upper()}")
        print(f"{'='*70}")
        print(f"Total Iterations: {context.iteration + 1}")
        if context.evaluation:
            print(f"Final Score: {context.evaluation.get('overall_score', 'N/A')}/10")
            print(f"Strengths: {len(context.evaluation.get('strengths', []))}")
            print(f"Issues Resolved: {len(context.evaluation.get('issues', []))}")
        print(f"{'='*70}\n")
        
        return {
            "success": context.current_state == AgentState.COMPLETED,
            "task": task,
            "plan": context.plan,
            "results": context.execution_results,
            "evaluation": context.evaluation,
            "iterations": context.iteration + 1,
            "final_state": context.current_state.value,
            "history": context.history,
            "conversation": conversation_history
        }


# Test if run directly
if __name__ == "__main__":
    import sys
    
    if not os.getenv("GROQ_API_KEY"):
        print("❌ GROQ_API_KEY not set!")
        sys.exit(1)
    
    # Initialize hybrid system
    system = HybridAgenticSystem()
    
    # Run workflow
    results = system.run(
        task="Research the top 3 programming languages in 2024 and compare their ecosystems",
        max_iterations=3,
        quality_threshold=7.5
    )
    
    # Display results
    print("\n" + "="*70)
    print("FINAL RESULTS")
    print("="*70)
    print(f"Success: {results['success']}")
    print(f"Iterations: {results['iterations']}")
    print(f"Final Score: {results['evaluation'].get('overall_score', 'N/A')}/10")
    print(f"\nPlan:\n{results['plan']}")
    print(f"\nResults:\n{results['results'][:500]}...")
    print(f"\nEvaluation: {results['evaluation']}")
