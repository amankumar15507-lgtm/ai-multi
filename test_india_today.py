"""
Direct Test - Take me to India Today
"""
import asyncio
import os
from dotenv import load_dotenv

load_dotenv()

async def test_india_today():
    print("\n" + "="*70)
    print("🧪 DIRECT TEST: Take me to India Today")
    print("="*70)
    
    from agentic.crewai_system import EnhancedCrewAI
    
    groq_key = os.getenv("GROQ_API_KEY")
    if not groq_key:
        print("❌ GROQ_API_KEY not set!")
        return
    
    # Initialize
    crew = EnhancedCrewAI(groq_api_key=groq_key)
    
    # Run with just web_specialist
    results = crew.run_workflow(
        task="take me to india today page",
        agents_to_use=["web_specialist"]
    )
    
    print("\n" + "="*70)
    print("RESULTS:")
    print("="*70)
    print(f"Success: {results['success']}")
    print(f"\nWeb Specialist Output:")
    print(results['results']['web_specialist']['output'])
    print(f"\nTools Used: {results['results']['web_specialist']['tools_used']}")

if __name__ == "__main__":
    asyncio.run(test_india_today())
