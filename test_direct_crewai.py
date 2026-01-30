"""
Direct test of CrewAI browser control with all logs visible
"""
import os
import sys

# Ensure GROQ_API_KEY is set
if not os.getenv("GROQ_API_KEY"):
    print("❌ GROQ_API_KEY not set!")
    sys.exit(1)

# Import the enhanced CrewAI
from agentic.crewai_system import EnhancedCrewAI

print("="*70)
print("DIRECT CREWAI TEST - Browser Control")
print("="*70)

# Create the crew
crew = EnhancedCrewAI()

# Run workflow with web_specialist only
task = "take me to india today page"
agents = ["web_specialist"]

print(f"\nTask: {task}")
print(f"Agents: {agents}\n")

try:
    results = crew.run_workflow(task=task, agents_to_use=agents)
    
    print("\n" + "="*70)
    print("RESULTS RECEIVED")
    print("="*70)
    print(f"Success: {results.get('success', False)}")
    print(f"Number of agent results: {len(results.get('results', {}))}")
    
    for agent_name, agent_data in results.get('results', {}).items():
        print(f"\n{'-'*70}")
        print(f"Agent: {agent_name}")
        print(f"Role: {agent_data.get('role', 'N/A')}")
        print(f"Output: {agent_data.get('output', 'N/A')[:200]}...")
        print(f"Tools used: {len(agent_data.get('tools_used', []))}")
        for tool_result in agent_data.get('tools_used', []):
            print(f"  - {tool_result.get('tool')}: {tool_result.get('result', '')[:100]}...")
    
except Exception as e:
    print(f"\n❌ ERROR: {e}")
    import traceback
    traceback.print_exc()
