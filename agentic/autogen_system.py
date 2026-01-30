"""
Microsoft AutoGen Implementation for Agentic System
Planner → Executor → Evaluator using AutoGen's multi-agent framework
NOW USING GROQ API (FREE!) instead of OpenAI
"""

import os
from typing import List, Dict, Optional
import autogen
from autogen import AssistantAgent, UserProxyAgent, GroupChat, GroupChatManager


class AutoGenAgenticSystem:
    """
    Agentic system using Microsoft AutoGen with Groq API
    Implements Planner, Executor, and Evaluator as separate agents
    """
    
    def __init__(self, api_key: str = None, model: str = "llama-3.3-70b-versatile", use_groq: bool = True):
        """
        Initialize AutoGen Agentic System
        
        Args:
            api_key: GROQ_API_KEY (or OPENAI_API_KEY if use_groq=False)
            model: LLM model to use (default: llama-3.3-70b-versatile for Groq)
            use_groq: Use Groq API (FREE) instead of OpenAI (default: True)
        """
        self.use_groq = use_groq
        
        if use_groq:
            # Use Groq (FREE!)
            self.api_key = api_key or os.getenv("GROQ_API_KEY")
            if not self.api_key:
                raise ValueError("GROQ_API_KEY required for AutoGen with Groq")
            
            # Configuration for Groq LLM
            self.llm_config = {
                "config_list": [{
                    "model": model,
                    "api_key": self.api_key,
                    "base_url": "https://api.groq.com/openai/v1",  # Groq's OpenAI-compatible endpoint
                    "api_type": "openai",  # Use OpenAI-compatible format
                }],
                "temperature": 0.7,
            }
            print(f"✓ AutoGen initialized with Groq API ({model}) - FREE!")
        else:
            # Use OpenAI (Paid)
            self.api_key = api_key or os.getenv("OPENAI_API_KEY")
            if not self.api_key:
                raise ValueError("OPENAI_API_KEY required for AutoGen with OpenAI")
            
            self.llm_config = {
                "model": model,
                "api_key": self.api_key,
                "temperature": 0.7,
            }
            print(f"✓ AutoGen initialized with OpenAI API ({model})")
        
        # Initialize agents
        self._setup_agents()
    
    def _setup_agents(self):
        """Set up the three core agents"""
        
        # 1. PLANNER AGENT
        self.planner = AssistantAgent(
            name="Planner",
            system_message="""You are the Task Planner Agent.
Your role: Analyze user requests and create detailed step-by-step plans.

When given a task:
1. Break it down into clear, actionable steps
2. Number each step (1. 2. 3. etc.)
3. Make steps specific and executable
4. Consider dependencies between steps
5. Output ONLY the numbered plan

Example:
Task: "Research electric cars"
Your output:
1. Search for top electric car manufacturers
2. Compare Tesla, Rivian, and Lucid specifications
3. Check price ranges
4. Review customer ratings
5. Summarize findings

Be concise. No extra explanations.""",
            llm_config=self.llm_config,
        )
        
        # 2. EXECUTOR AGENT
        self.executor = AssistantAgent(
            name="Executor",
            system_message="""You are the Execution Agent.
Your role: Execute each step of the plan provided by the Planner.

For each step:
1. Perform the action described
2. Use available tools (web search, calculator, etc.)
3. Report results clearly
4. Note any issues encountered

Format your response as:
Step X: [Description]
Action: [What you did]
Result: [What you found]
Status: [Success/Failed]

Be thorough and precise.""",
            llm_config=self.llm_config,
        )
        
        # 3. EVALUATOR AGENT
        self.evaluator = AssistantAgent(
            name="Evaluator",
            system_message="""You are the Quality Evaluator Agent.
Your role: Assess the quality and completeness of executed tasks.

Evaluate:
1. Were all steps completed?
2. Is the result accurate and complete?
3. Does it answer the original question?
4. Are there any gaps or errors?
5. Overall quality score (0-10)

Format your response as:
Evaluation:
- Completeness: X/10
- Accuracy: X/10
- Quality: X/10
- Issues: [List any problems]
- Recommendation: [Accept/Revise/Redo]

Be objective and thorough.""",
            llm_config=self.llm_config,
        )
        
        # 4. USER PROXY (Human-in-the-loop)
        self.user_proxy = UserProxyAgent(
            name="User",
            human_input_mode="NEVER",  # Change to "ALWAYS" for manual approval
            max_consecutive_auto_reply=0,
            code_execution_config=False,
        )
        
        print("✓ Created 3 agents: Planner, Executor, Evaluator")
    
    def create_plan(self, task: str) -> str:
        """
        Use Planner agent to create a plan
        
        Args:
            task: User's task description
            
        Returns:
            Plan as string
        """
        print(f"\n📋 PLANNER: Creating plan for '{task}'...")
        
        # Start chat with planner
        self.user_proxy.initiate_chat(
            self.planner,
            message=f"Create a step-by-step plan for this task: {task}"
        )
        
        # Get the plan from chat history
        plan = self.user_proxy.chat_messages[self.planner][-1]["content"]
        
        print(f"✓ Plan created with {len(plan.split(chr(10)))} steps")
        return plan
    
    def execute_plan(self, plan: str, task: str) -> str:
        """
        Use Executor agent to execute the plan
        
        Args:
            plan: The plan to execute
            task: Original task for context
            
        Returns:
            Execution results
        """
        print(f"\n⚙️  EXECUTOR: Executing plan...")
        
        message = f"""Original task: {task}

Plan to execute:
{plan}

Execute each step and report results."""
        
        self.user_proxy.initiate_chat(
            self.executor,
            message=message
        )
        
        # Get execution results
        results = self.user_proxy.chat_messages[self.executor][-1]["content"]
        
        print(f"✓ Execution complete")
        return results
    
    def evaluate_results(self, task: str, plan: str, results: str) -> Dict:
        """
        Use Evaluator agent to assess results
        
        Args:
            task: Original task
            plan: The plan that was executed
            results: Execution results
            
        Returns:
            Evaluation as dictionary
        """
        print(f"\n🔍 EVALUATOR: Assessing quality...")
        
        message = f"""Original task: {task}

Plan:
{plan}

Execution results:
{results}

Evaluate the quality and completeness."""
        
        self.user_proxy.initiate_chat(
            self.evaluator,
            message=message
        )
        
        # Get evaluation
        evaluation = self.user_proxy.chat_messages[self.evaluator][-1]["content"]
        
        print(f"✓ Evaluation complete")
        return {
            "evaluation": evaluation,
            "raw_text": evaluation
        }
    
    def run_full_workflow(self, task: str, max_iterations: int = 1) -> Dict:
        """
        Run complete Planner → Executor → Evaluator workflow
        
        Args:
            task: User's task
            max_iterations: How many times to retry if quality is low
            
        Returns:
            Complete workflow results
        """
        print(f"\n{'='*70}")
        print(f"🤖 AUTOGEN AGENTIC WORKFLOW")
        print(f"{'='*70}")
        print(f"Task: {task}")
        print(f"{'='*70}\n")
        
        for iteration in range(max_iterations):
            print(f"\n🔁 Iteration {iteration + 1}/{max_iterations}")
            
            # 1. PLAN
            plan = self.create_plan(task)
            
            # 2. EXECUTIVE
            results = self.execute_plan(plan, task)
            
            # 3. EVALUATE
            evaluation = self.evaluate_results(task, plan, results)
            
            # Check if quality is acceptable
            # (In a real system, parse the evaluation to decide)
            print(f"\n{'='*70}")
            print(f"✅ WORKFLOW COMPLETE")
            print(f"{'='*70}\n")
            
            return {
                "task": task,
                "plan": plan,
                "results": results,
                "evaluation": evaluation,
                "iterations": iteration + 1
            }
        
        return {
            "task": task,
            "plan": plan,
            "results": results,
            "evaluation": evaluation,
            "iterations": max_iterations
        }
    
    def run_group_chat(self, task: str) -> Dict:
        """
        Run as a group chat with all agents discussing
        
        Args:
            task: User's task
            
        Returns:
            Group chat results
        """
        print(f"\n💬 GROUP CHAT MODE")
        print(f"Task: {task}\n")
        
        # Create group chat
        group_chat = GroupChat(
            agents=[self.planner, self.executor, self.evaluator, self.user_proxy],
            messages=[],
            max_round=12
        )
        
        manager = GroupChatManager(groupchat=group_chat, llm_config=self.llm_config)
        
        # Start the conversation
        self.user_proxy.initiate_chat(
            manager,
            message=f"Task: {task}\n\nPlanner: Create a plan\nExecutor: Execute it\nEvaluator: Assess quality"
        )
        
        return {
            "task": task,
            "messages": group_chat.messages
        }


# Example usage and testing
if __name__ == "__main__":
    import sys
    
    print("Microsoft AutoGen Agentic System - Test")
    print("="*70)
    
    # Check for API keys (Groq first, then OpenAI)
    groq_key = os.getenv("GROQ_API_KEY")
    openai_key = os.getenv("OPENAI_API_KEY")
    
    if not groq_key and not openai_key:
        print("❌ No API key found!")
        print("\nFor Groq (FREE):")
        print("  export GROQ_API_KEY='your-key-here'  # Linux/Mac")
        print("  $env:GROQ_API_KEY='your-key-here'   # PowerShell")
        print("\nOr for OpenAI (Paid):")
        print("  export OPENAI_API_KEY='your-key-here'  # Linux/Mac")
        print("  $env:OPENAI_API_KEY='your-key-here'   # PowerShell")
        sys.exit(1)
    
    # Initialize system
    try:
        if groq_key:
            print("\n🚀 Using Groq API (FREE!)\n")
            system = AutoGenAgenticSystem(api_key=groq_key, use_groq=True)
        else:
            print("\n💰 Using OpenAI API (Paid)\n")
            system = AutoGenAgenticSystem(api_key=openai_key, use_groq=False)
        
        # Test task
        test_task = "Research the top 3 programming languages in 2024"
        
        # Run workflow
        results = system.run_full_workflow(test_task)
        
        # Display results
        print("\n" + "="*70)
        print("FINAL RESULTS")
        print("="*70)
        print(f"\nTask: {results['task']}")
        print(f"\nPlan:\n{results['plan']}")
        print(f"\nResults:\n{results['results']}")
        print(f"\nEvaluation:\n{results['evaluation']['evaluation']}")
        print(f"\nIterations: {results['iterations']}")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        print("\nMake sure you have AutoGen installed:")
        print("  pip install pyautogen")
