# -*- coding: utf-8 -*-
"""
RL-Style State Engine for Agentic Workflow
Observe -> Act -> Feedback -> Learn -> Repeat

Features:
- Persistent conversation memory across sessions
- Browser state persistence across steps
- Planner plans specific tasks for Web Specialist
- Human-in-the-Loop at every decision point
- Environment observation and policy adjustment
"""

import os
import re
import time
import json
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field
from enum import Enum
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

from transitions import Machine
from groq import Groq


class EnvironmentState(Enum):
    """Observable states of the environment"""
    UNKNOWN = "unknown"
    PAGE_LOADED = "page_loaded"
    GOAL_REACHED = "goal_reached"
    WRONG_PAGE = "wrong_page"
    BLOCKED = "blocked"
    WAITING_INPUT = "waiting_input"
    ERROR = "error"


class AgentAction(Enum):
    """Possible actions the agent can take"""
    NAVIGATE = "navigate"
    CLICK = "click"
    TYPE = "type"
    BACK = "back"
    SEARCH = "search"
    READ = "read"
    ASK_HUMAN = "ask_human"
    COMPLETE = "complete"
    RETRY = "retry"


@dataclass
class Observation:
    """Environment observation at a point in time"""
    url: str = ""
    title: str = ""
    visible_text: str = ""
    links: List[str] = field(default_factory=list)
    state: EnvironmentState = EnvironmentState.UNKNOWN
    timestamp: float = field(default_factory=time.time)


@dataclass
class Experience:
    """Single experience tuple for learning"""
    observation: Observation
    action: AgentAction
    action_params: Dict[str, Any]
    reward: float  # -1 to 1
    next_observation: Observation
    human_feedback: Optional[str] = None


@dataclass
class ConversationMemory:
    """Persistent memory across sessions"""
    session_id: str
    task_history: List[Dict] = field(default_factory=list)
    learned_patterns: Dict[str, Any] = field(default_factory=dict)
    url_mappings: Dict[str, str] = field(default_factory=dict)
    failed_paths: List[str] = field(default_factory=list)
    successful_paths: List[str] = field(default_factory=list)
    human_preferences: Dict[str, str] = field(default_factory=dict)
    
    def to_dict(self) -> Dict:
        return {
            'session_id': self.session_id,
            'task_history': self.task_history,
            'learned_patterns': self.learned_patterns,
            'url_mappings': self.url_mappings,
            'failed_paths': self.failed_paths,
            'successful_paths': self.successful_paths,
            'human_preferences': self.human_preferences
        }
    
    @classmethod
    def from_dict(cls, data: Dict) -> 'ConversationMemory':
        return cls(
            session_id=data.get('session_id', ''),
            task_history=data.get('task_history', []),
            learned_patterns=data.get('learned_patterns', {}),
            url_mappings=data.get('url_mappings', {}),
            failed_paths=data.get('failed_paths', []),
            successful_paths=data.get('successful_paths', []),
            human_preferences=data.get('human_preferences', {})
        )


class PersistentBrowser:
    """Browser that persists across workflow steps"""
    
    def __init__(self):
        self.driver = None
        self.current_observation = Observation()
        self.history: List[Observation] = []
        
    def is_alive(self) -> bool:
        """Check if browser is still active"""
        if not self.driver:
            return False
        try:
            _ = self.driver.current_url
            return True
        except:
            return False
    
    def launch(self) -> bool:
        """Launch browser if not already running"""
        if self.is_alive():
            return True
            
        try:
            from selenium import webdriver
            from selenium.webdriver.chrome.options import Options
            
            chrome_options = Options()
            chrome_options.add_argument("--window-size=1000,700")
            chrome_options.add_argument("--window-position=500,50")
            chrome_options.add_argument("--disable-notifications")
            chrome_options.add_argument("--disable-popup-blocking")
            
            self.driver = webdriver.Chrome(options=chrome_options)
            print("[BROWSER] Launched persistent browser")
            return True
        except Exception as e:
            print(f"[BROWSER] Failed to launch: {e}")
            return False
    
    def observe(self) -> Observation:
        """Observe current browser state"""
        if not self.is_alive():
            return Observation(state=EnvironmentState.ERROR)
        
        try:
            from selenium.webdriver.common.by import By
            
            obs = Observation(
                url=self.driver.current_url,
                title=self.driver.title,
                timestamp=time.time()
            )
            
            # Get visible text
            try:
                body = self.driver.find_element(By.TAG_NAME, "body")
                obs.visible_text = body.text[:2000] if body.text else ""
            except:
                pass
            
            # Get links
            try:
                links = self.driver.find_elements(By.TAG_NAME, "a")
                obs.links = [l.text.strip() for l in links if l.text.strip()][:30]
            except:
                pass
            
            obs.state = EnvironmentState.PAGE_LOADED
            self.current_observation = obs
            self.history.append(obs)
            
            return obs
        except Exception as e:
            return Observation(state=EnvironmentState.ERROR)
    
    def navigate(self, url: str) -> Observation:
        """Navigate to URL and observe"""
        if not self.is_alive():
            self.launch()
        
        try:
            self.driver.get(url)
            time.sleep(2)
            return self.observe()
        except Exception as e:
            return Observation(state=EnvironmentState.ERROR)
    
    def click(self, text: str) -> Observation:
        """Click element by text and observe"""
        if not self.is_alive():
            return Observation(state=EnvironmentState.ERROR)
        
        try:
            from selenium.webdriver.common.by import By
            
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
                        return self.observe()
                except:
                    continue
            
            return Observation(state=EnvironmentState.ERROR)
        except:
            return Observation(state=EnvironmentState.ERROR)
    
    def search(self, query: str) -> Observation:
        """Search using DuckDuckGo"""
        search_url = f"https://duckduckgo.com/?q={query.replace(' ', '+')}"
        return self.navigate(search_url)
    
    def click_search_result(self, index: int = 0) -> Observation:
        """Click on a search result by index (0-based)"""
        if not self.is_alive():
            return Observation(state=EnvironmentState.ERROR)
        
        try:
            from selenium.webdriver.common.by import By
            from selenium.webdriver.support.ui import WebDriverWait
            from selenium.webdriver.support import expected_conditions as EC
            
            # Wait for search results to load
            time.sleep(2)
            
            # DuckDuckGo result selectors
            result_selectors = [
                "article[data-testid='result'] a[data-testid='result-title-a']",
                ".result__a",
                "a[data-testid='result-title-a']",
                ".result__title a",
                "h2 a"
            ]
            
            for selector in result_selectors:
                try:
                    results = self.driver.find_elements(By.CSS_SELECTOR, selector)
                    if results and len(results) > index:
                        print(f"[BROWSER] Clicking search result {index + 1}: {results[index].text[:50]}")
                        results[index].click()
                        time.sleep(3)  # Wait for page to load
                        return self.observe()
                except Exception as e:
                    continue
            
            print("[BROWSER] Could not find search results to click")
            return self.observe()
        except Exception as e:
            print(f"[BROWSER] Error clicking search result: {e}")
            return Observation(state=EnvironmentState.ERROR)
    
    def extract_eligibility_info(self) -> dict:
        """Extract eligibility criteria and requirements from current page"""
        if not self.is_alive():
            return {"error": "Browser not active"}
        
        try:
            from selenium.webdriver.common.by import By
            
            page_text = ""
            try:
                body = self.driver.find_element(By.TAG_NAME, "body")
                page_text = body.text[:5000] if body.text else ""
            except:
                pass
            
            # Look for common eligibility patterns
            result = {
                "title": self.driver.title,
                "url": self.driver.current_url,
                "content": page_text[:2000],
                "links": [],
                "potential_criteria": []
            }
            
            # Extract links that might be relevant
            try:
                links = self.driver.find_elements(By.TAG_NAME, "a")
                for link in links[:20]:
                    text = link.text.strip().lower()
                    if any(kw in text for kw in ['eligibility', 'criteria', 'apply', 'requirements', 'who can', 'benefits']):
                        result["links"].append({
                            "text": link.text.strip(),
                            "href": link.get_attribute("href")
                        })
            except:
                pass
            
            # Extract text containing eligibility keywords
            eligibility_keywords = ['eligible', 'eligibility', 'criteria', 'requirement', 'must be', 'should be', 'who can', 'age limit', 'income', 'annual income']
            lines = page_text.split('\n')
            for line in lines:
                line_lower = line.lower()
                if any(kw in line_lower for kw in eligibility_keywords):
                    if len(line.strip()) > 10 and len(line.strip()) < 500:
                        result["potential_criteria"].append(line.strip())
            
            return result
        except Exception as e:
            return {"error": str(e)}
    
    def scroll_down(self) -> Observation:
        """Scroll down the page to load more content"""
        if not self.is_alive():
            return Observation(state=EnvironmentState.ERROR)
        
        try:
            self.driver.execute_script("window.scrollBy(0, 500);")
            time.sleep(1)
            return self.observe()
        except:
            return self.observe()
    
    def go_back(self) -> Observation:
        """Go back to previous page"""
        if self.is_alive():
            self.driver.back()
            time.sleep(1)
            return self.observe()
        return Observation(state=EnvironmentState.ERROR)
    
    def get_clickable_elements(self) -> List[Dict]:
        """
        Extract ALL clickable elements from the page for LLM to choose from.
        Returns a list of elements with their text, type, and index for clicking.
        Includes relevance scoring and smart filtering.
        """
        if not self.is_alive():
            return []
        
        try:
            from selenium.webdriver.common.by import By
            
            # Elements to skip (navigation, UI, ads)
            skip_patterns = [
                'sign in', 'log in', 'login', 'register', 'sign up', 'subscribe',
                'cookie', 'privacy', 'terms', 'about us', 'contact', 'help',
                'menu', 'close', 'settings', 'preferences', 'share', 'follow',
                'twitter', 'facebook', 'instagram', 'linkedin', 'youtube',
                'advertisement', 'sponsored', 'ad ', 'ads', 'next page', 'prev',
                'load more', 'show more', 'see all', 'view all', 'read more',
                'duckduckgo', 'google', 'bing', 'search', 'images', 'videos',
                'news', 'maps', 'shopping', 'tools', 'all regions', 'safe search'
            ]
            
            elements = []
            seen_texts = set()
            
            # Get all clickable elements
            clickable_selectors = [
                ("a[href]", "link"),  # Links with href
                ("button:not([disabled])", "button"),  # Enabled buttons
                ("input[type='submit']", "submit"),
                ("[role='button']", "button"),
                ("[role='link']", "link"),
            ]
            
            for selector, elem_type in clickable_selectors:
                try:
                    found = self.driver.find_elements(By.CSS_SELECTOR, selector)
                    for elem in found:
                        try:
                            # Check if visible
                            if not elem.is_displayed():
                                continue
                            
                            # Get text
                            text = elem.text.strip() or elem.get_attribute("value") or elem.get_attribute("aria-label") or elem.get_attribute("title") or ""
                            text = text.strip()
                            
                            # Skip if too short, too long, or duplicate
                            if len(text) < 3 or len(text) > 150:
                                continue
                            if text.lower() in seen_texts:
                                continue
                            
                            # Skip navigation/UI patterns
                            text_lower = text.lower()
                            if any(skip in text_lower for skip in skip_patterns):
                                continue
                            
                            # Get href
                            href = elem.get_attribute("href") if elem_type == "link" else None
                            
                            # Skip internal navigation links
                            if href:
                                if href.startswith('#') or href.startswith('javascript:'):
                                    continue
                                if 'duckduckgo.com' in href and 'q=' not in href:
                                    continue
                            
                            # Calculate relevance score
                            score = self._calculate_element_score(text, href, elem_type)
                            
                            seen_texts.add(text.lower())
                            elements.append({
                                "index": len(elements),
                                "type": elem_type,
                                "text": text[:80],
                                "href": href[:100] if href else None,
                                "score": score
                            })
                            
                        except:
                            continue
                except:
                    continue
            
            # Sort by relevance score (highest first)
            elements.sort(key=lambda x: x.get('score', 0), reverse=True)
            
            # Re-index after sorting
            for i, elem in enumerate(elements):
                elem['index'] = i
            
            return elements[:30]  # Return top 30 most relevant
            
        except Exception as e:
            print(f"[BROWSER] Error getting clickable elements: {e}")
            return []
    
    def _calculate_element_score(self, text: str, href: str, elem_type: str) -> int:
        """Calculate relevance score for an element (higher = more likely to be useful)"""
        score = 0
        text_lower = text.lower()
        
        # Bonus for longer descriptive text (likely content, not UI)
        if len(text) > 20:
            score += 2
        if len(text) > 50:
            score += 2
        
        # Bonus for external links
        if href and not any(s in href for s in ['duckduckgo', 'google', 'bing', 'javascript']):
            score += 5
        
        # Bonus for government/official sites
        if href and any(s in href for s in ['.gov', '.org', 'official', 'portal']):
            score += 3
        
        # Bonus for keywords suggesting content
        content_keywords = ['eligibility', 'apply', 'scheme', 'benefit', 'criteria', 'requirement', 
                          'how to', 'guide', 'document', 'form', 'download', 'registration']
        for kw in content_keywords:
            if kw in text_lower:
                score += 3
        
        # Penalty for UI-like patterns
        ui_patterns = ['click here', 'learn more', 'read more', 'see more', 'view']
        for pattern in ui_patterns:
            if pattern in text_lower:
                score -= 1
        
        # Bonus for links (vs buttons)
        if elem_type == 'link':
            score += 1
        
        return score
    
    def click_by_index(self, index: int) -> Observation:
        """Click an element by its index from get_clickable_elements()"""
        if not self.is_alive():
            return Observation(state=EnvironmentState.ERROR)
        
        try:
            from selenium.webdriver.common.by import By
            
            elements = []
            clickable_selectors = [
                "a", "button", "input[type='submit']", "input[type='button']",
                "[onclick]", "[role='button']", "[role='link']"
            ]
            
            for selector in clickable_selectors:
                try:
                    found = self.driver.find_elements(By.CSS_SELECTOR, selector)
                    for elem in found:
                        text = elem.text.strip() or elem.get_attribute("value") or ""
                        if text and len(text) > 1 and len(text) < 100:
                            elements.append(elem)
                except:
                    continue
            
            # Remove duplicates
            seen = set()
            unique = []
            for elem in elements:
                text = elem.text.strip() or elem.get_attribute("value") or ""
                if text not in seen:
                    seen.add(text)
                    unique.append(elem)
            
            if index < len(unique):
                print(f"[BROWSER] Clicking element {index}: {unique[index].text[:30]}")
                unique[index].click()
                time.sleep(2)
                return self.observe()
            else:
                print(f"[BROWSER] Index {index} out of range (max {len(unique)})")
                return self.observe()
        except Exception as e:
            print(f"[BROWSER] Error clicking by index: {e}")
            return Observation(state=EnvironmentState.ERROR)
    
    def close(self):
        """Close browser"""
        if self.driver:
            try:
                self.driver.quit()
            except:
                pass
            self.driver = None


class RLStateEngine:
    """
    Reinforcement Learning-style State Engine
    
    Implements: Observe -> Plan -> Act -> Feedback -> Learn -> Repeat
    
    Features:
    - Persistent conversation memory
    - Persistent browser state
    - Human-in-the-loop at every decision
    - Planner creates specific Web Specialist tasks
    - Learns from experience
    """
    
    # States for the workflow state machine
    states = ['idle', 'observing', 'planning', 'acting', 'awaiting_feedback', 
              'learning', 'goal_reached', 'failed']
    
    transitions = [
        {'trigger': 'start', 'source': 'idle', 'dest': 'observing'},
        {'trigger': 'observed', 'source': 'observing', 'dest': 'planning'},
        {'trigger': 'planned', 'source': 'planning', 'dest': 'awaiting_feedback'},
        {'trigger': 'human_approved', 'source': 'awaiting_feedback', 'dest': 'acting'},
        {'trigger': 'human_modified', 'source': 'awaiting_feedback', 'dest': 'planning'},
        {'trigger': 'acted', 'source': 'acting', 'dest': 'observing'},
        {'trigger': 'goal_achieved', 'source': 'observing', 'dest': 'goal_reached'},
        {'trigger': 'learn', 'source': '*', 'dest': 'learning'},
        {'trigger': 'continue_loop', 'source': 'learning', 'dest': 'observing'},
        {'trigger': 'fail', 'source': '*', 'dest': 'failed'},
        {'trigger': 'reset', 'source': '*', 'dest': 'idle'},
        # New: Allow direct planning -> acting for streamlined flow
        {'trigger': 'auto_approve', 'source': 'awaiting_feedback', 'dest': 'acting'},
    ]
    
    def __init__(self, groq_api_key: str = None):
        self.groq_api_key = groq_api_key or os.getenv("GROQ_API_KEY")
        if not self.groq_api_key:
            raise ValueError("GROQ_API_KEY required")
        
        self.client = Groq(api_key=self.groq_api_key)
        
        # State machine
        self.machine = Machine(
            model=self,
            states=RLStateEngine.states,
            transitions=RLStateEngine.transitions,
            initial='idle'
        )
        
        # Persistent components
        self.browser = PersistentBrowser()
        self.memory = ConversationMemory(session_id=f"session_{int(time.time())}")
        self.experience_buffer: List[Experience] = []
        
        # Current workflow state
        self.current_task = ""
        self.current_plan: List[Dict] = []
        self.current_step = 0
        self.current_observation = Observation()
        self.last_action = None  # Track last action to prevent repeats
        self.search_done = False  # Track if search was already done
        
        # Human interaction
        self.task_id = None
        self.interactive_mode = True  # Always on for HITL
        self.stop_signal = False
        self.latest_status = "Idle"
        
        # Callbacks for human input (set by API)
        self._human_input_callback = None
        self._human_input = None
        
        print("[RL-ENGINE] Initialized with:")
        print("  - Persistent browser")
        print("  - Conversation memory")
        print("  - Human-in-the-loop enabled")
        print("  - RL-style learning loop")
    
    def set_memory(self, memory_data: Dict):
        """Load memory from previous session"""
        self.memory = ConversationMemory.from_dict(memory_data)
        print(f"[MEMORY] Loaded {len(self.memory.task_history)} previous tasks")
        print(f"[MEMORY] Learned {len(self.memory.url_mappings)} URL mappings")
    
    def get_memory(self) -> Dict:
        """Export memory for persistence"""
        return self.memory.to_dict()
    
    def _wait_for_human_input(self, prompt: str, timeout: int = 30) -> Optional[str]:
        """Wait for human input with timeout, fallback to LLM feedback"""
        if not self.interactive_mode or not self.task_id:
            # No human input available, use LLM feedback
            return self._get_llm_feedback(prompt)
        
        from app_simple import task_inputs
        
        self.latest_status = prompt
        print(f"[HITL] {prompt}")
        
        start_time = time.time()
        while time.time() - start_time < timeout:
            if self.stop_signal:
                return "STOP"
            
            user_input = task_inputs.get(str(self.task_id))
            if user_input:
                del task_inputs[str(self.task_id)]
                print(f"[HITL] Received: {user_input}")
                
                # If user says "auto", let LLM take over
                if 'auto' in user_input.lower():
                    return self._get_llm_feedback(prompt)
                
                return user_input
            
            time.sleep(1)
        
        # Timeout - get LLM feedback instead
        print("[HITL] Timeout - using LLM auto-feedback")
        return self._get_llm_feedback(prompt)
    
    def _get_llm_feedback(self, context: str) -> str:
        """Use LLM to evaluate the current state and provide feedback"""
        obs = self.current_observation
        
        prompt = f"""You are an AI assistant evaluating the progress of a web automation task.

ORIGINAL GOAL: {self.current_task}

CURRENT SITUATION:
{context}

CURRENT PAGE:
URL: {obs.url if obs.url else 'No page loaded'}
Title: {obs.title if obs.title else 'Unknown'}
Content Preview: {obs.visible_text[:400] if obs.visible_text else 'No content'}

Evaluate the progress and respond with ONE of these:
- "continue" - if we should proceed with the current approach
- "good" - if the action was successful and on track
- "bad" - if we're going in the wrong direction
- "redirect: [new approach]" - if we need to change strategy

Keep response short (just the keyword or redirect instruction).
"""
        
        try:
            response = self.client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.2,
                max_tokens=50
            )
            
            feedback = response.choices[0].message.content.strip().lower()
            print(f"[LLM-FEEDBACK] {feedback}")
            return feedback
        except Exception as e:
            print(f"[LLM-FEEDBACK] Error: {e}")
            return "continue"  # Default to continuing
    
    def _observe_environment(self) -> Observation:
        """Observe the current environment state"""
        if not self.browser.is_alive():
            self.browser.launch()
        
        obs = self.browser.observe()
        self.current_observation = obs
        
        # Analyze if goal is reached
        obs.state = self._analyze_state(obs)
        
        return obs
    
    def _analyze_state(self, obs: Observation) -> EnvironmentState:
        """Use LLM to analyze if current state matches goal"""
        if not obs.url or obs.state == EnvironmentState.ERROR:
            return EnvironmentState.UNKNOWN
        
        prompt = f"""Analyze this browser state relative to the goal.

GOAL: {self.current_task}

CURRENT STATE:
URL: {obs.url}
Title: {obs.title}
Content Preview: {obs.visible_text[:500]}

Is the goal achieved? Respond with ONE word:
- REACHED: Goal is fully satisfied
- PROGRESS: On the right track but not done
- WRONG: This is not the right direction
- UNCLEAR: Need more information
"""
        try:
            response = self.client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.1,
                max_tokens=20
            )
            
            result = response.choices[0].message.content.strip().upper()
            
            if "REACHED" in result:
                return EnvironmentState.GOAL_REACHED
            elif "WRONG" in result:
                return EnvironmentState.WRONG_PAGE
            else:
                return EnvironmentState.PAGE_LOADED
        except:
            return EnvironmentState.UNKNOWN
    
    def _create_plan(self, task: str, observation: Observation) -> List[Dict]:
        """
        Smart Planner that:
        1. Retrieves memory/learnings before deciding
        2. Gets ALL clickable elements from page
        3. Asks LLM to choose which element to click
        """
        # === MEMORY RETRIEVAL ===
        memory_context = self._retrieve_memory_context(task)
        
        # === GET CLICKABLE ELEMENTS ===
        clickable_elements = self.browser.get_clickable_elements()
        elements_list = ""
        if clickable_elements:
            elements_list = "CLICKABLE ELEMENTS ON PAGE:\n"
            for elem in clickable_elements[:30]:
                elements_list += f"  [{elem['index']}] ({elem['type']}) \"{elem['text']}\""
                if elem.get('href'):
                    elements_list += f" -> {elem['href'][:50]}"
                elements_list += "\n"
        
        # === DETECT PAGE TYPE ===
        page_type = "empty"
        if observation.url:
            if any(s in observation.url for s in ['duckduckgo.com', 'google.com', 'bing.com']):
                page_type = "search_results"
            elif observation.url.startswith('http'):
                page_type = "website"
        
        # === BUILD PROMPT ===
        prompt = f"""You are an intelligent Web Navigation Agent. Your goal is to complete the user's task by navigating websites.

TASK: {task}

=== MEMORY & LEARNINGS ===
{memory_context}

=== CURRENT PAGE STATE ===
URL: {observation.url or 'No page loaded'}
Title: {observation.title or 'Unknown'}
Page Type: {page_type}
Content Preview: {observation.visible_text[:500] if observation.visible_text else 'No content'}

{elements_list}

=== LAST ACTION ===
{json.dumps(self.last_action) if self.last_action else 'None (first action)'}

=== AVAILABLE ACTIONS ===
1. CLICK_ELEMENT: Click an element by its index number from the list above
   Example: {{"action": "CLICK_ELEMENT", "target": "5", "reason": "Click 'Apply Now' button"}}

2. SEARCH: Search on DuckDuckGo (ONLY if no page loaded yet)
   Example: {{"action": "SEARCH", "target": "PM Kisan eligibility criteria", "reason": "Find information"}}

3. NAVIGATE: Go directly to a URL (if you know it from memory)
   Example: {{"action": "NAVIGATE", "target": "https://example.com", "reason": "Go to known site"}}

4. EXTRACT: Extract and save information from current page
   Example: {{"action": "EXTRACT", "target": "eligibility criteria", "reason": "Save requirements found"}}

5. SCROLL: Scroll down to see more content
   Example: {{"action": "SCROLL", "target": "", "reason": "Load more content"}}

6. BACK: Go back to previous page
   Example: {{"action": "BACK", "target": "", "reason": "Wrong page, go back"}}

=== RULES ===
- If on search results, use CLICK_ELEMENT to click a result (choose by index)
- If on a website, look at the clickable elements and choose the most relevant one
- ALWAYS specify the element index for CLICK_ELEMENT
- Do NOT repeat the same action twice
- Return ONLY a JSON array with 1 action

=== YOUR DECISION ===
Based on the task, memory, and current page, what is the BEST next action?
Return as JSON array:
"""
        
        try:
            response = self.client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[
                    {"role": "system", "content": "You are a precise web navigation agent. Return ONLY valid JSON array with one action. Choose the most relevant clickable element index."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.2,
                max_tokens=300
            )
            
            text = response.choices[0].message.content.strip()
            print(f"[PLANNER] LLM Response: {text[:200]}")
            
            # Extract JSON
            json_match = re.search(r'\[.*\]', text, re.DOTALL)
            if json_match:
                plan = json.loads(json_match.group())
                return plan
            
            # Fallback based on page type
            if page_type == "search_results" and clickable_elements:
                return [{"action": "CLICK_ELEMENT", "target": "0", "reason": "Click first search result"}]
            elif page_type == "website" and clickable_elements:
                return [{"action": "EXTRACT", "target": "information", "reason": "Extract page content"}]
            else:
                return [{"action": "SEARCH", "target": task, "reason": "Start search"}]
                
        except Exception as e:
            print(f"[PLANNER] Error: {e}")
            return [{"action": "SEARCH", "target": task, "reason": "Fallback"}]
    
    def _retrieve_memory_context(self, task: str) -> str:
        """Retrieve relevant memory for the current task"""
        context_parts = []
        
        # Previous tasks
        if self.memory.task_history:
            recent = self.memory.task_history[-5:]
            context_parts.append("PREVIOUS TASKS:")
            for t in recent:
                status = t.get('status', 'unknown')
                context_parts.append(f"  - {t.get('task', 'Unknown')[:50]} [{status}]")
        
        # Learned URL mappings
        if self.memory.url_mappings:
            context_parts.append("\nLEARNED URL SHORTCUTS:")
            for key, url in list(self.memory.url_mappings.items())[:5]:
                context_parts.append(f"  - '{key}' -> {url[:60]}")
        
        # Successful paths (what worked before)
        if self.memory.successful_paths:
            context_parts.append("\nSUCCESSFUL PAGES VISITED:")
            for path in self.memory.successful_paths[-5:]:
                context_parts.append(f"  - {path[:60]}")
        
        # Failed paths (what to avoid)
        if self.memory.failed_paths:
            context_parts.append("\nFAILED PATHS (AVOID):")
            for path in self.memory.failed_paths[-3:]:
                context_parts.append(f"  - {path[:60]}")
        
        # Human preferences
        if self.memory.human_preferences:
            context_parts.append("\nUSER PREFERENCES:")
            for pref_key, pref_val in list(self.memory.human_preferences.items())[:3]:
                context_parts.append(f"  - {pref_key[:30]}: {pref_val[:50]}")
        
        return "\n".join(context_parts) if context_parts else "No previous memory."
    
    def _execute_action(self, action: Dict) -> Tuple[bool, Observation]:
        """Execute a single action and return (success, new_observation)"""
        action_type = action.get('action', '').upper()
        target = action.get('target', '')
        
        print(f"[ACTION] {action_type}: {target}")
        self.latest_status = f"Executing: {action_type} - {target[:40]}..."
        
        if action_type == 'NAVIGATE':
            obs = self.browser.navigate(target)
        elif action_type == 'SEARCH':
            obs = self.browser.search(target)
        elif action_type == 'CLICK':
            obs = self.browser.click(target)
        elif action_type == 'CLICK_ELEMENT':
            # Click element by index from get_clickable_elements()
            index = int(target) if target.isdigit() else 0
            obs = self.browser.click_by_index(index)
        elif action_type == 'CLICK_RESULT':
            # Click search result by index (legacy support)
            index = int(target) if target.isdigit() else 0
            obs = self.browser.click_search_result(index)
        elif action_type == 'EXTRACT':
            # Extract eligibility info from current page
            info = self.browser.extract_eligibility_info()
            obs = self.browser.observe()
            # Store extracted info in memory for future retrieval
            if info.get('potential_criteria'):
                obs.visible_text = f"EXTRACTED CRITERIA:\n" + "\n".join(info['potential_criteria'][:10])
                print(f"[EXTRACT] Found {len(info['potential_criteria'])} eligibility criteria")
                # Save to memory
                self.memory.learned_patterns['last_extracted'] = {
                    'url': info.get('url', ''),
                    'title': info.get('title', ''),
                    'criteria': info['potential_criteria'][:10]
                }
        elif action_type == 'SCROLL':
            obs = self.browser.scroll_down()
        elif action_type == 'BACK':
            obs = self.browser.go_back()
        elif action_type == 'READ':
            obs = self.browser.observe()
            # Also try to extract eligibility info
            info = self.browser.extract_eligibility_info()
            if info.get('potential_criteria'):
                print(f"[READ] Found eligibility info: {len(info['potential_criteria'])} items")
        else:
            obs = self.browser.observe()
        
        # Track the action to prevent repeats
        self.last_action = action
        
        # Mark search as done if we just searched
        if action_type == 'SEARCH':
            self.search_done = True
            print("[ACTION] Search marked as done - next action should be CLICK_RESULT")
        
        success = obs.state != EnvironmentState.ERROR
        return success, obs
    
    def _calculate_reward(self, prev_obs: Observation, action: Dict, 
                          new_obs: Observation, human_feedback: str) -> float:
        """Calculate reward based on state change and human feedback"""
        reward = 0.0
        
        # Goal reached = max reward
        if new_obs.state == EnvironmentState.GOAL_REACHED:
            reward = 1.0
        # Wrong page = negative
        elif new_obs.state == EnvironmentState.WRONG_PAGE:
            reward = -0.5
        # Error = very negative
        elif new_obs.state == EnvironmentState.ERROR:
            reward = -1.0
        # Progress = small positive
        else:
            reward = 0.1
        
        # Human feedback modifiers
        if human_feedback:
            feedback_lower = human_feedback.lower()
            if 'good' in feedback_lower or 'correct' in feedback_lower or 'yes' in feedback_lower:
                reward += 0.3
            elif 'bad' in feedback_lower or 'wrong' in feedback_lower or 'no' in feedback_lower:
                reward -= 0.3
        
        return max(-1.0, min(1.0, reward))  # Clamp to [-1, 1]
    
    def _generate_spoken_summary(self, task: str, final_obs: Observation, extracted_info: List) -> str:
        """Generate a natural language summary suitable for TTS"""
        try:
            # Build context from extracted info
            info_context = ""
            if extracted_info:
                for info in extracted_info[:3]:
                    if isinstance(info, dict):
                        if info.get('title'):
                            info_context += f"Page: {info['title']}\n"
                        if info.get('potential_criteria'):
                            info_context += "Key information found:\n"
                            for c in info['potential_criteria'][:3]:
                                info_context += f"- {c[:100]}\n"
                        if info.get('content'):
                            info_context += f"Content: {info['content'][:200]}\n"
            
            prompt = f"""You are a voice assistant summarizing the results of a web browsing task.

ORIGINAL TASK: {task}

FINAL PAGE REACHED:
Title: {final_obs.title or 'Unknown'}
URL: {final_obs.url or 'Unknown'}
Content: {final_obs.visible_text[:400] if final_obs.visible_text else 'No content visible'}

EXTRACTED INFORMATION:
{info_context if info_context else 'No specific information extracted yet.'}

Generate a SHORT, natural spoken summary (2-3 sentences max) that:
1. Says what was found or accomplished
2. Mentions the key information if any was extracted
3. Is suitable for text-to-speech (avoid abbreviations, use natural language)
4. If the task mentions a language (Hindi, Marathi), respond in that language

Keep it concise and conversational, as if you're telling a friend what you found."""

            response = self.client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.7,
                max_tokens=200
            )
            
            summary = response.choices[0].message.content.strip()
            print(f"[SUMMARY] Generated: {summary[:100]}...")
            return summary
            
        except Exception as e:
            print(f"[SUMMARY] Error generating summary: {e}")
            # Fallback summary
            return f"Task completed. I found {final_obs.title or 'the requested page'} at {final_obs.url[:50] if final_obs.url else 'the website'}."
    
    def _learn_from_experience(self, experience: Experience):
        """Update policy based on experience"""
        # Record URL mappings for successful navigations
        if experience.reward > 0.5 and experience.action == AgentAction.NAVIGATE:
            # Learn this URL for similar tasks
            task_keywords = self.current_task.lower().split()[:3]
            key = '_'.join(task_keywords)
            self.memory.url_mappings[key] = experience.action_params.get('target', '')
            print(f"[LEARN] Mapped '{key}' -> {experience.action_params.get('target')}")
        
        # Track successful/failed paths
        if experience.reward > 0:
            self.memory.successful_paths.append(experience.next_observation.url)
        elif experience.reward < 0:
            self.memory.failed_paths.append(experience.next_observation.url)
        
        # Store human preferences
        if experience.human_feedback:
            self.memory.human_preferences[self.current_task[:50]] = experience.human_feedback
        
        # Add to experience buffer
        self.experience_buffer.append(experience)
    
    def _ask_human_next_step(self, task: str, action: Dict, result_obs: Observation) -> str:
        """Use LLM to generate a context-aware question for the user"""
        prompt = f"""You are an AI Agent executing a task. You just performed an action and need human guidance on what to do next.

TASK: {task}
LAST ACTION: {action.get('action')} -> {action.get('target', '')}

CURRENT BROWSER STATE:
URL: {result_obs.url}
Title: {result_obs.title}
Content Preview: {result_obs.visible_text[:300] if result_obs.visible_text else 'No content'}

Based on this, generate a concise, natural language question to ask the user. 
- Explain briefly what happened (e.g. "I opened the page but it looks like a login screen").
- Ask specifically about the next logical step.
- Do NOT output JSON. Just the plain text question.
"""
        try:
            response = self.client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.7,
                max_tokens=100
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            return f"Action {action.get('action')} completed. What should I do next?"

    def _llm_decide_next_state(self, task: str, observation: Observation, user_input: str = None) -> Dict:
        """
        Core LLM-driven state decision maker.
        Uses memory + current state + user input to decide what to do next.
        
        IMPORTANT: Has hard rules to prevent getting stuck.
        """
        
        # === HARD RULES TO FORCE PROGRESSION ===
        # Rule 1: If on search results page, MUST click a result (never search again)
        if observation.url and any(s in observation.url for s in ['duckduckgo.com', 'google.com/search', 'bing.com/search']):
            clickable = self.browser.get_clickable_elements()
            if clickable:
                # Skip list of navigation/UI elements
                skip_texts = [
                    'images', 'videos', 'news', 'maps', 'more', 'settings', 'tools', 'search',
                    'duckduckgo', 'home', 'about', 'privacy', 'terms', 'help', 'feedback',
                    'next', 'previous', 'page', 'safe search', 'all regions', 'any time',
                    'sign in', 'log in', 'menu', 'close', 'twitter', 'facebook', 'reddit'
                ]
                
                # Find first actual search result (skip short texts and navigation)
                for elem in clickable:
                    text = elem.get('text', '').lower().strip()
                    href = elem.get('href', '') or ''
                    
                    # Skip if text is too short (likely button/nav)
                    if len(text) < 10:
                        continue
                    
                    # Skip navigation elements
                    if any(skip in text for skip in skip_texts):
                        continue
                    
                    # Skip internal DuckDuckGo links
                    if 'duckduckgo.com' in href and 'q=' not in href:
                        continue
                    
                    # This looks like a real result
                    print(f"[RULE] On search page -> Clicking result: {elem['text'][:40]}")
                    return {
                        "decision": "continue",
                        "action": {"action": "CLICK_ELEMENT", "target": str(elem['index']), "reason": f"Click search result: {elem['text'][:30]}"},
                        "state_reason": "On search results - clicking first relevant result"
                    }
                
                # If no good result found, try clicking element index 5-10 (usually results)
                if len(clickable) > 5:
                    print(f"[RULE] No clear result found -> Clicking element 5")
                    return {
                        "decision": "continue",
                        "action": {"action": "CLICK_ELEMENT", "target": "5", "reason": "Click probable search result"},
                        "state_reason": "Clicking middle element as likely result"
                    }
        
        # Rule 2: If last action was SEARCH, force click (don't search again)
        if self.last_action and self.last_action.get('action', '').upper() == 'SEARCH':
            clickable = self.browser.get_clickable_elements()
            if clickable and len(clickable) > 5:
                # Click element 5 which is usually a search result
                print("[RULE] Last action was SEARCH -> Clicking element 5")
                return {
                    "decision": "continue", 
                    "action": {"action": "CLICK_ELEMENT", "target": "5", "reason": "Click search result after search"},
                    "state_reason": "Just searched - now clicking a result"
                }
        
        # Rule 3: If we've searched before, don't search again
        search_blocked = self.search_done
        
        # === RETRIEVE ALL MEMORY ===
        memory_context = self._retrieve_memory_context(task)
        
        # === GET PAGE ELEMENTS ===
        clickable_elements = self.browser.get_clickable_elements()
        elements_str = ""
        if clickable_elements:
            elements_str = "CLICKABLE ELEMENTS ON THIS PAGE:\n"
            for elem in clickable_elements[:25]:
                elements_str += f"  [{elem['index']}] {elem['type']}: \"{elem['text'][:50]}\"\n"
        else:
            elements_str = "NO CLICKABLE ELEMENTS FOUND (page may be loading)"
        
        # === GET EXTRACTED INFO FROM MEMORY ===
        extracted_info = ""
        if self.memory.learned_patterns.get('last_extracted'):
            ext = self.memory.learned_patterns['last_extracted']
            extracted_info = f"\nPREVIOUSLY EXTRACTED:\n  Title: {ext.get('title', 'N/A')}\n"
            if ext.get('criteria'):
                extracted_info += "  Criteria found:\n"
                for c in ext['criteria'][:5]:
                    extracted_info += f"    - {c[:80]}\n"
        
        # === DETERMINE PAGE TYPE ===
        page_type = "unknown"
        if not observation.url:
            page_type = "no_page"
        elif any(s in observation.url for s in ['duckduckgo', 'google.com/search', 'bing.com/search']):
            page_type = "SEARCH_RESULTS"
        else:
            page_type = "WEBSITE"
        
        # === BUILD DECISION PROMPT ===
        search_note = "\n⚠️ SEARCH IS BLOCKED - You have already searched. You MUST click an element instead." if search_blocked else ""
        
        prompt = f"""You are an intelligent AI Agent navigating websites.

=== TASK ===
{task}

=== CURRENT PAGE ===
Type: {page_type}
URL: {observation.url or 'None'}
Title: {observation.title or 'Unknown'}
Content Preview: {observation.visible_text[:300] if observation.visible_text else 'Empty'}

{elements_str}
{search_note}

=== MEMORY ===
{memory_context}
{extracted_info}

=== LAST ACTION ===
{json.dumps(self.last_action) if self.last_action else 'None (this is the first action)'}

=== INSTRUCTIONS ===
{"You are on a SEARCH RESULTS page. Click a result to visit a website. Use CLICK_ELEMENT with the index." if page_type == "SEARCH_RESULTS" else ""}
{"You are on a WEBSITE. Look at the elements and click on relevant links, or EXTRACT information." if page_type == "WEBSITE" else ""}
{"No page loaded yet. Use SEARCH to find what you need." if page_type == "no_page" and not search_blocked else ""}

Choose ONE action:
- CLICK_ELEMENT: Click element [index] from the list 
- EXTRACT: Extract information from this page
- SCROLL: Scroll down
- NAVIGATE: Go to a specific URL
- SEARCH: Search (ONLY if no page loaded){"" if not search_blocked else " ❌ BLOCKED"}

JSON Response:
{{"decision": "continue", "action": {{"action": "CLICK_ELEMENT", "target": "5", "reason": "why"}}, "state_reason": "explanation"}}
"""
        
        try:
            response = self.client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[
                    {"role": "system", "content": "You are a web navigation agent. Return valid JSON only. Always prefer CLICK_ELEMENT over SEARCH if elements are available."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.2,
                max_tokens=300
            )
            
            text = response.choices[0].message.content.strip()
            print(f"[LLM-DECISION] {text[:150]}")
            
            # Parse JSON
            json_match = re.search(r'\{.*\}', text, re.DOTALL)
            if json_match:
                decision = json.loads(json_match.group())
                
                # Safety: if LLM returns SEARCH but search is blocked, override
                if decision.get('action', {}).get('action', '').upper() == 'SEARCH' and search_blocked:
                    if clickable_elements:
                        print("[OVERRIDE] LLM wanted SEARCH but blocked -> Clicking element")
                        decision['action'] = {"action": "CLICK_ELEMENT", "target": "0", "reason": "Search blocked, clicking first element"}
                
                return decision
            
            # Fallback based on page type
            if page_type == "SEARCH_RESULTS" and clickable_elements:
                return {"decision": "continue", "action": {"action": "CLICK_ELEMENT", "target": "3", "reason": "Click result"}, "state_reason": "Fallback"}
            elif page_type == "WEBSITE":
                return {"decision": "continue", "action": {"action": "EXTRACT", "target": "info", "reason": "Extract page info"}, "state_reason": "Fallback"}
            else:
                return {"decision": "continue", "action": {"action": "SEARCH", "target": task, "reason": "Start search"}, "state_reason": "Fallback"}
                
        except Exception as e:
            print(f"[LLM-DECISION] Error: {e}")
            # Smart fallback on error
            if clickable_elements and len(clickable_elements) > 3:
                return {"decision": "continue", "action": {"action": "CLICK_ELEMENT", "target": "3", "reason": "Error fallback"}, "state_reason": str(e)[:50]}
            return {"decision": "continue", "action": {"action": "SEARCH", "target": task, "reason": "Error fallback"}, "state_reason": str(e)[:50]}

    def run_interactive_loop(self, task: str, max_steps: int = 10) -> Dict:
        """
        LLM-DRIVEN State Machine with Memory
        
        Each step:
        1. OBSERVE: Get current browser state
        2. LLM DECISION: LLM uses memory + state + user input to decide next action
        3. EXECUTE: Perform the action
        4. LEARN: Update memory with results
        """
        self.current_task = task
        self.current_step = 0
        self.stop_signal = False
        user_guidance = None  # Carries user input between steps
        
        print("\n" + "="*70)
        print("🧠 LLM-DRIVEN STATE ENGINE WITH MEMORY")
        print("="*70)
        print(f"Task: {task}")
        print(f"Session: {self.memory.session_id}")
        print(f"Memory: {len(self.memory.task_history)} past tasks, {len(self.memory.url_mappings)} learned URLs")
        print("="*70)
        
        # Add to task history
        self.memory.task_history.append({
            'task': task,
            'timestamp': time.time(),
            'status': 'started'
        })
        
        # Initialize state machine
        self.reset()
        self.start()
        
        results = {
            'steps': [],
            'final_observation': None,
            'success': False,
            'memory': None,
            'extracted_info': []
        }
        
        while self.current_step < max_steps and not self.stop_signal:
            self.current_step += 1
            step_result = {'step': self.current_step}
            
            print(f"\n--- STEP {self.current_step}/{max_steps} ---")
            
            # === 1. OBSERVE ENVIRONMENT ===
            self.latest_status = f"Step {self.current_step}: Observing..."
            observation = self._observe_environment()
            step_result['observation'] = {
                'url': observation.url,
                'title': observation.title,
                'state': observation.state.value
            }
            
            print(f"[OBSERVE] URL: {observation.url[:60] if observation.url else 'None'}")
            print(f"[OBSERVE] Title: {observation.title[:40] if observation.title else 'None'}")
            
            self.observed()
            
            # === 2. LLM DECISION (using memory) ===
            self.latest_status = f"Step {self.current_step}: LLM deciding next action..."
            self.planned()  # Transition to planning state
            
            # Ask LLM to decide what to do based on memory + current state + user input
            decision = self._llm_decide_next_state(task, observation, user_guidance)
            
            step_result['llm_decision'] = decision
            print(f"[LLM] Decision: {decision.get('decision')} - {decision.get('state_reason', '')[:50]}")
            
            # === 3. PROCESS LLM DECISION ===
            llm_decision = decision.get('decision', 'continue').lower()
            
            if llm_decision == 'complete':
                # LLM says goal is achieved
                print("[STATE] LLM determined goal is COMPLETE")
                results['success'] = True
                results['final_observation'] = step_result['observation']
                
                # Save any extracted info
                if self.memory.learned_patterns.get('last_extracted'):
                    results['extracted_info'].append(self.memory.learned_patterns['last_extracted'])
                break
            
            elif llm_decision == 'failed':
                print("[STATE] LLM determined task FAILED")
                self.fail()
                break
            
            elif llm_decision == 'back':
                # LLM wants to go back
                print("[STATE] LLM decided to go BACK")
                self.auto_approve()
                obs = self.browser.go_back()
                self.acted()
                self.current_observation = obs
                self.continue_loop()
                
            else:  # 'continue' - perform action
                action = decision.get('action', {})
                if not action:
                    action = {"action": "SEARCH", "target": task, "reason": "No action specified"}
                
                step_result['action'] = action
                print(f"[ACTION] {action.get('action')}: {action.get('target', '')[:40]}")
                
                # Transition to acting state
                self.auto_approve()
                
                # Execute the action
                self.latest_status = f"Step {self.current_step}: Executing {action.get('action')}..."
                success, result_observation = self._execute_action(action)
                step_result['action_success'] = success
                
                self.acted()
                self.current_observation = result_observation
                
                # === 4. GET USER FEEDBACK ===
                # Show result and ask for guidance
                status_msg = f"✅ Executed: {action.get('action')}\n"
                status_msg += f"📍 Now at: {result_observation.title[:50] if result_observation.title else 'Page'}\n"
                status_msg += f"🔗 URL: {result_observation.url[:60] if result_observation.url else 'Unknown'}\n"
                status_msg += f"\n💭 LLM Reasoning: {decision.get('state_reason', 'N/A')[:100]}"
                
                # Ask user what to do next
                user_input = self._wait_for_human_input(
                    f"{status_msg}\n\nWhat should I do next? (type instructions, 'auto' to let LLM decide, or 'stop')"
                )
                
                step_result['user_input'] = user_input
                
                # Process user input
                if user_input:
                    if 'stop' in user_input.lower():
                        self.stop_signal = True
                        break
                    elif user_input.lower() not in ['auto', 'continue', 'ok', 'yes', 'good']:
                        # User gave specific guidance - pass to next LLM decision
                        user_guidance = user_input
                        print(f"[HITL] User guidance received: {user_input[:50]}")
                        
                        # Store in memory for future reference
                        self.memory.human_preferences[task[:30]] = user_input
                    else:
                        user_guidance = None  # Let LLM decide autonomously
                
                # === 5. LEARN ===
                self.learn()
                
                # Calculate reward and learn from experience
                reward = self._calculate_reward(
                    observation, action, result_observation, user_input
                )
                step_result['reward'] = reward
                
                # Update memory with successful/failed paths
                if reward > 0 and result_observation.url:
                    self.memory.successful_paths.append(result_observation.url)
                elif reward < 0 and result_observation.url:
                    self.memory.failed_paths.append(result_observation.url)
                
                self.continue_loop()
            
            results['steps'].append(step_result)
        
        # === FINALIZE ===
        final_obs = self.browser.observe()
        results['final_observation'] = {
            'url': final_obs.url,
            'title': final_obs.title,
            'content': final_obs.visible_text[:500] if final_obs.visible_text else ''
        }
        
        # Update task history
        if self.memory.task_history:
            self.memory.task_history[-1]['status'] = 'completed' if results['success'] else 'incomplete'
            self.memory.task_history[-1]['steps'] = self.current_step
        
        # Include all extracted info
        if self.memory.learned_patterns.get('last_extracted'):
            results['extracted_info'].append(self.memory.learned_patterns['last_extracted'])
        
        # === GENERATE SPOKEN SUMMARY ===
        results['final_result'] = self._generate_spoken_summary(task, final_obs, results['extracted_info'])
        
        results['memory'] = self.get_memory()
        
        # Add action history for UI display
        results['action_history'] = [
            {'action': step.get('action', {}).get('action', 'Unknown'), 
             'target': step.get('action', {}).get('target', ''),
             'success': step.get('action_success', False)}
            for step in results['steps']
        ]
        
        print("\n" + "="*70)
        print(f"🏁 ENGINE COMPLETE - {'✅ SUCCESS' if results['success'] else '⚠️ INCOMPLETE'}")
        print(f"Steps: {self.current_step}")
        print(f"Memory: {len(self.memory.successful_paths)} successes, {len(self.memory.failed_paths)} failures")
        print(f"Final URL: {final_obs.url}")
        print(f"Summary: {results['final_result'][:100]}...")
        print("="*70)
        
        return results

    def continue_from_memory(self, memory_data: Dict, new_task: str = None) -> Dict:
        """
        Continue workflow from saved memory
        Picks up where the previous session left off
        """
        self.set_memory(memory_data)
        
        # Get the last task if no new task provided
        if not new_task and self.memory.task_history:
            last_task = self.memory.task_history[-1]
            if last_task.get('status') != 'completed':
                new_task = last_task.get('task', '')
                print(f"[CONTINUE] Resuming task: {new_task}")
        
        if not new_task:
            return {'success': False, 'error': 'No task to continue'}
        
        return self.run_interactive_loop(new_task)


# Integrate with existing system
class StateMachineAgent(RLStateEngine):
    """Backwards compatible alias"""
    pass


if __name__ == "__main__":
    print("Testing RL State Engine...")
    
    engine = RLStateEngine()
    engine.interactive_mode = False  # Disable for direct testing
    
    result = engine.run_interactive_loop(
        task="Search for Python tutorials",
        max_steps=3
    )
    
    print(f"\nResult: {result['success']}")
    print(f"Steps: {len(result['steps'])}")
