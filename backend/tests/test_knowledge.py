"""
测试 knowledge API
"""
import asyncio

import pytest
from httpx import AsyncClient

from app.api.knowledge import extract_text
from app.models.agent import KnowledgeBase


def test_extract_text_is_sync_for_threadpool_offload():
    """PDF/Word 解析必须能被 run_in_threadpool 挪出事件循环。"""
    assert not asyncio.iscoroutinefunction(extract_text)
    assert extract_text(b"hello", "txt", "a.txt") == "hello"


class TestKnowledgeAPI:
    """Knowledge API 测试"""
    
    @pytest.mark.asyncio
    async def test_list_knowledge_bases_empty(
        self,
        async_client: AsyncClient,
        auth_headers: dict,
    ):
        """测试空列表"""
        response = await async_client.get(
            "/api/v1/knowledge",
            headers=auth_headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, dict)
        assert "knowledge_bases" in data
        assert isinstance(data["knowledge_bases"], list)
    
    @pytest.mark.asyncio
    async def test_empty_knowledge_base_is_not_marked_indexing(
        self,
        async_client: AsyncClient,
        auth_headers: dict,
        test_knowledge_base: KnowledgeBase,
    ):
        """空知识库不应永远停留在「索引中」状态"""
        response = await async_client.get("/api/v1/knowledge", headers=auth_headers)

        assert response.status_code == 200
        kb = next(
            item
            for item in response.json()["knowledge_bases"]
            if item["id"] == test_knowledge_base.id
        )
        assert kb["document_count"] == 0
        assert kb["status"] == "empty"

    @pytest.mark.asyncio
    async def test_list_knowledge_bases_uses_constant_queries(
        self,
        async_db,
        test_user,
        test_knowledge_base: KnowledgeBase,
        monkeypatch,
    ):
        """多个知识库的文档/分块统计必须一次聚合完成，不再 N+1。"""
        from app.api.knowledge import list_knowledge_bases
        from app.models.document import Document

        for kb_id in ("test-kb-002", "test-kb-003"):
            async_db.add(
                KnowledgeBase(
                    id=kb_id,
                    agent_id="test-agent-001",
                    user_id=test_user.external_id,
                    name=kb_id,
                )
            )
        await async_db.flush()
        async_db.add_all(
            [
                Document(
                    kb_id=test_knowledge_base.id,
                    filename="a.txt",
                    file_type="txt",
                    chunk_count=2,
                    status="done",
                ),
                Document(
                    kb_id="test-kb-002",
                    filename="b.txt",
                    file_type="txt",
                    chunk_count=3,
                    status="done",
                ),
                Document(
                    kb_id="test-kb-002",
                    filename="c.txt",
                    file_type="txt",
                    chunk_count=4,
                    status="done",
                ),
            ]
        )
        await async_db.commit()

        calls = []
        real_execute = async_db.execute

        async def counting_execute(stmt, *args, **kwargs):
            calls.append(stmt)
            return await real_execute(stmt, *args, **kwargs)

        monkeypatch.setattr(async_db, "execute", counting_execute)

        result = await list_knowledge_bases(db=async_db, user_id=test_user.external_id)

        # 一条查知识库，一条聚合统计，与知识库数量无关
        assert len(calls) == 2
        by_id = {item["id"]: item for item in result["knowledge_bases"]}
        assert by_id["test-kb-001"]["document_count"] == 1
        assert by_id["test-kb-001"]["chunk_count"] == 2
        assert by_id["test-kb-001"]["status"] == "ready"
        assert by_id["test-kb-002"]["document_count"] == 2
        assert by_id["test-kb-002"]["chunk_count"] == 7
        assert by_id["test-kb-003"]["document_count"] == 0
        assert by_id["test-kb-003"]["status"] == "empty"

    @pytest.mark.asyncio
    async def test_create_knowledge_base(
        self,
        async_client: AsyncClient,
        auth_headers: dict,
    ):
        """测试创建知识库"""
        response = await async_client.post(
            "/api/v1/knowledge",
            headers=auth_headers,
            json={
                "name": "Test KB",
                "description": "A test knowledge base",
            },
        )
        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "Test KB"
        assert "id" in data
    
    @pytest.mark.asyncio
    async def test_get_knowledge_base(
        self,
        async_client: AsyncClient,
        auth_headers: dict,
        test_knowledge_base: KnowledgeBase,
    ):
        """测试获取知识库"""
        response = await async_client.get(
            f"/api/v1/knowledge/{test_knowledge_base.id}",
            headers=auth_headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == test_knowledge_base.id
        assert data["name"] == test_knowledge_base.name
    
    @pytest.mark.asyncio
    async def test_delete_knowledge_base(
        self,
        async_client: AsyncClient,
        auth_headers: dict,
        test_knowledge_base: KnowledgeBase,
    ):
        """测试删除知识库"""
        response = await async_client.delete(
            f"/api/v1/knowledge/{test_knowledge_base.id}",
            headers=auth_headers,
        )
        assert response.status_code == 200
        
        # 验证已删除
        response = await async_client.get(
            f"/api/v1/knowledge/{test_knowledge_base.id}",
            headers=auth_headers,
        )
        assert response.status_code == 404
    
    @pytest.mark.asyncio
    async def test_search_knowledge(
        self,
        async_client: AsyncClient,
        auth_headers: dict,
    ):
        """测试知识库搜索"""
        response = await async_client.post(
            "/api/v1/knowledge/search",
            headers=auth_headers,
            json={
                "query": "test query",
                "top_k": 5,
            },
        )
        assert response.status_code == 200
        data = response.json()
        assert "results" in data
        assert "query" in data
    
    @pytest.mark.asyncio
    async def test_knowledge_base_is_scoped_to_owner(
        self,
        async_client: AsyncClient,
        auth_headers: dict,
        test_knowledge_base: KnowledgeBase,
    ):
        """别人的知识库既看不到也删不掉"""
        # 另造一个账号，用它的令牌访问
        other = await async_client.post(
            "/api/v1/auth/register",
            json={"email": "kb-other@test.com", "password": "Other@12345"},
        )
        assert other.status_code in (200, 201), other.text
        other_headers = {"Authorization": f"Bearer {other.json()['token']}"}

        listing = await async_client.get("/api/v1/knowledge", headers=other_headers)
        assert all(
            item["id"] != test_knowledge_base.id for item in listing.json()["knowledge_bases"]
        )

        detail = await async_client.get(
            f"/api/v1/knowledge/{test_knowledge_base.id}", headers=other_headers
        )
        assert detail.status_code == 404

        removal = await async_client.delete(
            f"/api/v1/knowledge/{test_knowledge_base.id}", headers=other_headers
        )
        assert removal.status_code == 404

    @pytest.mark.asyncio
    async def test_upload_without_embedding_credentials_explains_why(
        self,
        async_client: AsyncClient,
        auth_headers: dict,
        test_knowledge_base: KnowledgeBase,
        monkeypatch,
    ):
        """没配向量凭证时要给出可操作提示，而不是无信息的 500"""
        from app.services import knowledge as knowledge_mod

        monkeypatch.setattr(knowledge_mod.settings, "OPENAI_API_KEY", "", raising=False)
        monkeypatch.setattr(knowledge_mod.settings, "MODEL_BASE_URL", "", raising=False)

        def no_credentials(self):
            raise knowledge_mod.EmbeddingNotConfiguredError("知识库需要向量模型凭证：请在「设置 → 模型配置」中填写 API Key")

        monkeypatch.setattr(
            knowledge_mod.KnowledgeService, "_get_embeddings", no_credentials
        )

        response = await async_client.post(
            f"/api/v1/knowledge/{test_knowledge_base.id}/documents",
            headers=auth_headers,
            files={"file": ("a.txt", b"hello", "text/plain")},
        )

        assert response.status_code == 503
        assert "模型配置" in response.json()["detail"]

    @pytest.mark.asyncio
    async def test_search_keeps_relevance_order(
        self,
        async_client: AsyncClient,
        auth_headers: dict,
    ):
        """检索分数是「相关性」，不能再取 1-score 把排名反转

        此前会把最相关的结果算成 0.05，永远过不了阈值。
        """
        from app.services import knowledge as knowledge_mod

        class FakeStore:
            def similarity_search_with_relevance_scores(self, query, k, filter=None):
                from langchain_core.documents import Document as LCDoc

                return [
                    (LCDoc(page_content="最相关", metadata={"document_id": 7, "chunk_index": 0}), 0.95),
                    (LCDoc(page_content="一般", metadata={"document_id": 7, "chunk_index": 1}), 0.72),
                    (LCDoc(page_content="不相关", metadata={"source": "a.md"}), 0.31),
                ]

        service = knowledge_mod.KnowledgeService(None, "kb-x")

        async def fake_store(kb_id):
            return FakeStore()

        service._get_or_create_vector_store = fake_store

        results = await service.search("问题", ["kb-x"], top_k=5, threshold=0.5)

        assert [r["content"] for r in results] == ["最相关", "一般"]
        assert results[0]["score"] == pytest.approx(0.95)
        assert [r["chunk_id"] for r in results] == ["7:0", "7:1"]

    @pytest.mark.asyncio
    async def test_unauthorized_access(
        self,
        async_client: AsyncClient,
    ):
        """测试未授权访问"""
        response = await async_client.get("/api/v1/knowledge")
        assert response.status_code == 401

class TestAgentFileUpload:
    """聊天上传：文件应落在该 Agent 的工作目录里，且按账号隔离"""

    @pytest.mark.asyncio
    async def test_upload_list_and_download(
        self, async_client, auth_headers, async_db, test_user, tmp_path, monkeypatch
    ):

        monkeypatch.setattr("app.core.paths.uploads_root", lambda: tmp_path / "up")
        from app.models.agent import Agent

        agent = Agent(
            id="upload-agent-001",
            user_id=test_user.external_id,
            name="上传测试",
            description="",
            model_config={"model": "gpt-4o-mini"},
        )
        async_db.add(agent)
        await async_db.commit()

        resp = await async_client.post(
            f"/api/v1/agents/{agent.id}/files",
            headers=auth_headers,
            files={"file": ("需求.md", "内容".encode("utf-8"), "text/markdown")},
        )
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert body["name"] == "需求.md"
        assert body["size"] == len("内容".encode("utf-8"))

        # 文件确实落在工作目录里（模型运行时 cwd 就是这里）
        saved = tmp_path / "up" / "pi_workspace" / agent.id / "需求.md"
        assert saved.exists() and saved.read_text(encoding="utf-8") == "内容"

        listing = await async_client.get(f"/api/v1/agents/{agent.id}/files", headers=auth_headers)
        assert listing.status_code == 200
        assert [f["name"] for f in listing.json()["files"]] == ["需求.md"]

        download = await async_client.get(
            f"/api/v1/agents/{agent.id}/files/{'需求.md'}", headers=auth_headers
        )
        assert download.status_code == 200
        assert download.content == "内容".encode("utf-8")

    @pytest.mark.asyncio
    async def test_filename_traversal_is_neutralized(
        self, async_client, auth_headers, async_db, test_user, tmp_path, monkeypatch
    ):

        monkeypatch.setattr("app.core.paths.uploads_root", lambda: tmp_path / "up")
        from app.models.agent import Agent

        agent = Agent(
            id="upload-agent-002",
            user_id=test_user.external_id,
            name="穿越测试",
            description="",
            model_config={"model": "gpt-4o-mini"},
        )
        async_db.add(agent)
        await async_db.commit()

        resp = await async_client.post(
            f"/api/v1/agents/{agent.id}/files",
            headers=auth_headers,
            files={"file": ("../../evil.txt", b"x", "text/plain")},
        )
        assert resp.status_code == 200
        # 文件名被压平，逃不出工作目录
        assert "/" not in resp.json()["name"] and ".." not in resp.json()["name"]
        assert (tmp_path / "up" / "pi_workspace" / agent.id).exists()
        assert not (tmp_path / "up" / "evil.txt").exists()

    @pytest.mark.asyncio
    async def test_same_name_does_not_overwrite(
        self, async_client, auth_headers, async_db, test_user, tmp_path, monkeypatch
    ):

        monkeypatch.setattr("app.core.paths.uploads_root", lambda: tmp_path / "up")
        from app.models.agent import Agent

        agent = Agent(
            id="upload-agent-003",
            user_id=test_user.external_id,
            name="重名测试",
            description="",
            model_config={"model": "gpt-4o-mini"},
        )
        async_db.add(agent)
        await async_db.commit()

        for payload in (b"first", b"second"):
            await async_client.post(
                f"/api/v1/agents/{agent.id}/files",
                headers=auth_headers,
                files={"file": ("a.txt", payload, "text/plain")},
            )

        listing = await async_client.get(f"/api/v1/agents/{agent.id}/files", headers=auth_headers)
        names = sorted(f["name"] for f in listing.json()["files"])
        assert names == ["a(1).txt", "a.txt"]

    @pytest.mark.asyncio
    async def test_other_user_cannot_upload_or_read(
        self, async_client, async_db, test_user
    ):
        from app.models.agent import Agent

        agent = Agent(
            id="upload-agent-004",
            user_id=test_user.external_id,
            name="隔离测试",
            description="",
            model_config={"model": "gpt-4o-mini"},
        )
        async_db.add(agent)
        await async_db.commit()

        other = await async_client.post(
            "/api/v1/auth/register",
            json={"email": "upload-other@test.com", "password": "Other@12345"},
        )
        assert other.status_code in (200, 201)
        headers = {"Authorization": f"Bearer {other.json()['token']}"}

        up = await async_client.post(
            f"/api/v1/agents/{agent.id}/files",
            headers=headers,
            files={"file": ("x.txt", b"x", "text/plain")},
        )
        assert up.status_code == 404

        ls = await async_client.get(f"/api/v1/agents/{agent.id}/files", headers=headers)
        assert ls.status_code == 404