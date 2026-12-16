"""从对话 SSE 流里拼出正文，供 backend/_check_*.py 这些冒烟脚本共用。

当前的事件格式（以 app/api/chat.py 和 app/api/groups.py 为准）：

- 单聊 `POST /api/v1/chat/{agent_id}`：
  `session`，然后若干 `chunk`（正文在 `content`），最后 `done`（`content` 是完整回复）。
- 群聊：若干 `agent_chunk`（正文在 `text`），每个 agent 一条 `agent_done`（`content`），最后 `done`。
- 出错时是 `error`（说明在 `error`）。

旧脚本只认 `content` / `delta`，这两个事件名已经不存在了，所以总是拼出空正文。
"""
import json


def sse_events(raw):
    """逐个返回 `data: ` 行里的 JSON 对象，跳过不是 JSON 的行。"""
    for line in raw.splitlines():
        if not line.startswith('data: '):
            continue
        try:
            event = json.loads(line[6:])
        except ValueError:
            continue
        if isinstance(event, dict):
            yield event


def sse_text(raw):
    """拼出回复正文：优先用流式片段；一个片段都没有时，退回 done / agent_done 里的完整内容。"""
    pieces = []
    finals = []
    for event in sse_events(raw):
        kind = event.get('type')
        if kind == 'chunk':
            pieces.append(event.get('content') or '')
        elif kind == 'agent_chunk':
            pieces.append(event.get('text') or '')
        elif kind in ('done', 'agent_done') and event.get('content'):
            finals.append(event['content'])
    return ''.join(pieces) or ''.join(finals)


def sse_errors(raw):
    """流里所有 error 事件的说明。"""
    return [str(e.get('error') or '') for e in sse_events(raw) if e.get('type') == 'error']
