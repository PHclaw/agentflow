from unittest.mock import Mock

import pytest


@pytest.mark.asyncio
async def test_rerank_preserves_chunks_and_reports_fallback(async_client, auth_headers, monkeypatch):
    from app.api import knowledge

    model = Mock(spec=["score"])
    model.score.return_value = [-1.4, 2.5]
    monkeypatch.setattr(knowledge, "_get_reranker", lambda: model)
    candidates = [
        {"content": "同名文档", "chunk_id": "7:0", "score": 0.8},
        {"content": "实际答案", "chunk_id": "7:1", "score": 0.6},
    ]
    body = {"query": "问题", "results": candidates, "top_n": 1}
    url = "/api/v1/knowledge/rerank"
    result = await async_client.post(url, json=body, headers=auth_headers)
    assert result.json()["results"] == [{**candidates[1], "rerank_score": 2.5}]
    model.score.assert_called_once_with([("问题", "同名文档"), ("问题", "实际答案")])

    model.score.side_effect = RuntimeError("model unavailable")
    fallback = await async_client.post(url, json=body, headers=auth_headers)
    assert fallback.json()["fallback"] is True
    assert fallback.json()["results"] == candidates[:1]
