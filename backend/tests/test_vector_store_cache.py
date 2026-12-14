import asyncio
import weakref
from collections import OrderedDict
from pathlib import Path
from threading import Event

import chromadb
import pytest
from langchain_community.vectorstores import Chroma
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.core.config import Settings, settings
from app.models.agent import KnowledgeBase
from app.models.document import Document, DocumentChunk
from app.services import knowledge
from app.services.knowledge import KnowledgeService


@pytest.fixture
async def service(async_db, monkeypatch, tmp_path):
    monkeypatch.setattr(knowledge, "_vector_stores", OrderedDict())
    monkeypatch.setitem(settings.__dict__, "VECTOR_STORE_CACHE_MAX_SIZE", 3)
    monkeypatch.setenv("AGENTFLOW_UPLOADS_DIR", str(tmp_path))
    async_db.add_all(KnowledgeBase(id=key, name=key) for key in "ABCD")
    await async_db.commit()
    service = KnowledgeService(async_db)
    monkeypatch.setattr(service, "_get_embeddings", object)
    return service


class FakeStore:
    def __init__(self, *, persist_directory, embedding_function):
        self.path = Path(persist_directory)
        self.path.mkdir(parents=True, exist_ok=True)
        (self.path / "chroma.sqlite3").touch()
        self.texts = []

    def delete_collection(self):
        self.texts.clear()

    def add_texts(self, texts, metadatas):
        self.texts.extend(texts)


@pytest.fixture
def fake_chroma(monkeypatch):
    monkeypatch.setattr(knowledge, "Chroma", FakeStore)


@pytest.mark.parametrize(
    ("accesses", "expected"), [("ABCD", "BCD"), ("ABCAD", "CAD")]
)
async def test_capacity_and_access_order(service, fake_chroma, accesses, expected):
    stores = {}
    for key in accesses:
        store = await service._get_or_create_vector_store(key)
        assert stores.setdefault(key, store) is store

    assert list(knowledge._vector_stores) == list(expected)


async def test_capacity_one_releases_cache_reference(service, fake_chroma, monkeypatch):
    monkeypatch.setattr(settings, "VECTOR_STORE_CACHE_MAX_SIZE", 1)
    store = await service._get_or_create_vector_store("A")
    assert await service._get_or_create_vector_store("A") is store
    reference = weakref.ref(store)

    await service._get_or_create_vector_store("B")
    assert list(knowledge._vector_stores) == ["B"]
    assert store.path.is_dir()
    del store
    assert reference() is None


class LocalEmbeddings:
    def embed_query(self, text):
        return [1.0, 0.0] if text.startswith("apple") else [0.0, 1.0]

    def embed_documents(self, texts):
        return [self.embed_query(text) for text in texts]


async def test_evicted_database_reopens_with_same_search_results(service, monkeypatch):
    monkeypatch.setattr(settings, "VECTOR_STORE_CACHE_MAX_SIZE", 2)
    monkeypatch.setattr(service, "_get_embeddings", LocalEmbeddings)
    clients = {}

    def open_store(*, persist_directory, embedding_function):
        client = chromadb.PersistentClient(path=persist_directory)
        clients.setdefault(persist_directory, []).append(client)
        return Chroma(
            client=client, persist_directory=persist_directory, embedding_function=embedding_function
        )

    monkeypatch.setattr(knowledge, "Chroma", open_store)
    path = service._get_vector_store_path("A")
    try:
        original = await service._get_or_create_vector_store("A")
        await knowledge.run_in_threadpool(
            original.add_texts,
            ["apple orchard", "banana grove"],
            metadatas=[{"source": "fruit.txt"}, {"source": "other.txt"}],
        )
        before = await service.search("apple", ["A"], top_k=1)
        await service._get_or_create_vector_store("B")
        await service._get_or_create_vector_store("C")

        assert list(knowledge._vector_stores) == ["B", "C"]
        assert (path / "chroma.sqlite3").is_file()
        assert original.similarity_search("apple", k=1)[0].page_content == "apple orchard"

        # Close the client owned by this test to prove that the result can be read from disk.
        clients[str(path)][0].close()
        reopened = await service._get_or_create_vector_store("A")
        after = await service.search("apple", ["A"], top_k=1)

        assert reopened is not original
        assert list(knowledge._vector_stores) == ["C", "A"]
        assert before == after
        assert [(hit["content"], hit["filename"], hit["score"]) for hit in after] == [
            ("apple orchard", "fruit.txt", 1.0)
        ]
    finally:
        for group in clients.values():
            for client in group:
                client.close()


def test_default_and_environment_capacity(monkeypatch):
    monkeypatch.delenv("VECTOR_STORE_CACHE_MAX_SIZE", raising=False)
    assert Settings(_env_file=None).VECTOR_STORE_CACHE_MAX_SIZE == 32
    monkeypatch.setenv("VECTOR_STORE_CACHE_MAX_SIZE", "2")
    assert Settings(_env_file=None).VECTOR_STORE_CACHE_MAX_SIZE == 2


@pytest.mark.parametrize("value", ["0", "-1", "1.5", "unlimited"])
def test_invalid_capacity(monkeypatch, value):
    monkeypatch.setenv("VECTOR_STORE_CACHE_MAX_SIZE", value)
    with pytest.raises(ValidationError, match="VECTOR_STORE_CACHE_MAX_SIZE"):
        Settings(_env_file=None)


async def test_rebuild_replaces_entry_and_keeps_bound(service, fake_chroma):
    doc = Document(kb_id="A", filename="a.txt", file_type="txt", file_size=5, status="done")
    service.db.add(doc)
    await service.db.flush()
    service.db.add(DocumentChunk(document_id=doc.id, kb_id="A", chunk_index=0, content="apple"))
    await service.db.commit()

    original = await service._get_or_create_vector_store("A")
    await service._get_or_create_vector_store("B")
    await service._get_or_create_vector_store("C")
    await service._rebuild_vector_store("A")
    rebuilt = knowledge._vector_stores["A"]
    assert rebuilt is not original
    assert rebuilt.texts == ["apple"]
    assert list(knowledge._vector_stores) == ["B", "C", "A"]

    await service._get_or_create_vector_store("D")
    await service._rebuild_vector_store("B")  # An empty library clears only its own store.
    assert not service._get_vector_store_path("B").exists()
    assert list(knowledge._vector_stores) == ["C", "A", "D"]

    await service._get_or_create_vector_store("B")
    await service._get_or_create_vector_store("C")
    assert "A" not in knowledge._vector_stores
    await service._rebuild_vector_store("A")
    assert list(knowledge._vector_stores) == ["B", "C", "A"]


async def test_delete_invalidates_only_owned_library(
    service, fake_chroma, async_client, auth_headers, test_knowledge_base
):
    key = test_knowledge_base.id
    removed = await service._get_or_create_vector_store(key)
    other = await service._get_or_create_vector_store("B")

    response = await async_client.delete(f"/api/v1/knowledge/{key}", headers=auth_headers)
    assert response.status_code == 200
    assert key not in knowledge._vector_stores
    assert not removed.path.exists()
    assert knowledge._vector_stores["B"] is other
    assert (await async_client.get(f"/api/v1/knowledge/{key}", headers=auth_headers)).status_code == 404
    with pytest.raises(LookupError, match=key):
        await service._get_or_create_vector_store(key)
    await service._clear_vector_store(key)
    assert list(knowledge._vector_stores) == ["B"]


@pytest.mark.parametrize("keys", ["AA", "ABCD"])
async def test_concurrent_cold_access(service, monkeypatch, keys):
    monkeypatch.setattr(settings, "VECTOR_STORE_CACHE_MAX_SIZE", 2)
    monkeypatch.setattr(KnowledgeService, "_get_embeddings", lambda self: object())
    sessions = async_sessionmaker(service.db.bind)
    loop = asyncio.get_running_loop()
    entered = {key: asyncio.Event() for key in keys}
    started = [asyncio.Event() for _ in keys]
    release = Event()
    calls = []

    def open_store(**kwargs):
        key = Path(kwargs["persist_directory"]).name
        calls.append(key)
        loop.call_soon_threadsafe(entered[key].set)
        assert release.wait(timeout=10)
        return FakeStore(**kwargs)

    async def load(key, request_started):
        async with sessions() as db:
            request_started.set()
            return await KnowledgeService(db)._get_or_create_vector_store(key)

    monkeypatch.setattr(knowledge, "Chroma", open_store)
    tasks = [asyncio.create_task(load(key, event)) for key, event in zip(keys, started)]
    try:
        await asyncio.wait_for(
            asyncio.gather(*(event.wait() for event in [*started, *entered.values()])), timeout=10
        )
    finally:
        release.set()
        stores = await asyncio.gather(*tasks)

    assert sorted(calls) == sorted(set(keys))
    if keys == "AA":
        assert stores[0] is stores[1]
    assert len(knowledge._vector_stores) == min(2, len(set(keys)))
    assert not knowledge._vector_store_locks


async def test_delete_serializes_with_pending_loads(service, fake_chroma, monkeypatch):
    entered = asyncio.Event()
    release = asyncio.Event()
    delete_started = asyncio.Event()
    load_store = service._load_vector_store

    async def paused_load(key):
        entered.set()
        await release.wait()
        return await load_store(key)

    async def delete():
        delete_started.set()
        await service.delete_knowledge_base("A")

    async def stale_request():
        with pytest.raises(LookupError, match="A"):
            await service._get_or_create_vector_store("A")

    monkeypatch.setattr(service, "_load_vector_store", paused_load)
    async with asyncio.TaskGroup() as tasks:
        loading = tasks.create_task(service._get_or_create_vector_store("A"))
        await entered.wait()
        tasks.create_task(delete())
        await delete_started.wait()
        tasks.create_task(stale_request())
        release.set()

    assert loading.result().path.name == "A"
    assert not loading.result().path.exists()
    assert "A" not in knowledge._vector_stores


async def test_cancelled_delete_drops_cache_after_database_commit(service, fake_chroma, monkeypatch):
    await service._get_or_create_vector_store("A")
    committed = asyncio.Event()
    commit = service.db.commit

    async def commit_then_wait():
        await commit()
        committed.set()
        await asyncio.Future()

    monkeypatch.setattr(service.db, "commit", commit_then_wait)
    deletion = asyncio.create_task(service.delete_knowledge_base("A"))
    await committed.wait()
    deletion.cancel()
    with pytest.raises(asyncio.CancelledError):
        await deletion

    assert await service.db.get(KnowledgeBase, "A") is None
    with pytest.raises(LookupError, match="A"):
        await asyncio.wait_for(service._get_or_create_vector_store("A"), timeout=5)
