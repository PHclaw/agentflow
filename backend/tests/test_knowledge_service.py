"""
测试知识库服务

覆盖 app/services/knowledge.py 中不依赖真实 LLM / 向量库的部分：
- cosine_similarity
- 向量存储路径
- 知识库创建
- 文档列表与统计信息
"""
from collections import OrderedDict
from datetime import datetime

import pytest

from app.models.document import Document, DocumentChunk
from app.services import knowledge as knowledge_module
from app.services.knowledge import KnowledgeService, cosine_similarity


class TestCosineSimilarity:
    """余弦相似度"""

    def test_identical_vectors(self):
        assert cosine_similarity([1.0, 2.0, 3.0], [1.0, 2.0, 3.0]) == pytest.approx(1.0)

    def test_orthogonal_vectors(self):
        assert cosine_similarity([1.0, 0.0], [0.0, 1.0]) == pytest.approx(0.0)

    def test_opposite_vectors(self):
        assert cosine_similarity([1.0, 0.0], [-1.0, 0.0]) == pytest.approx(-1.0)

    def test_zero_vector_does_not_divide_by_zero(self):
        assert cosine_similarity([0.0, 0.0], [1.0, 1.0]) == pytest.approx(0.0)


class TestVectorStorePath:
    """向量存储路径"""

    def test_path_is_namespaced_by_kb(self, monkeypatch, tmp_path):
        # 向量库必须与 API 存原始文件的目录同源，因此跟随 uploads_root()
        # （认AGENTFLOW_UPLOADS_DIR），而不是相对的 settings.UPLOAD_DIR ——
        # 后者会解析到进程工作目录（backend/）下，与 uploads/ 不是同一处
        monkeypatch.setenv("AGENTFLOW_UPLOADS_DIR", str(tmp_path))
        service = KnowledgeService(db=None, kb_id="kb-1")

        path = service._get_vector_store_path("kb-1")

        assert path == tmp_path / "vectorstore" / "kb-1"
        assert path.parent.name == "vectorstore"


class TestCreateKnowledgeBase:
    """创建知识库"""

    @pytest.mark.asyncio
    async def test_creates_row_and_directory(self, async_db, monkeypatch, tmp_path):
        monkeypatch.setenv("AGENTFLOW_UPLOADS_DIR", str(tmp_path))
        service = KnowledgeService(db=async_db)

        kb = await service.create_knowledge_base(name="产品文档", description="对外文档")

        assert kb.id
        assert kb.name == "产品文档"
        assert kb.description == "对外文档"
        assert (tmp_path / "vectorstore" / kb.id).exists()


class TestDocumentsAndStats:
    """文档列表与统计"""

    @pytest.mark.asyncio
    async def test_get_documents_orders_by_created_at_desc(self, async_db, test_knowledge_base):
        older = Document(
            kb_id=test_knowledge_base.id,
            filename="old.txt",
            file_type="txt",
            file_size=10,
            status="done",
            created_at=datetime(2024, 1, 1),
        )
        newer = Document(
            kb_id=test_knowledge_base.id,
            filename="new.txt",
            file_type="txt",
            file_size=20,
            status="done",
            created_at=datetime(2024, 6, 1),
        )
        async_db.add_all([older, newer])
        await async_db.commit()

        service = KnowledgeService(db=async_db, kb_id=test_knowledge_base.id)
        docs = await service.get_documents(test_knowledge_base.id)

        assert [d.filename for d in docs] == ["new.txt", "old.txt"]

    @pytest.mark.asyncio
    async def test_get_kb_stats_counts_documents_and_chunks(self, async_db, test_knowledge_base):
        kb_id = test_knowledge_base.id
        done_doc = Document(kb_id=kb_id, filename="a.txt", file_type="txt", file_size=100, status="done")
        failed_doc = Document(kb_id=kb_id, filename="b.txt", file_type="txt", file_size=50, status="failed")
        async_db.add_all([done_doc, failed_doc])
        await async_db.commit()

        async_db.add_all([
            DocumentChunk(document_id=done_doc.id, kb_id=kb_id, chunk_index=0, content="x"),
            DocumentChunk(document_id=done_doc.id, kb_id=kb_id, chunk_index=1, content="y"),
        ])
        await async_db.commit()

        service = KnowledgeService(db=async_db, kb_id=kb_id)
        stats = await service.get_kb_stats(kb_id)

        assert stats["document_count"] == 2
        assert stats["chunk_count"] == 2
        assert stats["total_size"] == 150
        assert stats["done_count"] == 1
        assert stats["failed_count"] == 1

    @pytest.mark.asyncio
    async def test_get_kb_stats_on_empty_kb(self, async_db, test_knowledge_base):
        service = KnowledgeService(db=async_db, kb_id=test_knowledge_base.id)

        stats = await service.get_kb_stats("kb-that-does-not-exist")

        assert stats["document_count"] == 0
        assert stats["total_size"] == 0


class TestRebuildVectorStore:
    """删除文档后的向量库重建。"""

    @pytest.fixture(autouse=True)
    def isolate_cache(self, monkeypatch):
        monkeypatch.setattr(knowledge_module, "_vector_stores", OrderedDict())

    @pytest.mark.asyncio
    async def test_uses_chunk_metadata_for_vector_store(
        self, async_db, test_knowledge_base, monkeypatch
    ):
        """读取 chunk_metadata，而不是 SQLAlchemy 声明的 metadata 对象。"""
        kb_id = test_knowledge_base.id
        doc = Document(
            kb_id=kb_id,
            filename="a.txt",
            file_type="txt",
            file_size=10,
            status="done",
        )
        async_db.add(doc)
        await async_db.commit()

        async_db.add_all([
            DocumentChunk(
                document_id=doc.id,
                kb_id=kb_id,
                chunk_index=0,
                content="第一段",
                chunk_metadata={"source": "dict.txt", "chunk_index": 0},
            ),
            DocumentChunk(
                document_id=doc.id,
                kb_id=kb_id,
                chunk_index=1,
                content="第二段",
                chunk_metadata='{"source": "json.txt", "chunk_index": 1}',
            ),
        ])
        await async_db.commit()

        service = KnowledgeService(db=async_db, kb_id=kb_id)
        captured = {}

        class FakeVectorStore:
            def delete_collection(self):
                pass

            def add_texts(self, texts, metadatas):
                captured["texts"] = texts
                captured["metadatas"] = metadatas

        fake_store = FakeVectorStore()

        async def fake_load(_kb_id):
            return fake_store

        async def fake_save(_kb_id, _vector_store):
            captured["saved"] = True

        async def run_now(fn, *args, **kwargs):
            return fn(*args, **kwargs)

        monkeypatch.setattr(service, "_get_embeddings", lambda: object())
        monkeypatch.setattr(service, "_load_vector_store", fake_load)
        monkeypatch.setattr(service, "_save_vector_store", fake_save)
        monkeypatch.setattr("app.services.knowledge.run_in_threadpool", run_now)
        monkeypatch.setattr("app.services.knowledge.Chroma", lambda *args, **kwargs: fake_store)

        await service._rebuild_vector_store(kb_id)

        assert captured["texts"] == ["第一段", "第二段"]
        assert captured["metadatas"] == [
            {"source": "dict.txt", "chunk_index": 0},
            {"source": "json.txt", "chunk_index": 1},
        ]
        assert captured["saved"] is True

    @pytest.mark.asyncio
    async def test_rebuild_reads_in_batches_without_embedding(
        self, async_db, test_knowledge_base, monkeypatch
    ):
        """250 个分块按 id 游标分页；每批 add_texts；不读 embedding；metadata 正确。"""
        kb_id = test_knowledge_base.id
        doc = Document(
            kb_id=kb_id,
            filename="a.txt",
            file_type="txt",
            file_size=10,
            status="done",
        )
        async_db.add(doc)
        await async_db.commit()

        async_db.add_all([
            DocumentChunk(
                document_id=doc.id,
                kb_id=kb_id,
                chunk_index=i,
                content=f"chunk {i}",
                chunk_metadata={"source": "a.txt", "chunk_index": i, "n": i},
                embedding=[0.1] * 1536,
            )
            for i in range(250)
        ])
        await async_db.commit()

        service = KnowledgeService(db=async_db, kb_id=kb_id)
        calls = []
        events = []

        class FakeVectorStore:
            def delete_collection(self):
                events.append(("delete",))

            def add_texts(self, texts, metadatas):
                texts = list(texts)
                metadatas = list(metadatas)
                calls.append((texts, metadatas))
                events.append(("add", len(texts)))

        fake_store = FakeVectorStore()

        async def fake_load(_kb_id):
            return fake_store

        async def fake_save(_kb_id, _vector_store):
            pass

        async def run_now(fn, *args, **kwargs):
            return fn(*args, **kwargs)

        monkeypatch.setattr(service, "_get_embeddings", lambda: object())
        monkeypatch.setattr(service, "_load_vector_store", fake_load)
        monkeypatch.setattr(service, "_save_vector_store", fake_save)
        monkeypatch.setattr("app.services.knowledge.run_in_threadpool", run_now)
        monkeypatch.setattr("app.services.knowledge.Chroma", lambda *args, **kwargs: fake_store)

        captured_stmts = []
        original_execute = async_db.execute

        async def spy_execute(stmt, *args, **kwargs):
            captured_stmts.append(stmt)
            return await original_execute(stmt, *args, **kwargs)

        monkeypatch.setattr(async_db, "execute", spy_execute)

        await service._rebuild_vector_store(kb_id)

        assert len(calls) >= 2
        assert sum(len(texts) for texts, _ in calls) == 250
        flattened_texts = [t for texts, _ in calls for t in texts]
        flattened_metadatas = [m for _, metadatas in calls for m in metadatas]
        assert flattened_texts == [f"chunk {i}" for i in range(250)]
        assert flattened_metadatas == [
            {"source": "a.txt", "chunk_index": i, "n": i} for i in range(250)
        ]

        assert events[0] == ("delete",)
        assert all(event[0] == "add" for event in events[1:])

        chunk_stmts = [
            stmt for stmt in captured_stmts
            if "document_chunks" in str(stmt)
        ]
        assert chunk_stmts, "应当查询 document_chunks"
        selected = {col.key for col in chunk_stmts[0].exported_columns}
        assert "embedding" not in selected
        assert {"id", "content", "chunk_metadata", "chunk_index"} <= selected
        for stmt in chunk_stmts:
            rendered = str(stmt).lower()
            assert "embedding" not in rendered

    @pytest.mark.asyncio
    async def test_rebuild_on_empty_kb_removes_vector_store(
        self, async_db, test_knowledge_base, monkeypatch, tmp_path
    ):
        """空知识库：清掉缓存与磁盘上的旧 vector store。"""
        kb_id = test_knowledge_base.id
        monkeypatch.setenv("AGENTFLOW_UPLOADS_DIR", str(tmp_path))

        vs_path = tmp_path / "vectorstore" / kb_id
        vs_path.mkdir(parents=True, exist_ok=True)
        (vs_path / "chroma.sqlite3").touch()
        knowledge_module._vector_stores[kb_id] = object()

        try:
            service = KnowledgeService(db=async_db, kb_id=kb_id)
            await service._rebuild_vector_store(kb_id)

            assert kb_id not in knowledge_module._vector_stores
            assert not vs_path.exists()
        finally:
            knowledge_module._vector_stores.pop(kb_id, None)

    @pytest.mark.asyncio
    async def test_rebuild_preserves_search_results(
        self, async_db, test_knowledge_base, monkeypatch, tmp_path
    ):
        """重建前后检索结果一致。"""
        from langchain_community.vectorstores import Chroma

        kb_id = test_knowledge_base.id
        monkeypatch.setenv("AGENTFLOW_UPLOADS_DIR", str(tmp_path))

        class DeterministicEmbeddings:
            @staticmethod
            def _embed(text):
                vector = [0.0] * 16
                for ch in text.lower():
                    vector[ord(ch) % 16] += 1.0
                norm = sum(v * v for v in vector) ** 0.5 or 1.0
                return [v / norm for v in vector]

            def embed_documents(self, texts):
                return [self._embed(t) for t in texts]

            def embed_query(self, text):
                return self._embed(text)

        embeddings = DeterministicEmbeddings()
        service = KnowledgeService(db=async_db, kb_id=kb_id)
        monkeypatch.setattr(service, "_get_embeddings", lambda: embeddings)

        texts = [
            "the quick brown fox",
            "hello world",
            "foo bar baz",
            "agentflow knowledge base",
            "vector store rebuild",
        ]
        metadatas = [
            {"source": f"doc{i}.txt", "chunk_index": i}
            for i in range(len(texts))
        ]

        doc = Document(
            kb_id=kb_id,
            filename="a.txt",
            file_type="txt",
            file_size=10,
            status="done",
        )
        async_db.add(doc)
        await async_db.commit()
        async_db.add_all([
            DocumentChunk(
                document_id=doc.id,
                kb_id=kb_id,
                chunk_index=i,
                content=text,
                chunk_metadata=metadatas[i],
            )
            for i, text in enumerate(texts)
        ])
        await async_db.commit()

        vs_path = service._get_vector_store_path(kb_id)
        vs_path.mkdir(parents=True, exist_ok=True)
        original_store = Chroma(
            persist_directory=str(vs_path),
            embedding_function=embeddings,
        )
        original_store.add_texts(texts=texts, metadatas=metadatas)
        knowledge_module._vector_stores[kb_id] = original_store

        query = "hello"
        k = 3
        before = original_store.similarity_search_with_relevance_scores(query, k=k)

        try:
            await service._rebuild_vector_store(kb_id)

            rebuilt_store = knowledge_module._vector_stores[kb_id]
            after = rebuilt_store.similarity_search_with_relevance_scores(query, k=k)

            before_normalized = [(d.page_content, d.metadata, s) for d, s in before]
            after_normalized = [(d.page_content, d.metadata, s) for d, s in after]
            assert len(after_normalized) == len(before_normalized)
            for (bc, bm, bs), (ac, am, ass) in zip(before_normalized, after_normalized):
                assert ac == bc
                assert am == bm
                assert ass == pytest.approx(bs, rel=1e-6, abs=1e-6)
        finally:
            knowledge_module._vector_stores.pop(kb_id, None)
