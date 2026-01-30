"""
Test Browser Control Integration with CrewAI
"""

import os
import asyncio
from dotenv import load_dotenv

load_dotenv()

async def test_browser_control():
    """Test if browser control tool works"""
    print("\n" + "="*70)
    print("🧪 TESTING BROWSER CONTROL")
    print("="*70)
    
    # Test 1: Check if tool registry loads
    print("\n1️⃣ Testing Tool Registry...")
    try:
        from agentic.tools import ToolRegistry
        registry = ToolRegistry()
        print(f"   ✅ Tool Registry loaded: {len(registry.tools)} tools")
        
        # Check if browser_control exists
        browser_tool = registry.get_tool("browser_control")
        if browser_tool:
            print(f"   ✅ Browser Control tool found: {browser_tool.description}")
        else:
            print("   ❌ Browser Control tool NOT found")
            return False
    except Exception as e:
        print(f"   ❌ Failed to load tools: {e}")
        return False
    
    # Test 2: Test browser control directly
    print("\n2️⃣ Testing Browser Control Tool Directly...")
    try:
        result = await browser_tool.execute(
            action="open",
            url="https://example.com"
        )
        
        if result.get('success'):
            print(f"   ✅ Browser opened successfully!")
            print(f"   📄 Result: {result.get('output')}")
            
            # Close browser
            close_result = await browser_tool.execute(action="close")
            print(f"   ✅ Browser closed")
        else:
            print(f"   ❌ Browser failed: {result.get('error')}")
            return False
    except Exception as e:
        print(f"   ❌ Browser control error: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    # Test 3: Test CrewAI integration
    print("\n3️⃣ Testing CrewAI with Browser Control...")
    try:
        from agentic.crewai_system import EnhancedCrewAI
        
        groq_key = os.getenv("GROQ_API_KEY")
        if not groq_key:
            print("   ⚠️  GROQ_API_KEY not set, skipping CrewAI test")
            return True  # Tool works, but can't test full integration
        
        crew = EnhancedCrewAI(groq_api_key=groq_key)
        print("   ✅ CrewAI initialized")
        
        # Check if web_specialist has browser_control
        web_specialist = crew.agents.get('web_specialist')
        if web_specialist:
            print(f"   ✅ Web Specialist found")
            print(f"   🛠️  Tools: {', '.join(web_specialist['tools'])}")
            
            if 'browser_control' in web_specialist['tools']:
                print("   ✅ Browser Control is assigned to Web Specialist!")
            else:
                print("   ❌ Browser Control NOT assigned to Web Specialist")
                return False
        else:
            print("   ❌ Web Specialist not found")
            return False
            
    except Exception as e:
        print(f"   ❌ CrewAI integration error: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    # All tests passed!
    print("\n" + "="*70)
    print("✅ ALL TESTS PASSED!")
    print("="*70)
    print("\n🎉 Browser Control is FULLY INTEGRATED with CrewAI!")
    print("\n📝 To use:")
    print("   1. Go to: http://localhost:5000/crewai")
    print("   2. Task: 'Open google.com and get the title'")
    print("   3. Select: Web Specialist")
    print("   4. Click: Deploy Crew")
    print("\n" + "="*70)
    
    return True


if __name__ == "__main__":
    success = asyncio.run(test_browser_control())
    
    if success:
        print("\n✅ Browser control is WORKING! 🌐")
    else:
        print("\n❌ Browser control has issues. Check errors above.")
