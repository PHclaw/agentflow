"""
AgentFlow 整合 agent-tool-registry 和 agent-memory-store

Phase 3: 工具注册 + 记忆管理
"""
import asyncio
import json
from typing import Any, Callable, Dict, List

from app.core.safe_math import SafeMathError, safe_eval_math

# 未接入真实数据源时统一的错误码。调用方（以及看到工具结果的模型）
# 靠它区分「工具不可用」和「工具执行失败」，不会被当成一条查询结果。
TOOL_NOT_AVAILABLE = "TOOL_NOT_AVAILABLE"


def _unavailable_result(tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
    """构造「工具未接入」的明确失败结果。

    这些内置工具（search / weather / browser）没有配置任何真实数据源。
    早先它们返回 ``f"搜索结果：{query}"`` / ``f"{location} 天气：晴，25°C"``
    这类**编造的字符串**，而模型会把它当成真实证据写进回答，用户无从分辨。
    现在统一返回明确的失败结构，让模型只能如实说明「该工具不可用」。
    """
    return {
        "success": False,
        "error": TOOL_NOT_AVAILABLE,
        "tool": tool_name,
        "arguments": arguments,
        "message": (
            f"{tool_name} 工具尚未接入真实数据源，本次调用没有执行，"
            "也没有产生任何结果数据。请如实告知用户该工具不可用，不要编造结果。"
        ),
    }

# agent-tool-registry 整合
try:
    from agent_tool_registry import Tool, ToolRegistry
    HAS_TOOL_REGISTRY = True
except ImportError:
    HAS_TOOL_REGISTRY = False

# agent-memory-store 整合
try:
    from agent_memory_store import MemoryConfig, MemoryStore
    HAS_MEMORY_STORE = True
except ImportError:
    HAS_MEMORY_STORE = False


class ToolManager:
    """
    整合 agent-tool-registry 的工具管理
    
    支持工具类型：
    - search: 搜索
    - calculator: 计算
    - weather: 天气
    - browser: 浏览器自动化
    - api: API 调用
    - custom: 自定义
    """
    
    def __init__(self):
        if HAS_TOOL_REGISTRY:
            self._registry = ToolRegistry()
        else:
            self._registry = None
        
        self._tools: Dict[str, Callable] = {}
        self._tool_configs: Dict[str, Dict] = {}
        
        self._register_builtin_tools()
    
    def _register_builtin_tools(self):
        """注册内置工具

        search / weather / browser 注册为 ``available=False``：仓库里没有接入
        任何搜索、天气服务，也没有把 browser-use 接进这条链路。它们默认**不出现
        在暴露给模型的 tool schema 里**，即使被直接调用也只会返回明确的
        ``TOOL_NOT_AVAILABLE``，不会给出编造的结果。

        将来接入真实实现时，用 ``set_available(name, True)`` 打开即可。
        """
        # 搜索工具
        self.register(
            name="search",
            handler=self._search_tool,
            description="互联网搜索（尚未接入搜索服务：调用只会返回明确的不可用错误，不会给出搜索结果）",
            parameters={
                "query": {"type": "string", "description": "搜索关键词"}
            },
            available=False,
        )
        
        # 计算工具
        self.register(
            name="calculator",
            handler=self._calculator_tool,
            description="数学计算，支持 + - * / // % ** 与括号；非法表达式返回 0",
            parameters={
                "expression": {"type": "string", "description": "数学表达式"}
            }
        )
        
        # 天气工具
        self.register(
            name="weather",
            handler=self._weather_tool,
            description="查询天气（尚未接入天气服务：调用只会返回明确的不可用错误，不会给出天气数据）",
            parameters={
                "location": {"type": "string", "description": "地点"}
            },
            available=False,
        )
        
        # 浏览器工具
        self.register(
            name="browser",
            handler=self._browser_tool,
            description="浏览器自动化（尚未接入 browser-use：调用只会返回明确的不可用错误，不会执行任何操作）",
            parameters={
                "action": {"type": "string", "description": "操作类型"},
                "url": {"type": "string", "description": "URL"}
            },
            available=False,
        )
    
    def register(
        self,
        name: str,
        handler: Callable,
        description: str = "",
        parameters: Dict = None,
        available: bool = True,
    ):
        """注册工具

        ``available=False`` 表示该工具当前没有真实实现：它不会出现在
        ``get_tool_schemas()`` 里（模型看不到，也就不会调用），
        ``execute()`` 也只会返回明确的不可用错误。
        """
        self._tools[name] = handler
        self._tool_configs[name] = {
            "name": name,
            "description": description,
            "parameters": parameters or {},
            "available": available,
        }
        
        if HAS_TOOL_REGISTRY and self._registry:
            tool = Tool(
                name=name,
                description=description,
                parameters_schema=parameters or {},
                handler=handler
            )
            self._registry.register(tool)

    def set_available(self, name: str, available: bool):
        """切换工具可用状态（接入真实实现后用它把工具重新暴露给模型）"""
        config = self._tool_configs.get(name)
        if config is None:
            raise KeyError(f"Tool not registered: {name}")
        config["available"] = available

    def is_available(self, name: str) -> bool:
        """工具当前是否可用（未注册视为不可用）"""
        config = self._tool_configs.get(name)
        return bool(config and config.get("available", True))
    
    async def execute(
        self,
        tool_name: str,
        **kwargs
    ) -> Dict[str, Any]:
        """执行工具"""
        if tool_name not in self._tools:
            return {"error": f"Tool not found: {tool_name}"}

        # 没有真实实现的工具：直接返回明确失败，不调用占位 handler 造数据
        if not self.is_available(tool_name):
            return _unavailable_result(tool_name, kwargs)
        
        handler = self._tools[tool_name]
        
        try:
            if asyncio.iscoroutinefunction(handler):
                result = await handler(**kwargs)
            else:
                result = handler(**kwargs)
            
            return {"success": True, "result": result}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def get_tool_schemas(self) -> List[Dict]:
        """获取工具 schema（用于 LLM function calling）

        只返回可用的工具：不可用的工具模型看不到，也就不会去调用，
        避免「模型调了一个只会返回错误的工具」浪费一轮对话。
        """
        schemas = []
        
        for name, config in self._tool_configs.items():
            if not config.get("available", True):
                continue

            schemas.append({
                "type": "function",
                "function": {
                    "name": name,
                    "description": config["description"],
                    "parameters": {
                        "type": "object",
                        "properties": config["parameters"],
                        "required": list(config["parameters"].keys())
                    }
                }
            })
        
        return schemas
    
    # 内置工具实现
    async def _search_tool(self, query: str) -> str:
        """搜索工具（未接入真实搜索服务）

        不返回任何「结果」：调用方拿到的是明确的不可用错误。
        """
        return json.dumps(
            _unavailable_result("search", {"query": query}),
            ensure_ascii=False,
        )
    
    def _calculator_tool(self, expression: str) -> float:
        """计算工具。

        **绝对不能直接 eval**：expression 来自 LLM 的 function-calling 参数，
        而 LLM 的输入可能被提示注入污染（聊天内容、检索到的文档、网页）。
        模型只要「以为自己在做数学题」就会调这个工具，比让它主动越权容易得多。
        一条 ``__import__('os').system(...)`` 就是后端进程的任意代码执行。

        这里走 AST 白名单求值，只允许数字与四则/取余/幂运算。
        """
        try:
            return float(safe_eval_math(expression))
        except (SafeMathError, ArithmeticError, TypeError, ValueError):
            # ArithmeticError 兜住 ZeroDivisionError / OverflowError：
            # 任何非法或越界表达式都统一返回 0.0，不让异常穿透到调用方。
            return 0.0
    
    async def _weather_tool(self, location: str) -> str:
        """天气工具（未接入天气服务）

        早先这里返回「晴，25°C」这类编造的天气，模型会当成真实数据写进回答。
        """
        return json.dumps(
            _unavailable_result("weather", {"location": location}),
            ensure_ascii=False,
        )
    
    async def _browser_tool(self, action: str, url: str = None) -> str:
        """浏览器工具（未接入 browser-use）

        这条链路上没有浏览器实例可用，不假装执行了任何操作。
        """
        return json.dumps(
            _unavailable_result("browser", {"action": action, "url": url}),
            ensure_ascii=False,
        )


class MemoryManager:
    """
    整合 agent-memory-store 的记忆管理
    
    支持后端：
    - in_memory: 内存（默认）
    - redis: Redis
    - postgresql: PostgreSQL
    - file: 文件
    """
    
    def __init__(self, backend: str = "in_memory", config: Dict = None):
        self.backend = backend
        self.config = config or {}
        
        if HAS_MEMORY_STORE:
            memory_config = MemoryConfig(
                backend=backend,
                **self.config
            )
            self._store = MemoryStore(memory_config)
        else:
            self._store = None
            self._memories: Dict[str, List[Dict]] = {}
    
    async def save(
        self,
        session_id: str,
        messages: List[Dict],
        metadata: Dict = None
    ):
        """保存记忆"""
        if HAS_MEMORY_STORE and self._store:
            await self._store.save(
                session_id=session_id,
                messages=messages,
                metadata=metadata
            )
        else:
            self._memories[session_id] = {
                "messages": messages,
                "metadata": metadata or {}
            }
    
    async def load(
        self,
        session_id: str,
        limit: int = None
    ) -> List[Dict]:
        """加载记忆"""
        if HAS_MEMORY_STORE and self._store:
            return await self._store.load(session_id, limit=limit)
        else:
            data = self._memories.get(session_id, {})
            messages = data.get("messages", [])
            return messages[-limit:] if limit else messages
    
    async def clear(self, session_id: str):
        """清空记忆"""
        if HAS_MEMORY_STORE and self._store:
            await self._store.clear(session_id)
        else:
            self._memories.pop(session_id, None)
    
    async def search(
        self,
        query: str,
        session_id: str = None,
        limit: int = 5
    ) -> List[Dict]:
        """搜索记忆（语义搜索）"""
        if HAS_MEMORY_STORE and self._store:
            return await self._store.search(
                query=query,
                session_id=session_id,
                limit=limit
            )
        else:
            # 简单关键词搜索
            results = []
            messages = await self.load(session_id) if session_id else []
            
            for msg in messages:
                if query.lower() in msg.get("content", "").lower():
                    results.append(msg)
            
            return results[:limit]
    
    async def summarize(
        self,
        session_id: str,
        max_tokens: int = 500
    ) -> str:
        """总结记忆"""
        messages = await self.load(session_id)
        
        if not messages:
            return ""
        
        # 简单总结（实际应调用 LLM）
        user_msgs = [m for m in messages if m["role"] == "user"]
        assistant_msgs = [m for m in messages if m["role"] == "assistant"]
        
        return f"对话历史：{len(user_msgs)} 个问题，{len(assistant_msgs)} 个回答"


class ConversationMemory:
    """
    对话记忆管理器
    
    整合到 AgentRuntime 中使用
    """
    
    def __init__(
        self,
        session_id: str,
        memory_manager: MemoryManager,
        max_history: int = 20
    ):
        self.session_id = session_id
        self.memory_manager = memory_manager
        self.max_history = max_history
    
    async def add_message(self, role: str, content: str):
        """添加消息"""
        messages = await self.memory_manager.load(self.session_id)
        messages.append({"role": role, "content": content})
        
        # 截断历史
        if len(messages) > self.max_history:
            messages = messages[-self.max_history:]
        
        await self.memory_manager.save(self.session_id, messages)
    
    async def get_history(self) -> List[Dict]:
        """获取历史"""
        return await self.memory_manager.load(self.session_id)
    
    async def get_context_window(
        self,
        max_tokens: int = 4000
    ) -> List[Dict]:
        """
        获取上下文窗口
        
        根据 token 限制返回合适的消息数量
        """
        messages = await self.get_history()
        
        # 简单估算：每条消息约 100 tokens
        max_messages = max_tokens // 100
        
        return messages[-max_messages:]


# 全局实例
tool_manager = ToolManager()
