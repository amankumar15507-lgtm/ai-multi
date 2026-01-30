# -*- coding: utf-8 -*-
"""
Enhanced CrewAI System with Real Tools
Includes browser control, web search, calculator, weather, and more
"""

import os
import asyncio
from typing import Dict, List, Optional
from groq import Groq

# Safe print function for Windows CMD/PowerShell
def safe_print(text: str):
    """Print text safely, handling Unicode errors on Windows"""
    try:
        print(text)
    except UnicodeEncodeError:
        # Fallback to ASCII-only output
        print(text.encode('ascii', errors='replace').decode('ascii'))


class EnhancedCrewAI:
    """
    CrewAI with real tool execution capabilities
    Agents can use web search, browser control, calculator, etc.
    """
    
    def __init__(self, groq_api_key: str = None, model: str = "llama-3.3-70b-versatile"):
        """Initialize Enhanced CrewAI"""
        self.groq_api_key = groq_api_key or os.getenv("GROQ_API_KEY")
        if not self.groq_api_key:
            raise ValueError("GROQ_API_KEY required")
        
        self.client = Groq(api_key=self.groq_api_key)
        self.model = model
        
        # Load real tools
        try:
            from agentic.tools import ToolRegistry
            self.tool_registry = ToolRegistry()
            safe_print(f"[OK] Loaded {len(self.tool_registry.tools)} real tools")
        except Exception as e:
            safe_print(f"[WARN] Could not load tools: {e}")
            self.tool_registry = None
        
        # Define agents with tool access
        self.agents = {
            "researcher": {
                "role": "Senior Research Analyst",
                "goal": "Gather comprehensive data and insights",
                "backstory": "Expert researcher with access to web search, Wikipedia, and browser automation",
                "tools": ["web_search", "wikipedia", "browser_control"],
                "icon": "🔍"
            },
            "data_analyst": {
                "role": "Data Analyst",
                "goal": "Analyze data and perform calculations",
                "backstory": "Expert in data analysis with calculator and statistical tools",
                "tools": ["calculator", "web_search"],
                "icon": "📊"
            },
            "web_specialist": {
                "role": "Web Automation Specialist",
                "goal": "Automate web tasks and extract information",
                "backstory": "Expert in browser automation using Selenium",
                "tools": ["browser_control", "web_search"],
                "icon": "🌐"
            },
            "planner": {
                "role": "Strategic Planner",
                "goal": "Create detailed action plans",
                "backstory": "Master strategist who coordinates team efforts",
                "tools": [],
                "icon": "📋"
            },
            "writer": {
                "role": "Content Writer",
                "goal": "Create compelling content",
                "backstory": "Professional writer who synthesizes information",
                "tools": [],
                "icon": "✍️"
            }
        }
        
        safe_print(f"Enhanced CrewAI initialized with {len(self.agents)} agents")
    
    def _call_agent(self, agent_key: str, task: str, context: str = "") -> str:
        """Call an agent with LLM"""
        agent = self.agents[agent_key]
        
        available_tools = ""
        if agent['tools'] and self.tool_registry:
            available_tools = f"\n\nYou have access to these REAL tools:\n"
            for tool_name in agent['tools']:
                tool = self.tool_registry.get_tool(tool_name)
                if tool:
                    available_tools += f"- {tool_name}: {tool.description}\n"
            available_tools += "\nUse tools by responding with JSON: {\"use_tool\": true, \"tool_name\": \"...\", \"params\": {...}}"
        
        system_prompt = f"""You are a {agent['role']}.

Your goal: {agent['goal']}
Your backstory: {agent['backstory']}{available_tools}

You work in a collaborative crew. Build on previous work."""

        user_prompt = f"""{f"Previous work: {context}" if context else ""}

Your task: {task}

Provide your contribution based on your role and expertise."""

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=0.7,
                max_tokens=2048
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            return f"Agent error: {str(e)}"
    
    async def _execute_agent_with_tools(self, agent_key: str, task: str, context: str, original_task: str = None) -> Dict:
        """Execute agent task with real tool usage - Enhanced for automatic browser control"""
        agent = self.agents[agent_key]
        
        # Use original_task for URL extraction if provided, otherwise use task
        task_for_url = original_task if original_task else task
        
        # DEBUG: Print entry point
        safe_print(f"[DEBUG] _execute_agent_with_tools called")
        safe_print(f"[DEBUG] agent_key: {agent_key}")
        safe_print(f"[DEBUG] original_task: {original_task}")
        safe_print(f"[DEBUG] task (may be transformed): {task[:100]}...")
        safe_print(f"[DEBUG] tool_registry exists: {self.tool_registry is not None}")
        
        safe_print(f"{agent['role']} is working...")
        safe_print(f"")
        
        tool_results = []
        
        # SPECIAL HANDLING FOR WEB SPECIALIST - Force browser control
        safe_print(f"[DEBUG] Checking if web_specialist: {agent_key == 'web_specialist'}")
        
        if agent_key == "web_specialist" and self.tool_registry:
            safe_print(f"[AUTO-DETECT] Browser task detection started...")
            
            # Extract URL from ORIGINAL task (not the transformed one)
            url = self._extract_url_from_task(task_for_url)  
            safe_print(f"[DEBUG] Extracting URL from: {task_for_url}")
            safe_print(f"[DEBUG] Extracted URL: {url}")
            
            if url:
                safe_print(f"[AUTO-DETECT] Target URL: {url}")
                safe_print(f"[AUTO-DETECT] Using tool: browser_control")
                
                try:
                    # FORCE browser control execution
                    safe_print(f"[DEBUG] Calling tool_registry.execute_tool...")
                    tool_result = await self.tool_registry.execute_tool(
                        tool_name="browser_control",
                        action="open",
                        url=url
                    )
                    safe_print(f"[DEBUG] Tool result received: {tool_result}")
                    
                    if tool_result.get('success'):
                        result_text = tool_result.get('output', '')
                        safe_print(f"[SUCCESS] Browser executed successfully!")
                        safe_print(f"[SUCCESS] Result: {result_text}")
                        
                        tool_results.append({
                            'tool': 'browser_control',
                            'params': {'action': 'open', 'url': url},
                            'result': result_text,
                            'success': True
                        })
                        
                        # Create agent output with tool result
                        agent_output = f"Successfully opened {url}\n\n{result_text}\n\nBrowser automation completed."
                        
                        safe_print(f"[COMPLETE] {agent['role']} completed with tool results")
                        
                        return {
                            'role': agent['role'],
                            'task': task,
                            'output': agent_output,
                            'tools_used': tool_results
                        }
                    else:
                        safe_print(f"[ERROR] Browser failed: {tool_result.get('error', 'Unknown')}")
                
                except Exception as e:
                    safe_print(f"[ERROR] Browser exception: {str(e)}")
                    import traceback
                    traceback.print_exc()
            else:
                safe_print(f"[WARNING] Could not extract URL from task: {task}")
        else:
            if agent_key != "web_specialist":
                safe_print(f"[INFO] Not web_specialist, skipping auto-detect")
            if not self.tool_registry:
                safe_print(f"[WARNING] tool_registry is None!")
        
        # For other agents or if browser failed, use LLM
        agent_output = self._call_agent(agent_key, task, context)
        
        # Try to detect tool usage from LLM response (for other agents)
        if agent['tools'] and self.tool_registry and "{" in agent_output:
            import json
            import re
            
            json_match = re.search(r'\{[^}]+\}', agent_output)
            if json_match:
                try:
                    tool_request = json.loads(json_match.group())
                    
                    if tool_request.get('use_tool') and tool_request.get('tool_name'):
                        tool_name = tool_request['tool_name']
                        tool_params = tool_request.get('params', {})
                        
                        if tool_name in agent['tools']:
                            safe_print(f"Using tool: {tool_name}")
                            safe_print(f"Params: {tool_params}")
                            
                            try:
                                tool_result = await self.tool_registry.execute_tool(
                                    tool_name=tool_name,
                                    **tool_params
                                )
                                
                                if tool_result.get('success'):
                                    result_text = tool_result.get('output', '')
                                    safe_print(f"Tool executed successfully!")
                                    safe_print(f"Result: {result_text[:200]}...")
                                    
                                    tool_results.append({
                                        'tool': tool_name,
                                        'params': tool_params,
                                        'result': result_text,
                                        'success': True
                                    })
                                    
                                    agent_output = agent_output.replace(json_match.group(), 
                                                                       f"\n\n[Tool Used: {tool_name}]\nResult: {result_text}")
                                else:
                                    safe_print(f"Tool failed: {tool_result.get('error', 'Unknown')}")
                            
                            except Exception as e:
                                safe_print(f"Tool execution error: {str(e)}")
                
                except json.JSONDecodeError:
                    pass
        
        safe_print(f"{agent['role']} completed")
        
        return {
            'role': agent['role'],
            'task': task,
            'output': agent_output,
            'tools_used': tool_results
        }
    
    def _extract_url_from_task(self, task: str) -> Optional[str]:
        """Extract URL from natural language task"""
        import re
        
        task_lower = task.lower()
        
        # Check for direct URLs
        url_pattern = r'https?://[^\s]+'
        url_match = re.search(url_pattern, task)
        if url_match:
            return url_match.group()
        
        # Map common site names to URLs
        site_mappings = {
            'google': 'https://www.google.com',
            'india today': 'https://www.indiatoday.in',
            'indiatoday': 'https://www.indiatoday.in',
            'python': 'https://www.python.org',
            'python.org': 'https://www.python.org',
            'github': 'https://github.com',
            'github trending': 'https://github.com/trending',
            'stackoverflow': 'https://stackoverflow.com',
            'stack overflow': 'https://stackoverflow.com',
            'wikipedia': 'https://www.wikipedia.org',
            'youtube': 'https://www.youtube.com',
            'amazon': 'https://www.amazon.com',
            'facebook': 'https://www.facebook.com',
            'twitter': 'https://www.twitter.com',
            'reddit': 'https://www.reddit.com',
            'bbc': 'https://www.bbc.com',
            'bbc news': 'https://www.bbc.com/news',
            'cnn': 'https://www.cnn.com',
            'example': 'https://example.com',
            'example.com': 'https://example.com'
        }
        
        # Try to find a match
        for site_name, url in site_mappings.items():
            if site_name in task_lower:
                return url
        
        # If no mapping, try to extract domain-like pattern
        domain_pattern = r'([a-zA-Z0-9-]+\.(com|org|net|in|co\.uk|io))'
        domain_match = re.search(domain_pattern, task)
        if domain_match:
            domain = domain_match.group()
            return f'https://www.{domain}' if not domain.startswith('www') else f'https://{domain}'
        
        return None
    
    def run_workflow(self, task: str, agents_to_use: List[str] = None) -> Dict:
        """Run CrewAI workflow with real tool execution"""
        if agents_to_use is None:
            agents_to_use = ["researcher", "data_analyst", "planner", "writer"]
        
        safe_print(f"")
        safe_print(f"Enhanced CrewAI Workflow with Real Tools")
        safe_print(f"")
        safe_print(f"{task}")
        safe_print(f"{', '.join(agents_to_use)}")
        safe_print(f"")
        
        results = {}
        context = f"Main task: {task}"
        
        # Execute each agent
        for agent_name in agents_to_use:
            if agent_name not in self.agents:
                safe_print(f"Unknown agent: {agent_name}")
                continue
            
            # Get agent-specific task
            agent_task = self._get_agent_task(agent_name, task, context)
            
            # Execute with tools (pass original task for URL extraction)
            try:
                # Use synchronous wrapper for browser control
                result = self._run_agent_sync(agent_name, agent_task, context, original_task=task)
            except Exception as e:
                safe_print(f"Error executing agent: {e}")
                import traceback
                traceback.print_exc()
                result = {
                    'role': self.agents[agent_name]['role'],
                    'task': agent_task,
                    'output': f"Error: {str(e)}",
                    'tools_used': []
                }
            
            results[agent_name] = result
            
            # Update context
            context += f"\n\n{result['role']} contribution:\n{result['output']}"
            
            # Add tool results to context
            if result['tools_used']:
                context += f"\nTools used: {', '.join([t['tool'] for t in result['tools_used']])}"
        
        safe_print(f"")
        safe_print(f"Enhanced CrewAI Workflow Complete")
        safe_print(f"")
        
        return {
            "success": True,
            "task": task,
            "agents_used": agents_to_use,
            "results": results,
            "final_context": context
        }
    
    def _run_agent_sync(self, agent_key: str, task: str, context: str, original_task: str = None) -> Dict:
        """Synchronous wrapper for agent execution"""
        safe_print(f"run_agent_sync called for {agent_key}")
        
        import nest_asyncio
       
        # Allow nested event loops
        try:
            nest_asyncio.apply()
            safe_print(f"nest_asyncio applied")
        except Exception as e:
            safe_print(f"nest_asyncio failed: {e}")
        
        # Get or create event loop
        try:
            loop = asyncio.get_running_loop()
            safe_print(f"Found running loop: {loop}")
            # Loop is already running (FastAPI context)
            # Run in a separate thread to avoid blocking
            import concurrent.futures
            import threading
            
            result_container = {}
            exception_container = {}
            
            def run_in_thread():
                try:
                    safe_print(f"Thread started for async execution")
                    new_loop = asyncio.new_event_loop()
                    asyncio.set_event_loop(new_loop)
                    result = new_loop.run_until_complete(
                        self._execute_agent_with_tools(agent_key, task, context, original_task)
                    )
                    result_container['result'] = result
                    safe_print(f"Thread execution successful")
                except Exception as e:
                    safe_print(f"Thread execution failed: {e}")
                    import traceback
                    traceback.print_exc()
                    exception_container['error'] = e
                finally:
                    new_loop.close()
            
            thread = threading.Thread(target=run_in_thread)
            thread.start()
            thread.join(timeout=60)  # 60 second timeout
            
            if thread.is_alive():
                safe_print(f"Thread timeout!")
                raise TimeoutError("Agent execution timed out after 60 seconds")
            
            if 'error' in exception_container:
                raise exception_container['error']
            
            if 'result' not in result_container:
                raise RuntimeError("No result returned from thread")
            
            return result_container['result']
            
        except RuntimeError as e:
            if "no running event loop" not in str(e).lower():
                safe_print(f"RuntimeError (not event loop): {e}")
                raise
            
            # No running loop, create one
            safe_print(f"No running loop, creating new one")
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                result = loop.run_until_complete(
                    self._execute_agent_with_tools(agent_key, task, context, original_task)
                )
                safe_print(f"New loop execution successful")
                return result
            except Exception as e:
                safe_print(f"New loop execution failed: {e}")
                import traceback
                traceback.print_exc()
                raise
            finally:
                loop.close()
    
    def _get_agent_task(self, agent_name: str, main_task: str, context: str) -> str:
        """Get specific task for each agent - simplified to avoid syntax errors"""
        
        # For web_specialist, just pass the original task (browser logic handles it automatically)
        if agent_name == "web_specialist":
            return f"BROWSER TASK: {main_task}"
        
        # For other agents, just pass the main task
        return main_task


# Test
if __name__ == "__main__":
    import sys
    
    if not os.getenv("GROQ_API_KEY"):
        print("❌ GROQ_API_KEY not set!")
        sys.exit(1)
    
    crew = EnhancedCrewAI()
    results = crew.run_workflow(
        task="Search for Python tutorials and analyze the top 3",
        agents_to_use=["researcher", "data_analyst", "writer"]
    )
    
    print("\n" + "="*70)
    print("RESULTS")
    print("="*70)
    for agent, data in results['results'].items():
        safe_print(f"{data['output'][:200]}...")
        if data['tools_used']:
            safe_print(f"{', '.join([t['tool'] for t in data['tools_used']])}")

