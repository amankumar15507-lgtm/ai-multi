# -*- coding: utf-8 -*-
"""
Multi-Agent State Machine Executor
Uses Planner -> Agent workflow with visible browser and explicit state tracking
"""

import os
import re
import time
from typing import Dict, List, Optional, Any
from transitions import Machine
from groq import Groq


class WorkflowStateMachine:
    """
    Master workflow state machine for multi-agent coordination.
    
    States:
        - idle: Waiting for task
        - planning: Planner agent analyzing task
        - assigning: Breaking down task into sub-tasks
        - executing: Running assigned agent tasks
        - reviewing: Checking results
        - complete: Workflow finished
        - error: Something failed
    """
    
    states = ['idle', 'planning', 'assigning', 'executing', 'reviewing', 'complete', 'error']
    
    transitions = [
        {'trigger': 'start_workflow', 'source': 'idle', 'dest': 'planning'},
        {'trigger': 'plan_created', 'source': 'planning', 'dest': 'assigning'},
        {'trigger': 'tasks_assigned', 'source': 'assigning', 'dest': 'executing'},
        {'trigger': 'execution_done', 'source': 'executing', 'dest': 'reviewing'},
        {'trigger': 'review_passed', 'source': 'reviewing', 'dest': 'complete'},
        {'trigger': 'review_failed', 'source': 'reviewing', 'dest': 'executing'},
        {'trigger': 'workflow_failed', 'source': '*', 'dest': 'error'},
        {'trigger': 'reset', 'source': '*', 'dest': 'idle'},
    ]
    
    def __init__(self):
        self.machine = Machine(
            model=self,
            states=WorkflowStateMachine.states,
            transitions=WorkflowStateMachine.transitions,
            initial='idle'
        )
        self.task = None
        self.plan = []
        self.current_step = 0
        self.results = {}
        self.state_history = []
    
    def log_state(self, message: str = ""):
        """Log state transition"""
        entry = {
            'state': self.state,
            'step': self.current_step,
            'time': time.time(),
            'message': message
        }
        self.state_history.append(entry)
        print(f"[WORKFLOW] State: {self.state} | Step: {self.current_step} | {message}")


class BrowserStateMachine:
    """
    Browser automation with VISIBLE window (no headless).
    Opens website in actual browser tab user can see.
    """
    
    states = ['idle', 'launching', 'navigating', 'loaded', 'extracting', 'complete', 'error']
    
    transitions = [
        {'trigger': 'launch', 'source': 'idle', 'dest': 'launching'},
        {'trigger': 'browser_ready', 'source': 'launching', 'dest': 'navigating'},
        {'trigger': 'page_loaded', 'source': 'navigating', 'dest': 'loaded'},
        {'trigger': 'start_extract', 'source': 'loaded', 'dest': 'extracting'},
        {'trigger': 'extract_done', 'source': 'extracting', 'dest': 'complete'},
        {'trigger': 'fail', 'source': '*', 'dest': 'error'},
        {'trigger': 'reset', 'source': '*', 'dest': 'idle'},
    ]
    
    def __init__(self):
        self.machine = Machine(
            model=self,
            states=BrowserStateMachine.states,
            transitions=BrowserStateMachine.transitions,
            initial='idle'
        )
        self.driver = None
        self.url = None
        self.page_title = None
        self.page_content = None
    
    def open_visible_browser(self, url: str) -> Dict:
        """Open browser in VISIBLE mode (not headless) - user can see it"""
        self.url = url
        result = {
            'success': False,
            'states': [],
            'output': '',
            'error': None
        }
        
        try:
            # State: idle -> launching
            self.launch()
            result['states'].append('launching')
            print(f"[BROWSER] Launching visible browser...")
            
            from selenium import webdriver
            from selenium.webdriver.chrome.options import Options
            from selenium.webdriver.common.by import By
            from selenium.webdriver.support.ui import WebDriverWait
            from selenium.webdriver.support import expected_conditions as EC
            
            chrome_options = Options()
            # Smaller window that appears over/beside the webapp
            chrome_options.add_argument("--window-size=800,600")
            chrome_options.add_argument("--window-position=600,100")
            chrome_options.add_argument("--disable-notifications")
            chrome_options.add_argument("--disable-popup-blocking")
            
            self.driver = webdriver.Chrome(options=chrome_options)
            
            # State: launching -> navigating
            self.browser_ready()
            result['states'].append('navigating')
            print(f"[BROWSER] Browser opened! Navigating to: {url}")
            
            self.driver.get(url)
            
            # Wait for page to load
            WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located((By.TAG_NAME, "body"))
            )
            
            self.page_title = self.driver.title
            
            # State: navigating -> loaded
            self.page_loaded()
            result['states'].append('loaded')
            print(f"[BROWSER] Page loaded: {self.page_title}")
            
            # State: loaded -> extracting
            self.start_extract()
            result['states'].append('extracting')
            print(f"[BROWSER] Extracting content...")
            
            # Get page content
            body = self.driver.find_element(By.TAG_NAME, "body")
            self.page_content = body.text[:1000] if body.text else ""
            
            # State: extracting -> complete
            self.extract_done()
            result['states'].append('complete')
            print(f"[BROWSER] Complete!")
            
            result['success'] = True
            result['output'] = f"""
=== BROWSER OPENED ===
URL: {url}
Title: {self.page_title}

Page Preview:
{self.page_content}
=====================
"""
            # Keep browser open for user to see!
            print(f"[BROWSER] Browser window is open - user can see it!")
            
        except Exception as e:
            self.fail()
            result['states'].append('error')
            result['error'] = str(e)
            print(f"[BROWSER] Error: {e}")
            
            # Close on error
            if self.driver:
                try:
                    self.driver.quit()
                except:
                    pass
        
        return result
    
    async def click_element_by_text(self, text: str) -> bool:
        """Find and click an element by its text"""
        if not self.driver: return False
        try:
            from selenium.webdriver.common.by import By
            # Try to find link, button or any clickable element with this text
            selectors = [
                f"//a[contains(text(), '{text}')]",
                f"//button[contains(text(), '{text}')]",
                f"//*[text()='{text}']",
                f"//*[contains(text(), '{text}')]"
            ]
            for selector in selectors:
                try:
                    element = self.driver.find_element(By.XPATH, selector)
                    if element:
                        element.click()
                        time.sleep(2)
                        return True
                except:
                    continue
            return False
        except:
            return False

    def get_interaction_context(self) -> Dict:
        """Get current browser state for planner analysis"""
        if not self.driver: return {}
        try:
            links = self.driver.find_elements(By.TAG_NAME, "a")
            link_texts = [l.text.strip() for l in links if l.text.strip()][:20]
            
            return {
                'url': self.driver.current_url,
                'title': self.driver.title,
                'links': link_texts,
                'snippet': self.driver.find_element(By.TAG_NAME, "body").text[:1000] if self.driver.find_element(By.TAG_NAME, "body") else ""
            }
        except:
            return {}

    def go_back(self):
        """Go back to previous page"""
        if self.driver:
            self.driver.back()
            time.sleep(2)

    def close_browser(self):
        """Close the browser when done"""
        if self.driver:
            try:
                self.driver.quit()
                print("[BROWSER] Browser closed")
            except:
                pass
            self.driver = None
        self.reset()
    
    def search_and_navigate(self, search_query: str) -> Dict:
        """
        Search for a keyword on Google and navigate to first result.
        Uses state machine to track: search → result → click → destination
        """
        result = {
            'success': False,
            'states': ['search_started'],
            'output': '',
            'error': None,
            'final_url': None
        }
        
        try:
            print(f"\n[SEARCH] Starting search for: '{search_query}'")
            
            from selenium import webdriver
            from selenium.webdriver.chrome.options import Options
            from selenium.webdriver.common.by import By
            from selenium.webdriver.common.keys import Keys
            from selenium.webdriver.support.ui import WebDriverWait
            from selenium.webdriver.support import expected_conditions as EC
            import time
            
            # State: launching browser
            self.launch()
            result['states'].append('launching')
            
            chrome_options = Options()
            # Smaller window that appears over/beside the webapp
            chrome_options.add_argument("--window-size=800,600")
            chrome_options.add_argument("--window-position=600,100")
            chrome_options.add_argument("--disable-notifications")
            
            self.driver = webdriver.Chrome(options=chrome_options)
            
            # State: navigating to DuckDuckGo (more automation-friendly than Google)
            self.browser_ready()
            result['states'].append('navigating_to_duckduckgo')
            print(f"[SEARCH] Opening DuckDuckGo...")
            
            # Use DuckDuckGo - it's more automation-friendly
            search_url = f"https://duckduckgo.com/?q={search_query.replace(' ', '+')}"
            self.driver.get(search_url)
            time.sleep(3)
            
            # State: waiting for results
            result['states'].append('waiting_results')
            print(f"[SEARCH] Waiting for search results...")
            
            time.sleep(2)
            
            # State: clicking first result
            result['states'].append('clicking_result')
            print(f"[SEARCH] Finding first result...")
            
            # Try to find and click the first organic search result
            first_result = None
            target_url = None
            
            # DuckDuckGo result selectors
            selectors = [
                "article[data-testid='result'] a[data-testid='result-title-a']",
                "div.result__body a.result__a",
                "a[data-testid='result-extras-url-link']",
                "h2.result__title a",
                ".react-results--main a[href^='http']"
            ]
            
            for selector in selectors:
                try:
                    links = self.driver.find_elements(By.CSS_SELECTOR, selector)
                    for link in links:
                        href = link.get_attribute("href")
                        if href and href.startswith("http") and "duckduckgo" not in href:
                            first_result = link
                            target_url = href
                            break
                    if first_result:
                        break
                except:
                    continue
            
            # Fallback: Get any external link
            if not first_result:
                try:
                    all_links = self.driver.find_elements(By.TAG_NAME, "a")
                    for link in all_links:
                        href = link.get_attribute("href")
                        if href and href.startswith("http") and "duckduckgo" not in href and "duck.com" not in href:
                            # Skip common non-result links
                            if any(skip in href for skip in ['javascript:', '#', 'about:', 'privacy', 'terms']):
                                continue
                            first_result = link
                            target_url = href
                            break
                except:
                    pass
            
            if first_result:
                target_url = first_result.get_attribute("href")
                print(f"[SEARCH] Found result: {target_url[:60]}...")
                first_result.click()
                
                # State: waiting for destination page
                result['states'].append('loading_destination')
                print(f"[SEARCH] Loading destination page...")
                
                time.sleep(3)
                
                # State: destination reached
                result['states'].append('destination_reached')
                self.page_title = self.driver.title
                result['final_url'] = self.driver.current_url
                
                print(f"[SEARCH] Reached: {self.page_title}")
                
                # Get page content
                try:
                    body = self.driver.find_element(By.TAG_NAME, "body")
                    self.page_content = body.text[:1000] if body.text else ""
                except:
                    self.page_content = ""
                
                result['success'] = True
                result['states'].append('complete')
                result['output'] = f"""
=== SEARCH & NAVIGATE SUCCESS ===
Query: {search_query}
Destination: {result['final_url']}
Title: {self.page_title}

Page Preview:
{self.page_content[:500]}...
=================================
"""
            else:
                result['error'] = "Could not find any search results to click"
                result['states'].append('no_results')
                print(f"[SEARCH] No results found!")
                
        except Exception as e:
            result['error'] = str(e)
            result['states'].append('error')
            print(f"[SEARCH] Error: {e}")
            
            if self.driver:
                try:
                    self.driver.quit()
                except:
                    pass
                self.driver = None
        
        return result


class MultiAgentStateMachine:
    """
    Multi-agent executor with Planner-first workflow.
    
    Flow:
    1. Planner analyzes task and creates action plan
    2. Tasks are assigned to appropriate agents
    3. Each agent executes with state tracking
    4. Results are collected and reviewed
    """
    
    # URL mappings
    URL_MAPPINGS = {
        'india today': 'https://www.indiatoday.in',
        'indiatoday': 'https://www.indiatoday.in',
        'google': 'https://www.google.com',
        'youtube': 'https://www.youtube.com',
        'twitter': 'https://twitter.com',
        'facebook': 'https://www.facebook.com',
        'github': 'https://github.com',
        'python': 'https://www.python.org',
        'wikipedia': 'https://www.wikipedia.org',
        'amazon': 'https://www.amazon.in',
        'flipkart': 'https://www.flipkart.com',
        'linkedin': 'https://www.linkedin.com',
        'reddit': 'https://www.reddit.com',
        'stackoverflow': 'https://stackoverflow.com',
    }
    
    # Agent definitions
    AGENTS = {
        'planner': {
            'role': 'Strategic Planner',
            'goal': 'Analyze tasks and create step-by-step action plans',
            'icon': 'P'
        },
        'web_specialist': {
            'role': 'Web Specialist', 
            'goal': 'Execute browser automation and web navigation',
            'icon': 'W'
        },
        'researcher': {
            'role': 'Senior Researcher',
            'goal': 'Search and gather information',
            'icon': 'R'
        },
        'data_analyst': {
            'role': 'Data Analyst',
            'goal': 'Analyze and interpret data',
            'icon': 'D'
        },
        'writer': {
            'role': 'Content Writer',
            'goal': 'Create written content and summaries',
            'icon': 'C'
        },
        'eligibility_engine': {
            'role': 'Eligibility Engine',
            'goal': 'Check criteria and eligibility for various schemes',
            'icon': 'E'
        }
    }
    
    def __init__(self, groq_api_key: str = None):
        self.groq_api_key = groq_api_key or os.getenv("GROQ_API_KEY")
        if not self.groq_api_key:
            raise ValueError("GROQ_API_KEY required")
        
        self.client = Groq(api_key=self.groq_api_key)
        self.workflow_sm = WorkflowStateMachine()
        self.browser_sm = BrowserStateMachine()
        self.stop_signal = False # Interrupt flag
        self.latest_status = "Waiting..." # Progress tracking
        self.interactive_mode = False # Human-in-the-loop toggle
        self.task_id = None # Current task ID for feedback loops
        
        # Shared context mapping for agents
        self.URL_MAPPINGS = {
            'india today': 'https://www.indiatoday.in',
            'google': 'https://www.google.com',
            'openai': 'https://www.openai.com',
            'deepmind': 'https://www.deepmind.com',
            'github': 'https://github.com',
            'linkedin': 'https://www.linkedin.com',
            'reddit': 'https://www.reddit.com',
            'stackoverflow': 'https://stackoverflow.com',
        }
        
        print("[INIT] MultiAgentStateMachine initialized")
        print("[INIT] Using VISIBLE browser (not headless)")
        print("[INIT] Planner-first workflow enabled")
    
    def extract_url(self, task: str) -> Optional[str]:
        """Extract URL from task"""
        task_lower = task.lower()
        
        for site_name, url in self.URL_MAPPINGS.items():
            if site_name in task_lower:
                return url
        
        # Try domain pattern
        domain_pattern = r'([a-zA-Z0-9-]+\.(com|org|net|in|io))'
        match = re.search(domain_pattern, task)
        if match:
            domain = match.group()
            return f'https://www.{domain}'
        
        return None
    
    def call_planner(self, task: str) -> Dict:
        """
        Step 1: Planner analyzes the task and creates action plan
        """
        print(f"\n{'='*60}")
        print(f"[PLANNER] Analyzing task...")
        print(f"{'='*60}")
        
        planner_prompt = f"""You are a Strategic Planner. Analyze this task and create a simple action plan.

TASK: {task}

Create a step-by-step plan with these rules:
1. Identify what needs to be done
2. Assign each step to the right agent:
   - web_specialist: Open websites, browse pages
   - researcher: Search for information
   - data_analyst: Analyze data/numbers
   - writer: Create summaries/reports

Output format (just the steps, one per line):
Step 1: [agent_name] - [action description]
Step 2: [agent_name] - [action description]
..."""

        try:
            response = self.client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[
                    {"role": "system", "content": "You are a task planner. Be concise."},
                    {"role": "user", "content": planner_prompt}
                ],
                temperature=0.3,
                max_tokens=300
            )
            
            plan_text = response.choices[0].message.content.strip()
            print(f"[PLANNER] Plan created:\n{plan_text}")
            
            # Parse plan into steps
            steps = []
            for line in plan_text.split('\n'):
                if 'step' in line.lower() and ':' in line:
                    steps.append(line.strip())
            
            return {
                'success': True,
                'plan_text': plan_text,
                'steps': steps,
                'agent': 'planner'
            }
            
        except Exception as e:
            return {
                'success': False,
                'error': str(e),
                'agent': 'planner'
            }
    
    def execute_web_task(self, task: str) -> Dict:
        """
        Execute web task with recursive feedback loop:
        Planner -> Web Specialist -> Analysis -> Planner
        """
        MAX_HOPS = 4
        hops = 0
        success = False
        final_output = ""
        tools_used = []
        
        # Initial URL extraction
        url = self.extract_url(task)
        
        if url:
            print(f"[WEB_SPECIALIST] Starting at direct URL: {url}")
            result = self.browser_sm.open_visible_browser(url)
            tools_used.append({
                'tool': 'browser_control',
                'params': {'action': 'open', 'url': url},
                'success': result['success']
            })
        else:
            print(f"[WEB_SPECIALIST] No direct URL - searching web...")
            search_query = self._extract_search_keywords(task)
            result = self.browser_sm.search_and_navigate(search_query)
            tools_used.append({
                'tool': 'web_search',
                'params': {'action': 'search_and_navigate', 'query': search_query},
                'success': result['success'],
                'final_url': result.get('final_url')
            })

        while hops < MAX_HOPS:
            if self.stop_signal:
                print("[WEB_SPECIALIST] STOP SIGNAL RECEIVED. Terminating loop.")
                break
                
            hops += 1
            browser_state = self.browser_sm.get_interaction_context()

            # --- INTERACTIVE MODE ---
            if self.interactive_mode and self.task_id:
                from app_simple import task_inputs
                self.latest_status = "Awaiting your instruction..."
                print(f"[WEB_SPECIALIST] Waiting for user instruction for {self.task_id}...")
                
                user_instr = None
                while not user_instr and not self.stop_signal:
                    user_instr = task_inputs.get(str(self.task_id))
                    if user_instr:
                        del task_inputs[str(self.task_id)]
                        break
                    time.sleep(1)
                
                if user_instr:
                    msg = f"User says: {user_instr}"
                    self.latest_status = msg
                    print(f"[WEB_SPECIALIST] {msg}")
                    # Incorporate user instruction into the task context
                    task = f"{task} (Current User Instruction: {user_instr})"

            # CONSULT PLANNER: "Is this the right page? What next?"
            msg = f"Hop {hops}: Consulting Planner for {browser_state.get('url', 'Unknown')[:40]}..."
            self.latest_status = msg
            print(f"[WEB_SPECIALIST] {msg}")
            
            planner_analysis = self._planner_evaluate_page(task, browser_state)
            
            if planner_analysis.get('is_goal_reached'):
                print(f"[WEB_SPECIALIST] Goal reached! (Confirmed by Planner)")
                success = True
                final_output = f"Successfully reached the destination. \nPage Title: {browser_state.get('title')}\nURL: {browser_state.get('url')}\nContent Summary: {browser_state.get('snippet', '')[:500]}"
                break
            
            action = planner_analysis.get('action')
            if action == 'back':
                print(f"[WEB_SPECIALIST] Planner says WRONG PAGE. Going back...")
                self.browser_sm.go_back()
                tools_used.append({'tool': 'browser_navigation', 'params': {'action': 'back'}, 'success': True})
            elif action == 'click' and planner_analysis.get('target'):
                target = planner_analysis.get('target')
                print(f"[WEB_SPECIALIST] Planner says CLICK: '{target}'")
                
                # Execute click (we need to make this async/threaded if possible, but keeping it simple for now)
                try:
                    import asyncio
                    # Use a helper to run the async click in the context
                    from concurrent.futures import ThreadPoolExecutor
                    with ThreadPoolExecutor() as executor:
                        clicked = executor.submit(asyncio.run, self.browser_sm.click_element_by_text(target)).result()
                except:
                    # Fallback for non-async environments
                    clicked = False # Will be handled by the click_element_by_text if it was synchronous
                    
                tools_used.append({
                    'tool': 'browser_click', 
                    'params': {'target': target}, 
                    'success': clicked
                })
                if not clicked:
                    print(f"[WEB_SPECIALIST] Failed to click '{target}'. Ending loop.")
                    break
            else:
                print(f"[WEB_SPECIALIST] Planner is unsure or says stop. Ending loop.")
                break

        return {
            'success': success,
            'output': final_output if success else f"Reached: {self.browser_sm.driver.current_url if self.browser_sm.driver else 'None'}",
            'agent': 'web_specialist',
            'tools_used': tools_used,
            'hops': hops
        }

    def _planner_evaluate_page(self, goal: str, state: Dict) -> Dict:
        """Internal LLM call to act as the 'Navigation Mind'"""
        import json
        prompt = f"""
        YOU ARE THE NAVIGATION MIND of an agent.
        GOAL: {goal}
        
        CURRENT BROWSER STATE:
        URL: {state.get('url')}
        Title: {state.get('title')}
        Visible Links (Top 20): {', '.join(state.get('links', []))}
        Content Snippet: {state.get('snippet', '')[:800]}
        
        DECIDE NEXT ACTION:
        - If we reached the goal page OR the content satisfies the user's need, set "is_goal_reached": true.
        - If this looks like the wrong site or a dead end, set "action": "back".
        - If we need to click a link to get closer to the goal, set "action": "click" and "target": "EXACT LINK TEXT".
        
        Return ONLY valid JSON:
        {{
            "is_goal_reached": boolean,
            "action": "click" | "back" | "none",
            "target": "text if clicking",
            "reason": "short explanation"
        }}
        """
        
        try:
            response = self.client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.0,
                response_format={ "type": "json_object" }
            )
            return json.loads(response.choices[0].message.content)
        except:
            return {"is_goal_reached": False, "action": "none", "target": None}
    
    def _extract_search_keywords(self, task: str) -> str:
        """Extract search keywords from task"""
        # Remove common action words
        keywords = task.lower()
        remove_words = ['take me to', 'go to', 'open', 'visit', 'show me', 'navigate to',
                       'browse', 'find', 'search for', 'look for', 'please', 'can you',
                       'i want to', 'the', 'a', 'an', 'page', 'website', 'site']
        
        for word in remove_words:
            keywords = keywords.replace(word, '')
        
        # Clean up whitespace
        keywords = ' '.join(keywords.split())
        
        # If too short, use original task
        if len(keywords) < 3:
            keywords = task
        
        return keywords.strip()
    
    def _ask_llm_next_step(self, task: str, current_state: Dict, completed_agents: List[str]) -> Dict:
        """
        Ask LLM to evaluate current progress and decide the next step.
        Returns: {'action': 'continue'|'search'|'click'|'extract'|'stop', 'target': str, 'reason': str}
        """
        import json
        
        browser_state = ""
        if self.browser_sm.driver:
            try:
                from selenium.webdriver.common.by import By
                url = self.browser_sm.driver.current_url
                title = self.browser_sm.driver.title
                body = self.browser_sm.driver.find_element(By.TAG_NAME, "body")
                content = body.text[:500] if body.text else ""
                links = self.browser_sm.driver.find_elements(By.TAG_NAME, "a")
                link_texts = [l.text.strip() for l in links if l.text.strip()][:15]
                
                browser_state = f"""
CURRENT BROWSER STATE:
URL: {url}
Title: {title}
Content Preview: {content}
Available Links: {', '.join(link_texts)}
"""
            except:
                browser_state = "Browser active but cannot read state"
        else:
            browser_state = "No browser open yet"
        
        prompt = f"""You are the Navigation Mind for a web automation agent.

ORIGINAL GOAL: {task}

{browser_state}

COMPLETED AGENTS: {', '.join(completed_agents) if completed_agents else 'None'}

CURRENT CONTEXT:
{current_state.get('context', 'No context yet')[:500]}

Based on the current state, decide the NEXT action:

1. If we haven't searched yet, return: {{"action": "search", "target": "search query", "reason": "why"}}
2. If on search results, click a result: {{"action": "click_result", "target": "0", "reason": "click first result"}}
3. If on a website, extract info: {{"action": "extract", "target": "what to extract", "reason": "why"}}
4. If we need to click something: {{"action": "click", "target": "link text", "reason": "why"}}
5. If goal is achieved: {{"action": "stop", "target": "", "reason": "goal reached"}}
6. If we should continue to next agent: {{"action": "continue", "target": "", "reason": "proceed to next"}}

Return ONLY valid JSON.
"""
        
        try:
            response = self.client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.2,
                max_tokens=150
            )
            
            text = response.choices[0].message.content.strip()
            
            # Try to extract JSON
            import re
            json_match = re.search(r'\{.*\}', text, re.DOTALL)
            if json_match:
                result = json.loads(json_match.group())
                print(f"[LLM-NEXT-STEP] Action: {result.get('action')} | Target: {result.get('target', '')[:30]} | Reason: {result.get('reason', '')[:40]}")
                return result
            else:
                return {"action": "continue", "target": "", "reason": "Could not parse LLM response"}
        except Exception as e:
            print(f"[LLM-NEXT-STEP] Error: {e}")
            return {"action": "continue", "target": "", "reason": str(e)}
    
    def execute_eligibility_task(self, task: str, context: str = "") -> Dict:
        """
        Execute eligibility engine task.
        Analyzes gathered info to check for scheme eligibility.
        """
        print(f"\n[ELIGIBILITY_ENGINE] Checking eligibility...")
        
        prompt = f"""You are an Eligibility Engine. Analyze the following context and check for eligibility for schemes relevant to the task.
        
        TASK: {task}
        CONTEXT: {context}
        
        Provide a clear breakdown of:
        1. Required documents/criteria
        2. Whether the user likely qualifies based on available info
        3. Missing information needed for a full check
        """
        
        try:
            response = self.client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[
                    {"role": "system", "content": "You are a specialized Eligibility Engine for government and private schemes."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3,
                max_tokens=600
            )
            
            output = response.choices[0].message.content.strip()
            return {
                'success': True,
                'output': output,
                'agent': 'eligibility_engine',
                'tools_used': []
            }
        except Exception as e:
            return {
                'success': False,
                'error': str(e),
                'agent': 'eligibility_engine',
                'tools_used': []
            }

    def execute_llm_task(self, task: str, agent_type: str, context: str = "") -> Dict:
        """Execute task using LLM with context support"""
        print(f"\n[{agent_type.upper()}] Processing...")
        
        try:
            full_content = f"CONTEXT FROM PREVIOUS STEPS:\n{context}\n\nCURRENT TASK: {task}" if context else task
            
            response = self.client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[
                    {"role": "system", "content": f"You are a {self.AGENTS.get(agent_type, {}).get('role', 'AI Assistant')}."},
                    {"role": "user", "content": full_content}
                ],
                temperature=0.7,
                max_tokens=800
            )
            
            output = response.choices[0].message.content.strip()
            return {
                'success': True,
                'output': output,
                'agent': agent_type,
                'tools_used': []
            }
            
        except Exception as e:
            return {
                'success': False,
                'error': str(e),
                'agent': agent_type,
                'tools_used': []
            }
    
    def run_workflow(self, task: str, agents_to_use: List[str] = None) -> Dict:
        """
        Run sequential workflow: Planner -> Researcher -> Eligibility -> Web -> Writer
        """
        # Specific order requested by user
        ordered_agents = ["planner", "researcher", "eligibility_engine", "web_specialist", "writer"]
        
        # Filter by what user actually selected in UI, but keep the order
        if agents_to_use:
            execution_order = [a for a in ordered_agents if a in agents_to_use]
        else:
            execution_order = ordered_agents

        print("\n" + "="*70)
        print("SEQUENTIAL MULTI-AGENT WORKFLOW")
        print("="*70)
        print(f"Task: {task}")
        print(f"Executing in order: {' -> '.join(execution_order)}")
        print("="*70)
        
        # Initialize workflow
        self.workflow_sm.reset()
        self.workflow_sm.task = task
        
        results = {}
        accumulated_context = ""
        
        try:
            # Step 1: PLANNING (Always runs first to set context)
            if "planner" in execution_order:
                self.workflow_sm.start_workflow()
                self.workflow_sm.log_state("Starting planning phase")
                
                planner_result = self.call_planner(task)
                results['planner'] = {
                    'role': 'Strategic Planner',
                    'task': 'Analyze and plan the workflow',
                    'output': planner_result.get('plan_text', 'Planning failed'),
                    'tools_used': []
                }
                accumulated_context += f"PLAN:\n{results['planner']['output']}\n\n"
                
                if planner_result['success']:
                    self.workflow_sm.plan_created()
                    
                    # --- INTERACTIVE PLAN APPROVAL ---
                    if self.interactive_mode and self.task_id:
                        from app_simple import task_inputs
                        self.latest_status = "Awaiting plan approval..."
                        print(f"[WORKFLOW] Waiting for plan approval for {self.task_id}...")
                        
                        user_feedback = None
                        while not user_feedback and not self.stop_signal:
                            user_feedback = task_inputs.get(str(self.task_id))
                            if user_feedback:
                                del task_inputs[str(self.task_id)]
                                break
                            time.sleep(1)
                        
                        if user_feedback and user_feedback.lower().startswith("modify:"):
                            new_task = user_feedback.replace("modify:", "").strip()
                            print(f"[WORKFLOW] User modified task: {new_task}")
                            return self.run_workflow(new_task, agents_to_use)
                else:
                    self.workflow_sm.workflow_failed()
                    return {'success': False, 'error': 'Planning failed', 'results': results, 'agents_used': execution_order}

            # Step 2: ASSIGNING
            self.workflow_sm.tasks_assigned()
            self.workflow_sm.log_state("Assignments finalized")
            
            # Track completed agents
            completed_agents = []
            
            # Step 3: EXECUTING SEQUENTIALLY with LLM guidance
            for agent_name in execution_order:
                if self.stop_signal:
                    self.latest_status = "Stopped by user"
                    break
                    
                if agent_name == 'planner':
                    continue
                
                self.workflow_sm.current_step += 1
                
                # === ASK LLM FOR NEXT STEP ===
                current_state = {'context': accumulated_context}
                llm_decision = self._ask_llm_next_step(task, current_state, completed_agents)
                
                action = llm_decision.get('action', 'continue')
                target = llm_decision.get('target', '')
                reason = llm_decision.get('reason', '')
                
                self.latest_status = f"LLM Decision: {action} - {reason[:40]}..."
                print(f"[WORKFLOW] LLM says: {action} -> {target[:30] if target else 'N/A'}")
                
                # Execute based on LLM decision
                if action == 'stop':
                    print(f"[WORKFLOW] LLM says goal reached: {reason}")
                    break
                
                elif action == 'search':
                    # Override to web_specialist with search task
                    self.latest_status = f"Searching: {target}..."
                    search_result = self.browser_sm.search_and_navigate(target)
                    accumulated_context += f"### SEARCH RESULT:\n{search_result}\n\n"
                    completed_agents.append('search')
                    continue  # Re-evaluate after search
                
                elif action == 'click_result':
                    # Click search result
                    if self.browser_sm.driver:
                        try:
                            from selenium.webdriver.common.by import By
                            index = int(target) if target.isdigit() else 0
                            selectors = [
                                "article[data-testid='result'] a[data-testid='result-title-a']",
                                ".result__a",
                                "a[data-testid='result-title-a']"
                            ]
                            for selector in selectors:
                                try:
                                    results_links = self.browser_sm.driver.find_elements(By.CSS_SELECTOR, selector)
                                    if results_links and len(results_links) > index:
                                        results_links[index].click()
                                        time.sleep(3)
                                        print(f"[WORKFLOW] Clicked search result {index}")
                                        break
                                except:
                                    continue
                        except Exception as e:
                            print(f"[WORKFLOW] Click result error: {e}")
                    completed_agents.append('click_result')
                    continue  # Re-evaluate after click
                
                elif action == 'extract':
                    # Extract info from current page
                    if self.browser_sm.driver:
                        try:
                            from selenium.webdriver.common.by import By
                            body = self.browser_sm.driver.find_element(By.TAG_NAME, "body")
                            content = body.text[:2000] if body.text else ""
                            accumulated_context += f"### EXTRACTED FROM PAGE:\n{content[:1500]}\n\n"
                            print(f"[WORKFLOW] Extracted {len(content)} chars from page")
                        except:
                            pass
                    completed_agents.append('extract')
                    continue  # Re-evaluate after extract
                
                elif action == 'click':
                    # Click specific element
                    if self.browser_sm.driver and target:
                        try:
                            from selenium.webdriver.common.by import By
                            element = self.browser_sm.driver.find_element(By.XPATH, f"//*[contains(text(), '{target}')]")
                            element.click()
                            time.sleep(2)
                            print(f"[WORKFLOW] Clicked: {target}")
                        except Exception as e:
                            print(f"[WORKFLOW] Click error: {e}")
                    completed_agents.append('click')
                    continue  # Re-evaluate after click
                
                # Default: Continue with normal agent execution
                msg = f"Executing {agent_name}..."
                self.latest_status = msg
                self.workflow_sm.log_state(msg)
                
                if agent_name == 'web_specialist':
                    # Web Specialist often needs to reach a destination URL
                    agent_result = self.execute_web_task(task)
                elif agent_name == 'eligibility_engine':
                    agent_result = self.execute_eligibility_task(task, accumulated_context)
                else:
                    # Researcher, Writer, etc. use LLM with accumulated context
                    agent_result = self.execute_llm_task(task, agent_name, accumulated_context)
                
                results[agent_name] = {
                    'role': self.AGENTS.get(agent_name, {}).get('role', agent_name),
                    'task': task,
                    'output': agent_result.get('output', agent_result.get('error', 'No output')),
                    'tools_used': agent_result.get('tools_used', [])
                }
                
                # Append to context for next agent
                if agent_result.get('success'):
                    accumulated_context += f"### {agent_name.upper()} OUTPUT:\n{agent_result.get('output')}\n\n"
                
                completed_agents.append(agent_name)

                # --- INTERACTIVE HUMAN REVIEW ---
                if self.interactive_mode and self.task_id:
                    from app_simple import task_inputs
                    self.latest_status = f"Awaiting review of {agent_name}'s output..."
                    print(f"[WORKFLOW] Waiting for review of {agent_name} output for {self.task_id}...")
                    
                    user_feedback = None
                    while not user_feedback and not self.stop_signal:
                        user_feedback = task_inputs.get(str(self.task_id))
                        if user_feedback:
                            del task_inputs[str(self.task_id)]
                            break
                        time.sleep(1)
                    
                    if user_feedback and user_feedback.lower().startswith("modify:"):
                        new_task = user_feedback.replace("modify:", "").strip()
                        print(f"[WORKFLOW] User redirecting after {agent_name}: {new_task}")
                        # We continue the loop but with modified context/task if needed?
                        # For simplicity, we just log it and update 'task' for the next agents.
                        task = new_task
                    elif user_feedback and user_feedback.lower() == "stop":
                        self.stop_signal = True
                        break
            
            # Step 4: REVIEWING
            self.workflow_sm.execution_done()
            self.workflow_sm.log_state("Workflow execution finished")
            
            # Check if any agent succeeded
            any_success = any(
                'output' in r and r['output'] and 'error' not in r.get('output', '').lower()
                for r in results.values()
            )
            
            if any_success:
                self.workflow_sm.review_passed()
                self.workflow_sm.log_state("Review passed - workflow complete!")
            else:
                self.workflow_sm.workflow_failed()
                self.workflow_sm.log_state("Review failed - no successful outputs")
            
        except Exception as e:
            self.workflow_sm.workflow_failed()
            self.workflow_sm.log_state(f"Workflow error: {e}")
            return {
                'success': False,
                'error': str(e),
                'results': results,
                'agents_used': agents_to_use
            }
        
        # NOTE: Browser stays open for user to see!
        # self.browser_sm.close_browser()  # Removed - keep browser open
        
        print("\n" + "="*70)
        print("WORKFLOW COMPLETE")
        print(f"Final State: {self.workflow_sm.state}")
        print(f"State History: {len(self.workflow_sm.state_history)} transitions")
        print("="*70)
        
        return {
            'success': self.workflow_sm.state == 'complete',
            'results': results,
            'agents_used': agents_to_use,
            'state_history': self.workflow_sm.state_history,
            'final_context': task
        }


# Backwards compatibility
StateMachineAgent = MultiAgentStateMachine


# Test
if __name__ == "__main__":
    print("Testing Multi-Agent State Machine with Search Fallback...")
    
    agent = MultiAgentStateMachine()
    
    # Test 1: Unknown URL - should trigger search
    print("\n" + "="*70)
    print("TEST: Search for unknown site (OpenAI)")
    print("="*70)
    
    result = agent.run_workflow(
        task="take me to OpenAI website",  # Not in URL_MAPPINGS - will search!
        agents_to_use=["planner", "web_specialist"]
    )
    
    print("\n" + "="*60)
    print("RESULT")
    print("="*60)
    print(f"Success: {result['success']}")
    print(f"Agents: {result['agents_used']}")
    
    for agent_name, data in result['results'].items():
        print(f"\n--- {agent_name} ---")
        print(f"Role: {data['role']}")
        output_preview = data['output'][:400] if data['output'] else 'No output'
        print(f"Output: {output_preview}...")
        print(f"Tools: {len(data['tools_used'])}")
        for tool in data['tools_used']:
            print(f"  Tool: {tool['tool']}")
            if tool.get('final_url'):
                print(f"  Final URL: {tool['final_url']}")

