# -*- coding: utf-8 -*-
"""
Tool Registry - Real Tools for Agentic Executor
Free tools: Web search, Wikipedia, Calculator, Browser automation, etc.
"""

from typing import Dict, Any, Optional, List
import json
import sys

# Safe print function for Windows CMD/PowerShell
def safe_print(text: str):
    """Print text safely, handling Unicode errors on Windows"""
    try:
        print(text)
    except UnicodeEncodeError:
        # Fallback to ASCII-only output
        print(text.encode('ascii', errors='replace').decode('ascii'))


class Tool:
    """Base class for all tools"""
    
    def __init__(self, name: str, description: str):
        self.name = name
        self.description = description
    
    async def execute(self, **kwargs) -> Dict[str, Any]:
        """Execute the tool"""
        raise NotImplementedError


class WebSearchTool(Tool):
    """Search the web using DuckDuckGo (free, no API key needed)"""
    
    def __init__(self):
        super().__init__(
            name="web_search",
            description="Search the web for current information"
        )
    
    async def execute(self, query: str) -> Dict[str, Any]:
        """
        Search web using DuckDuckGo
        
        Args:
            query: Search query
            
        Returns:
            Dictionary with search results
        """
        try:
            from duckduckgo_search import DDGS
            
            safe_print(f"[SEARCH] Query: {query}")
            
            with DDGS() as ddgs:
                results = list(ddgs.text(query, max_results=5))
            
            if results:
                formatted = "\n\n".join([
                    f"**{r['title']}**\n{r['body']}\nSource: {r['href']}"
                    for r in results[:3]
                ])
                
                return {
                    "success": True,
                    "tool": self.name,
                    "output": formatted,
                    "raw_results": results
                }
            else:
                return {
                    "success": False,
                    "tool": self.name,
                    "output": "No results found",
                    "error": "No results"
                }
                
        except ImportError:
            return {
                "success": False,
                "tool": self.name,
                "output": "Web search not available. Install: pip install duckduckgo-search",
                "error": "Module not installed"
            }
        except Exception as e:
            return {
                "success": False,
                "tool": self.name,
                "output": f"Search failed: {str(e)}",
                "error": str(e)
            }


class WikipediaTool(Tool):
    """Get information from Wikipedia (free)"""
    
    def __init__(self):
        super().__init__(
            name="wikipedia",
            description="Get detailed information from Wikipedia"
        )
    
    async def execute(self, query: str, sentences: int = 3) -> Dict[str, Any]:
        """
        Search Wikipedia
        
        Args:
            query: Topic to search
            sentences: Number of sentences to return
            
        Returns:
            Dictionary with Wikipedia summary
        """
        try:
            import wikipedia
            
            safe_print(f"[WIKI] Query: {query}")
            
            summary = wikipedia.summary(query, sentences=sentences)
            page = wikipedia.page(query)
            
            return {
                "success": True,
                "tool": self.name,
                "output": f"{summary}\n\nURL: {page.url}",
                "url": page.url
            }
            
        except ImportError:
            return {
                "success": False,
                "tool": self.name,
                "output": "Wikipedia not available. Install: pip install wikipedia",
                "error": "Module not installed"
            }
        except wikipedia.exceptions.DisambiguationError as e:
            # Multiple options
            options = e.options[:5]
            return {
                "success": False,
                "tool": self.name,
                "output": f"Multiple options found: {', '.join(options)}. Please be more specific.",
                "error": "Disambiguation"
            }
        except wikipedia.exceptions.PageError:
            return {
                "success": False,
                "tool": self.name,
                "output": f"No Wikipedia page found for: {query}",
                "error": "Page not found"
            }
        except Exception as e:
            return {
                "success": False,
                "tool": self.name,
                "output": f"Wikipedia search failed: {str(e)}",
                "error": str(e)
            }


class CalculatorTool(Tool):
    """Calculate mathematical expressions (free, built-in)"""
    
    def __init__(self):
        super().__init__(
            name="calculator",
            description="Perform mathematical calculations"
        )
    
    async def execute(self, expression: str) -> Dict[str, Any]:
        """
        Evaluate mathematical expression
        
        Args:
            expression: Math expression to evaluate
            
        Returns:
            Dictionary with calculation result
        """
        try:
            safe_print(f"[CALC] Expression: {expression}")
            
            # Safe evaluation (only math operations)
            import ast
            import operator
            
            # Allowed operations
            operators = {
                ast.Add: operator.add,
                ast.Sub: operator.sub,
                ast.Mult: operator.mul,
                ast.Div: operator.truediv,
                ast.Pow: operator.pow,
                ast.USub: operator.neg,
            }
            
            def eval_expr(node):
                if isinstance(node, ast.Num):
                    return node.n
                elif isinstance(node, ast.BinOp):
                    return operators[type(node.op)](
                        eval_expr(node.left),
                        eval_expr(node.right)
                    )
                elif isinstance(node, ast.UnaryOp):
                    return operators[type(node.op)](eval_expr(node.operand))
                else:
                    raise ValueError(f"Unsupported operation: {type(node)}")
            
            result = eval_expr(ast.parse(expression, mode='eval').body)
            
            return {
                "success": True,
                "tool": self.name,
                "output": f"{expression} = {result}",
                "result": result
            }
            
        except Exception as e:
            return {
                "success": False,
                "tool": self.name,
                "output": f"Calculation error: {str(e)}",
                "error": str(e)
            }


class BrowserControlTool(Tool):
    """Advanced browser automation with Selenium - Full Control"""
    
    def __init__(self):
        super().__init__(
            name="browser_control",
            description="Control browser: navigate, click, type, extract data"
        )
        self.driver = None
    
    async def execute(
        self,
        action: str,
        url: Optional[str] = None,
        selector: Optional[str] = None,
        text: Optional[str] = None,
        wait_seconds: int = 2
    ) -> Dict[str, Any]:
        """
        Perform browser control actions
        
        Args:
            action: "open", "click", "type", "get_text", "screenshot", "close"
            url: URL to navigate to
            selector: CSS selector or XPath
            text: Text to type
            wait_seconds: Wait time after action
            
        Returns:
            Dictionary with action result
        """
        try:
            from selenium import webdriver
            from selenium.webdriver.common.by import By
            from selenium.webdriver.support.ui import WebDriverWait
            from selenium.webdriver.support import expected_conditions as EC
            from selenium.webdriver.chrome.options import Options
            import time
            
            safe_print(f"[BROWSER] Action: {action}")
            
            # Initialize driver if needed
            if action == "open" or (self.driver is None and action != "close"):
                chrome_options = Options()
                chrome_options.add_argument("--headless")  # Run in background
                chrome_options.add_argument("--no-sandbox")
                chrome_options.add_argument("--disable-dev-shm-usage")
                
                self.driver = webdriver.Chrome(options=chrome_options)
                safe_print("[OK] Browser started")
            
            # Perform action
            if action == "open":
                self.driver.get(url)
                time.sleep(wait_seconds)
                title = self.driver.title
                
                return {
                    "success": True,
                    "tool": self.name,
                    "output": f"Opened: {url}\nTitle: {title}",
                    "title": title,
                    "url": url
                }
            
            elif action == "click":
                element = WebDriverWait(self.driver, 10).until(
                    EC.element_to_be_clickable((By.CSS_SELECTOR, selector))
                )
                element.click()
                time.sleep(wait_seconds)
                
                return {
                    "success": True,
                    "tool": self.name,
                    "output": f"Clicked element: {selector}"
                }
            
            elif action == "type":
                element = WebDriverWait(self.driver, 10).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, selector))
                )
                element.clear()
                element.send_keys(text)
                time.sleep(wait_seconds)
                
                return {
                    "success": True,
                    "tool": self.name,
                    "output": f"Typed '{text}' into {selector}"
                }
            
            elif action == "get_text":
                if selector:
                    element = self.driver.find_element(By.CSS_SELECTOR, selector)
                    text_content = element.text
                else:
                    text_content = self.driver.find_element(By.TAG_NAME, "body").text
                
                return {
                    "success": True,
                    "tool": self.name,
                    "output": f"Extracted text:\n{text_content[:500]}...",
                    "full_text": text_content
                }
            
            elif action == "screenshot":
                screenshot_path = f"/tmp/screenshot_{int(time.time())}.png"
                self.driver.save_screenshot(screenshot_path)
                
                return {
                    "success": True,
                    "tool": self.name,
                    "output": f"Screenshot saved: {screenshot_path}",
                    "path": screenshot_path
                }
            
            elif action == "close":
                if self.driver:
                    self.driver.quit()
                    self.driver = None
                
                return {
                    "success": True,
                    "tool": self.name,
                    "output": "Browser closed"
                }
            
            else:
                return {
                    "success": False,
                    "tool": self.name,
                    "output": f"Unknown action: {action}",
                    "error": "Invalid action"
                }
                
        except ImportError:
            return {
                "success": False,
                "tool": self.name,
                "output": "Selenium not available. Install: pip install selenium",
                "error": "Module not installed"
            }
        except Exception as e:
            if self.driver:
                self.driver.quit()
                self.driver = None
            
            return {
                "success": False,
                "tool": self.name,
                "output": f"Browser control failed: {str(e)}",
                "error": str(e)
            }


class WeatherTool(Tool):
    """Get weather information (free API)"""
    
    def __init__(self):
        super().__init__(
            name="weather",
            description="Get current weather information"
        )
    
    async def execute(self, location: str) -> Dict[str, Any]:
        """
        Get weather for location
        
        Args:
            location: City name
            
        Returns:
            Dictionary with weather info
        """
        try:
            import requests
            
            safe_print(f"[WEATHER] Location: {location}")
            
            # Using wttr.in (free, no API key)
            url = f"https://wttr.in/{location}?format=j1"
            response = requests.get(url, timeout=5)
            
            if response.status_code == 200:
                data = response.json()
                current = data['current_condition'][0]
                
                output = f"""Weather in {location}:
Temperature: {current['temp_C']}°C ({current['temp_F']}°F)
Condition: {current['weatherDesc'][0]['value']}
Humidity: {current['humidity']}%
Wind: {current['windspeedKmph']} km/h"""
                
                return {
                    "success": True,
                    "tool": self.name,
                    "output": output,
                    "data": current
                }
            else:
                return {
                    "success": False,
                    "tool": self.name,
                    "output": f"Could not get weather for {location}",
                    "error": "API error"
                }
                
        except ImportError:
            return {
                "success": False,
                "tool": self.name,
                "output": "Weather tool not available. Install: pip install requests",
                "error": "Module not installed"
            }
        except Exception as e:
            return {
                "success": False,
                "tool": self.name,
                "output": f"Weather lookup failed: {str(e)}",
                "error": str(e)
            }


class EligibilityEngineTool(Tool):
    """Check eligibility against criteria"""
    
    def __init__(self):
        super().__init__(
            name="eligibility_engine",
            description="Check if user meets eligibility criteria"
        )
        # Sample eligibility rules
        self.criteria_db = {
            "age_based": lambda age: int(age) >= 18,
            "income_based": lambda income: float(income) < 50000,
            "student": lambda status: status.lower() == "yes",
            "employed": lambda status: status.lower() == "yes"
        }
    
    async def execute(
        self,
        criteria_type: str,
        user_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Check eligibility
        
        Args:
            criteria_type: Type of criteria to check
            user_data: User information
            
        Returns:
            Eligibility result
        """
        try:
            safe_print(f"[ELIGIBILITY] Checking {criteria_type}")
            
            # Parse criteria from type
            checks = []
            results = {}
            
            if criteria_type == "student_scheme":
                checks = [
                    ("student", user_data.get("is_student", "no")),
                    ("age_based", user_data.get("age", 0))
               ]
            elif criteria_type == "income_scheme":
                checks = [
                    ("income_based", user_data.get("income", 0)),
                    ("age_based", user_data.get("age", 0))
                ]
            elif "custom" in criteria_type:
                # Custom criteria
                checks = [(k, v) for k, v in user_data.items()]
            
            # Check each criterion
            for criterion, value in checks:
                if criterion in self.criteria_db:
                    results[criterion] = self.criteria_db[criterion](value)
                else:
                    results[criterion] = True  # Default pass
            
            eligible = all(results.values())
            
            output = f"""Eligibility Check Result:
Criteria: {criteria_type}
Status: {"ELIGIBLE" if eligible else "NOT ELIGIBLE"}

Details:
{chr(10).join([f"- {k}: {'Pass' if v else 'Fail'}" for k, v in results.items()])}"""
            
            return {
                "success": True,
                "tool": self.name,
                "output": output,
                "eligible": eligible,
                "details": results
            }
            
        except Exception as e:
            return {
                "success": False,
                "tool": self.name,
                "output": f"Eligibility check failed: {str(e)}",
                "error": str(e)
            }


class MockAPITool(Tool):
    """Simulate API responses for testing"""
    
    def __init__(self):
        super().__init__(
            name="mock_api",
            description="Simulate API calls and return mock data"
        )
        # Mock data store
        self.mock_responses = {
            "user_profile": {
                "id": 12345,
                "name": "John Doe",
                "email": "john@example.com",
                "age": 25,
                "location": "Mumbai"
            },
            "schemes_list": [
                {"id": 1, "name": "Student Scholarship", "amount": 50000},
                {"id": 2, "name": "Housing Scheme", "amount": 100000},
                {"id": 3, "name": "Employment Program", "amount": 25000}
            ],
            "weather_data": {
                "temp": 28,
                "condition": "Sunny",
                "humidity": 65
            }
        }
    
    async def execute(
        self,
        endpoint: str,
        params: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """
        Simulate API call
        
        Args:
            endpoint: API endpoint name
            params: Request parameters
            
        Returns:
            Mock API response
        """
        try:
            safe_print(f"[API] Endpoint: {endpoint}")
            
            if endpoint in self.mock_responses:
                data = self.mock_responses[endpoint]
                output = f"""Mock API Response:
Endpoint: {endpoint}
Status: 200 OK

Data:
{json.dumps(data, indent=2)}"""
                
                return {
                    "success": True,
                    "tool": self.name,
                    "output": output,
                    "data": data,
                    "status_code": 200
                }
            else:
                return {
                    "success": False,
                    "tool": self.name,
                    "output": f"Mock endpoint '{endpoint}' not found",
                    "error": "Endpoint not found",
                    "status_code": 404
                }
                
        except Exception as e:
            return {
                "success": False,
                "tool": self.name,
                "output": f"Mock API call failed: {str(e)}",
                "error": str(e)
            }


class RetrievalTool(Tool):
    """Retrieve information from a knowledge base"""
    
    def __init__(self):
        super().__init__(
            name="retrieval_system",
            description="Search and retrieve from knowledge base"
        )
        # Dynamic knowledge base (list of chunks)
        self.knowledge_base = []
        self.stop_words = {
            "a", "an", "the", "and", "or", "but", "if", "then", "else", "when", 
            "at", "by", "from", "for", "with", "in", "on", "to", "is", "are", 
            "was", "were", "be", "been", "being", "have", "has", "had", "do", 
            "does", "did", "can", "will", "should", "would", "what", "which",
            "who", "whom", "this", "that", "these", "those", "it", "its", 
            "their", "there", "where", "how", "it's", "i", "you", "he", "she",
            "we", "they", "me", "him", "her", "us", "them", "my", "your",
            "his", "hers", "ours", "yours", "theirs", "some", "any", "all"
        }
    
    def add_item(self, content: str, title: Optional[str] = None):
        """Add item to knowledge base with automatic chunking"""
        doc_title = title or f"Document {len(self.knowledge_base)//5 + 1}"
        
        # Chunking: 500 chars with 100 char overlap
        chunk_size = 500
        overlap = 100
        
        if len(content) <= chunk_size:
            self.knowledge_base.append({
                "title": doc_title,
                "content": content
            })
        else:
            # Simple chunking
            start = 0
            while start < len(content):
                end = start + chunk_size
                chunk = content[start:end]
                self.knowledge_base.append({
                    "title": doc_title,
                    "content": chunk
                })
                start += (chunk_size - overlap)

    def clear_knowledge_base(self):
        """Clear the knowledge base"""
        self.knowledge_base = []
    
    async def execute(
        self,
        query: str,
        max_results: int = 3
    ) -> Dict[str, Any]:
        """
        Retrieve from knowledge base
        
        Args:
            query: Search query
            max_results: Maximum results to return
            
        Returns:
            Retrieved information
        """
        try:
            safe_print(f"[RETRIEVAL] Query: {query}")
            
            # Clean query: lower case and remove stop words
            import re
            query_clean = re.sub(r'[^\w\s]', '', query.lower())
            query_words = [w for w in query_clean.split() if w not in self.stop_words and len(w) > 1]
            
            if not query_words:
                # If everything was a stop word, use the whole query (minus punctuation)
                query_words = query_clean.split()
            
            matches = []
            
            for item in self.knowledge_base:
                content_lower = item["content"].lower()
                title_lower = item["title"].lower()
                
                # Calculate match score
                score = 0
                for word in query_words:
                    if word in content_lower:
                        score += 1
                    if word in title_lower:
                        score += 2 # Title matches weigh more
                
                if score > 0:
                    matches.append({
                        "topic": item["title"],
                        "content": item["content"],
                        "relevance": score / (len(query_words) or 1)
                    })
            
            # Sort by relevance
            matches = sorted(matches, key=lambda x: x["relevance"], reverse=True)
            
            matches = matches[:max_results]
            
            if matches:
                output = f"""Knowledge Base Retrieval:
Query: {query}
Found: {len(matches)} result(s)

Results:
{chr(10).join([f"- {m['topic']}: {m['content'][:100]}..." for m in matches])}"""
                
                return {
                    "success": True,
                    "tool": self.name,
                    "output": output,
                    "results": matches
                }
            else:
                return {
                    "success": False,
                    "tool": self.name,
                    "output": f"No information found for: {query}",
                    "error": "No results"
                }
                
        except Exception as e:
            return {
                "success": False,
                "tool": self.name,
                "output": f"Retrieval failed: {str(e)}",
                "error": str(e)
            }


class ToolRegistry:
    """Registry of all available tools"""
    
    def __init__(self):
        self.tools: Dict[str, Tool] = {}
        self._register_default_tools()
    
    def _register_default_tools(self):
        """Register all default free tools"""
        tools = [
            WebSearchTool(),
            WikipediaTool(),
            CalculatorTool(),
            BrowserControlTool(),  # Updated to BrowserControlTool
            WeatherTool(),
            EligibilityEngineTool(),
            MockAPITool(),
            RetrievalTool()
        ]
        
        for tool in tools:
            self.register_tool(tool)
        
        safe_print(f"[OK] Tool Registry initialized with {len(self.tools)} tools")
    
    def register_tool(self, tool: Tool):
        """Register a new tool"""
        self.tools[tool.name] = tool
        safe_print(f"  [+] Registered tool: {tool.name}")
    
    def get_tool(self, name: str) -> Optional[Tool]:
        """Get tool by name"""
        return self.tools.get(name)
    
    def list_tools(self) -> List[Dict[str, str]]:
        """List all available tools"""
        return [
            {"name": tool.name, "description": tool.description}
            for tool in self.tools.values()
        ]
    
    async def execute_tool(
        self,
        tool_name: str,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Execute a tool by name
        
        Args:
            tool_name: Name of tool to execute
            **kwargs: Tool-specific arguments
            
        Returns:
            Tool execution result
        """
        tool = self.get_tool(tool_name)
        
        if not tool:
            return {
                "success": False,
                "tool": tool_name,
                "output": f"Tool '{tool_name}' not found",
                "error": "Tool not found"
            }
        
        return await tool.execute(**kwargs)


# Global registry instance
_tool_registry = None


def get_tool_registry() -> ToolRegistry:
    """Get or create tool registry instance"""
    global _tool_registry
    if _tool_registry is None:
        _tool_registry = ToolRegistry()
    return _tool_registry
