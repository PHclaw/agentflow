"""内置工具「未接入」行为的回归测试（#36）。

背景：``tools_memory.ToolManager`` 里的 search / weather / browser 曾经是占位
实现，但把**编造的结果**当真实返回：

    return f"搜索结果：{query}"
    return f"{location} 天气：晴，25°C"
    return f"浏览器操作：{action} {url or ''}"

这些工具通过 function-calling 暴露给模型，模型很容易把「晴，25°C」当成真实
证据写进回答。现在它们默认不出现在 tool schema 里，直接调用也只返回明确的
``TOOL_NOT_AVAILABLE``，任何一条路径都不会产出看起来像结果的字符串。
"""
import json

import pytest

from app.integrations.tools_memory import (
    TOOL_NOT_AVAILABLE,
    ToolManager,
    tool_manager,
)

UNAVAILABLE_CALLS = [
    ("search", {"query": "ai agent"}),
    ("weather", {"location": "北京"}),
    ("browser", {"action": "open", "url": "https://example.com"}),
]

# 这些字符串曾经就是「假结果」，任何一条再次出现都说明回退了
FABRICATED_MARKERS = ("搜索结果：", "25°C", "晴，", "浏览器操作：")


class TestSchemaHidesUnavailableTools:
    """模型看不到没有真实实现的工具，也就不会去调用。"""

    def test_default_schema_only_exposes_calculator(self):
        names = {s["function"]["name"] for s in tool_manager.get_tool_schemas()}
        assert "calculator" in names
        for name in ("search", "weather", "browser"):
            assert name not in names

    def test_schema_marks_unavailable_tools(self):
        assert tool_manager.is_available("calculator") is True
        for name in ("search", "weather", "browser"):
            assert tool_manager.is_available(name) is False

    def test_set_available_toggles_schema(self):
        manager = ToolManager()
        before = {s["function"]["name"] for s in manager.get_tool_schemas()}
        assert "search" not in before

        manager.set_available("search", True)
        after = {s["function"]["name"] for s in manager.get_tool_schemas()}
        assert "search" in after

        manager.set_available("search", False)
        again = {s["function"]["name"] for s in manager.get_tool_schemas()}
        assert "search" not in again

    def test_set_available_rejects_unknown_tool(self):
        manager = ToolManager()
        with pytest.raises(KeyError):
            manager.set_available("no-such-tool", True)

    def test_descriptions_are_honest(self):
        """描述必须写清「尚未接入」，不能让模型以为能拿到数据。"""
        for name in ("search", "weather", "browser"):
            desc = tool_manager._tool_configs[name]["description"]
            assert "尚未接入" in desc


class TestExecuteReportsUnavailable:
    """直接执行（function-calling 之外也可能被调用）同样不能造数据。"""

    @pytest.mark.parametrize("name,arguments", UNAVAILABLE_CALLS)
    async def test_execute_returns_explicit_failure(self, name, arguments):
        result = await ToolManager().execute(tool_name=name, **arguments)

        assert result["success"] is False
        assert result["error"] == TOOL_NOT_AVAILABLE
        assert result["tool"] == name
        assert name in result["message"]
        # 契约：失败时没有任何 result 字段，不存在「空结果被当成结果」
        assert "result" not in result

    @pytest.mark.parametrize("name,arguments", UNAVAILABLE_CALLS)
    async def test_execute_never_returns_fabricated_text(self, name, arguments):
        result = await ToolManager().execute(tool_name=name, **arguments)
        dumped = json.dumps(result, ensure_ascii=False)
        for marker in FABRICATED_MARKERS:
            assert marker not in dumped

    @pytest.mark.parametrize("name,arguments", UNAVAILABLE_CALLS)
    async def test_handlers_never_fabricate(self, name, arguments):
        """即使有人绕过 execute() 直接调 handler，也拿不到假结果。"""
        manager = ToolManager()
        handler = getattr(manager, f"_{name}_tool")
        payload = json.loads(await handler(**arguments))

        assert payload["error"] == TOOL_NOT_AVAILABLE
        for marker in FABRICATED_MARKERS:
            assert marker not in json.dumps(payload, ensure_ascii=False)


class TestEnabledToolsStillRun:
    """可用性开关不能误伤正常工具。"""

    async def test_registered_tool_runs_normally(self):
        manager = ToolManager()
        manager.register(name="echo", handler=lambda text: text, description="echo")

        assert await manager.execute(tool_name="echo", text="hi") == {
            "success": True,
            "result": "hi",
        }

    async def test_calculator_ast_whitelist_unaffected(self):
        # #36 的改动不能动摇 safe_math 的契约（见 test_safe_math.py）
        assert await tool_manager.execute(
            tool_name="calculator", expression="2+2"
        ) == {"success": True, "result": 4.0}

        injected = await tool_manager.execute(
            tool_name="calculator", expression="__import__('os').getcwd()"
        )
        assert injected["success"] is True
        assert injected["result"] == 0.0

    async def test_unknown_tool_still_reports_not_found(self):
        result = await ToolManager().execute(tool_name="nope")
        assert "error" in result
        assert "Tool not found" in result["error"]
