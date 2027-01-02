"""
知识库服务 - LangChain RAG 实现
"""
import asyncio
import json
import logging
import shutil
import uuid
from collections import OrderedDict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, AsyncIterator, Dict, List
from weakref import WeakValueDictionary

from langchain_community.vectorstores import Chroma

# LangChain imports
from langchain_core.documents import Document as LCDocument
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnablePassthrough
from langchain_openai import ChatOpenAI
from langchain_text_splitters import RecursiveCharacterTextSplitter
from sqlalchemy import case, delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from ..core.config import settings
from ..core.paths import uploads_root
from ..models.agent import KnowledgeBase
from ..models.document import Document, DocumentChunk
from ..services.llm import LLMService

logger = logging.getLogger(__name__)

# 缓存只在事件循环中修改，最久未访问的条目在最前面。
_vector_stores: OrderedDict[str, Chroma] = OrderedDict()
_vector_store_locks: WeakValueDictionary[str, asyncio.Lock] = WeakValueDictionary()

REBUILD_BATCH_SIZE = 200


def _vector_store_lock(kb_id: str) -> asyncio.Lock:
    # 持有者和等待者保留锁；最后一个请求离开后，弱引用条目随之移除。
    return _vector_store_locks.setdefault(kb_id, asyncio.Lock())


def _cache_vector_store(kb_id: str, vector_store: Chroma) -> None:
    _vector_stores[kb_id] = vector_store
    _vector_stores.move_to_end(kb_id)
    while len(_vector_stores) > settings.VECTOR_STORE_CACHE_MAX_SIZE:
        # 进行中的请求仍可能持有这个实例。
        _vector_stores.popitem(last=False)


class EmbeddingNotConfiguredError(RuntimeError):
    """没有任何可用于生成向量的凭证。"""


class OpenAICompatibleEmbeddingFunction:
    """走官方 openai SDK 的嵌入函数。

    不用 langchain 的 OpenAIEmbeddings：它在本项目的依赖组合下
    （openai 3.x + langchain-openai 0.0.5）会把文本先本地切成 token id，
    再带 encoding_format=base64 发出去，本地 ollama 直接回
    400 invalid input type。官方 SDK 发的是字符串，任何 OpenAI 兼容端点都能用。
    """

    def __init__(self, api_key: str | None, base_url: str | None, model: str) -> None:
        from openai import OpenAI

        self.model = model
        self._client = OpenAI(
            api_key=api_key or "not-needed",
            base_url=base_url or None,
            max_retries=1,
            timeout=60,
        )

    def __call__(self, input):
        texts = [input] if isinstance(input, str) else list(input)
        if not texts:
            return []
        # 端点对单条数有限制，分批以免 400
        batch_size = 64
        vectors: list[list[float]] = []
        for start in range(0, len(texts), batch_size):
            batch = texts[start: start + batch_size]
            resp = self._client.embeddings.create(model=self.model, input=batch)
            vectors.extend(item.embedding for item in resp.data)
        return vectors

    # chroma 0.5+ 需要这两个元信息方法才能序列化/复用一个嵌入函数
    def name(self) -> str:
        return "agentflow-openai-compatible"

    @staticmethod
    def build_from_config(config: dict):
        return OpenAICompatibleEmbeddingFunction(
            api_key=config.get("api_key"),
            base_url=config.get("base_url"),
            model=config.get("model", "text-embedding-3-small"),
        )

    def get_config(self) -> dict:
        return {"model": self.model}

    # 兼容旧接口
    def embed_documents(self, texts):
        return self(texts)

    def embed_query(self, text: str):
        return self([text])[0]


class KnowledgeService:
    """知识库服务 - 基于 LangChain"""
    
    def __init__(self, db: AsyncSession, kb_id: str = None):
        self.db = db
        self.kb_id = kb_id
        self.llm = LLMService()
        self._vector_store = None

    def _resolve_credentials(self) -> tuple[str | None, str | None]:
        """解析向量端点： EMBEDDING_* 专用配置 > 「大模型 API 配置」 > .env。

        此前直接读 settings.OPENAI_API_KEY，导致用户在设置页配好密钥后
        知识库仍判定为「没有凭证」而完全不可用。

        单独留出 EMBEDDING_* 是为了不牵连聊天模型：知识库要用向量端点，
        通常和对话用的模型不是一回事（本地 ollama 就能做嵌入），
        不该为了知识库去改「设置」里正在用的对话模型。
        """
        api_key = settings.EMBEDDING_API_KEY or None
        base_url = settings.EMBEDDING_BASE_URL or None
        if api_key or base_url:
            return api_key, base_url

        try:
            api_key, base_url = self.llm._active_credentials()
        except Exception:  # noqa: BLE001 - 配置表异常不应连带知识库不可用
            logger.debug("读取模型配置失败，回退 .env", exc_info=True)

        api_key = api_key or settings.OPENAI_API_KEY or None
        base_url = base_url or settings.MODEL_BASE_URL or None
        return api_key, base_url

    def _resolve_embeddings_model(self) -> str:
        """嵌入模型名。

        EMBEDDING_BASE_URL 已显式配置时，模型名与它成对来自 EMBEDDING_MODEL
        （默认那个 sentence-transformers 路径对OpenAI 兼容端点毫无意义，
        只会让请求被拒）；否则沿用「大模型 API 配置」里选的模型。
        """
        if settings.EMBEDDING_BASE_URL:
            return settings.EMBEDDING_MODEL
        try:
            from app.services.llm_config import get_active

            active = get_active()
            if active is not None and active.model:
                return active.model
        except Exception:  # noqa: BLE001 - 读不到就用默认模型名
            logger.debug("读取生效模型名失败，使用 EMBEDDING_MODEL", exc_info=True)
        return settings.EMBEDDING_MODEL

    def _get_embeddings(self):
        """获取嵌入模型。

        任何 OpenAI 兼容的向量端点都能用（官方、硅基流动、通义、本地 ollama 等），
        本地端点无需密钥，因此只要有 base_url 就算配置好了。
        """
        api_key, base_url = self._resolve_credentials()
        if not api_key and not base_url:
            raise EmbeddingNotConfiguredError(
                "知识库需要向量端点：请在 backend/.env 里配置 EMBEDDING_BASE_URL"
                "（本地 ollama 填 http://localhost:11434/v1 即可，无需密钥），"
                "或在「设置 → 模型配置」中填写 API Key"
            )
        return OpenAICompatibleEmbeddingFunction(
            api_key=api_key,
            base_url=base_url,
            model=self._resolve_embeddings_model(),
        )
    
    def _get_llm(self, model: str = None, temperature: float = 0.7):
        """获取 LLM 模型"""
        api_key, base_url = self._resolve_credentials()
        if not api_key and not base_url:
            raise EmbeddingNotConfiguredError(
                "尚未配置大模型 API：请在「设置 → 模型配置」中填写密钥与端点"
            )
        return ChatOpenAI(
            api_key=api_key or "not-needed",
            base_url=base_url,
            model=model or settings.OPENAI_MODEL,
            temperature=temperature,
        )
    
    def _get_vector_store_path(self, kb_id: str) -> Path:
        """获取向量存储路径。

        必须用 uploads_root()：此前用相对路径 settings.UPLOAD_DIR（"./uploads"），
        会解析到进程工作目录（backend/）下，和 API 存原始文件的 uploads/ 不是同一处。
        """
        return uploads_root() / "vectorstore" / kb_id
    
    async def create_knowledge_base(
        self,
        name: str,
        description: str = "",
        user_id: str = None,
    ) -> KnowledgeBase:
        """创建知识库"""
        kb = KnowledgeBase(
            id=str(uuid.uuid4()),
            name=name,
            description=description,
            agent_id=None,
            # 归属账号：此前这个参数被接收却完全没用，导致知识库没有归属
            user_id=user_id,
        )
        self.db.add(kb)
        await self.db.commit()
        await self.db.refresh(kb)
        
        # 创建向量存储目录
        vs_path = self._get_vector_store_path(kb.id)
        vs_path.mkdir(parents=True, exist_ok=True)
        
        return kb

    async def delete_knowledge_base(self, kb_id: str) -> None:
        """删除已校验归属的知识库及其数据。"""
        async with _vector_store_lock(kb_id):
            chunk_ids = select(DocumentChunk.document_id).where(DocumentChunk.kb_id == kb_id)
            await self.db.execute(delete(DocumentChunk).where(DocumentChunk.document_id.in_(chunk_ids)))
            await self.db.execute(delete(Document).where(Document.kb_id == kb_id))
            await self.db.execute(delete(KnowledgeBase).where(KnowledgeBase.id == kb_id))
            try:
                await self.db.commit()
            finally:
                # 等待提交结果被取消时，数据库可能已经完成删除。
                _vector_stores.pop(kb_id, None)

            try:
                await self._clear_vector_store(kb_id)
            except Exception as e:  # noqa: BLE001 - 清理失败不影响删除结果
                logger.warning("清理向量目录失败 kb=%s: %s", kb_id, e)
    
    async def add_document(
        self,
        kb_id: str,
        filename: str,
        content: str,
        file_type: str = "txt",
        chunk_size: int = 1000,
        chunk_overlap: int = 200,
        stored_path: str = None,
    ) -> Document:
        """添加文档 - 使用 LangChain 处理"""
        doc = Document(
            kb_id=kb_id,
            filename=filename,
            file_type=file_type,
            file_size=len(content),
            stored_path=stored_path,
            status="processing",
        )
        self.db.add(doc)
        await self.db.commit()
        await self.db.refresh(doc)
        
        try:
            # 使用 LangChain 加载文档
            lc_doc = LCDocument(
                page_content=content,
                metadata={
                    "source": filename,
                    "file_type": file_type,
                    "document_id": doc.id,
                }
            )
            
            # 文本分块 - 使用 RecursiveCharacterTextSplitter
            text_splitter = RecursiveCharacterTextSplitter(
                chunk_size=chunk_size,
                chunk_overlap=chunk_overlap,
                length_function=len,
                separators=["\n\n", "\n", "。", ". ", " ", ""]
            )
            chunks = text_splitter.split_documents([lc_doc])
            
            # 获取或创建向量存储
            vector_store = await self._get_or_create_vector_store(kb_id)
            
            # 添加到向量存储。Chroma 的 add_texts 会同步调用嵌入端点，
            # 一次请求可能等几十秒；放在线程池里，避免占住事件循环。
            texts = [c.page_content for c in chunks]
            for index, chunk in enumerate(chunks):
                chunk.metadata["chunk_index"] = index
            metadatas = [c.metadata for c in chunks]
            await run_in_threadpool(
                vector_store.add_texts, texts=texts, metadatas=metadatas
            )

            # 保存向量存储
            await self._save_vector_store(kb_id, vector_store)
            
            # 保存分块信息到数据库
            for i, chunk in enumerate(chunks):
                self.db.add(DocumentChunk(
                    document_id=doc.id,
                    kb_id=kb_id,
                    chunk_index=i,
                    # chunks 里装的是 LCDocument 对象，直接塞进 Text 列会报
                    # "Error binding parameter: type 'Document' is not supported"，
                    # 这正是文档上传必然失败的根因
                    content=chunk.page_content,
                    # 列名是 chunk_metadata；此前误写成 metadata，
                    # 该关键字被静默丢弃，分块元数据全丢
                    chunk_metadata=chunk.metadata,
                ))
            
            # 更新文档状态
            doc.status = "done"
            doc.chunk_count = len(chunks)
            doc.processed_at = datetime.now(timezone.utc)
            
            await self.db.commit()
            await self.db.refresh(doc)
            
            return doc
            
        except Exception as e:
            doc.status = "failed"
            doc.error_message = str(e)
            await self.db.commit()
            raise
    
    async def _get_or_create_vector_store(self, kb_id: str) -> Chroma:
        """获取或创建向量存储"""
        async with _vector_store_lock(kb_id):
            vector_store = _vector_stores.get(kb_id)
            if vector_store is None:
                vector_store = await self._load_vector_store(kb_id)
            _cache_vector_store(kb_id, vector_store)
            return vector_store

    async def _load_vector_store(self, kb_id: str) -> Chroma:
        # 请求可能在删除前通过权限校验，随后才拿到锁。
        if await self.db.scalar(select(KnowledgeBase.id).where(KnowledgeBase.id == kb_id)) is None:
            raise LookupError(f"知识库不存在: {kb_id}")

        vs_path = self._get_vector_store_path(kb_id)
        options = {"persist_directory": str(vs_path), "embedding_function": self._get_embeddings()}

        def load_or_create() -> Chroma:
            # 保留已有持久化库加载失败后的重试。
            if (vs_path / "chroma.sqlite3").exists():
                try:
                    return Chroma(**options)
                except Exception:
                    pass
            return Chroma(**options)

        return await run_in_threadpool(load_or_create)

    async def _clear_vector_store(self, kb_id: str) -> None:
        _vector_stores.pop(kb_id, None)
        await run_in_threadpool(shutil.rmtree, self._get_vector_store_path(kb_id), ignore_errors=True)

    async def _save_vector_store(self, kb_id: str, vector_store: Chroma):
        """持久化向量存储"""
        try:
            await run_in_threadpool(vector_store.persist)
        except Exception:
            pass  # Chroma 会自动持久化
    
    async def search(
        self,
        query: str,
        kb_ids: List[str] = None,
        top_k: int = 5,
        threshold: float = 0.25,
        filter_metadata: Dict = None,
    ) -> List[dict]:
        """语义搜索 - LangChain Retriever"""
        kb_id = kb_ids[0] if kb_ids else self.kb_id
        if not kb_id:
            return []
        
        try:
            vector_store = await self._get_or_create_vector_store(kb_id)
            
            # 检索内部会同步调用嵌入端点，同样丢进线程池。
            results = await run_in_threadpool(
                vector_store.similarity_search_with_relevance_scores,
                query=query,
                k=top_k,
                filter=filter_metadata,
            )
            
            search_results = []
            for doc, score in results:
                # similarity_search_with_relevance_scores 返回的已经是
                # 「相关性」（0~1，越大越相关）。此前又算了一次 1 - score，
                # 等于把排名整个反转：最相关的结果 relevance 变成 0.05，
                # 永远过不了阈值，检索基本返回空。
                relevance = float(score)
                if relevance >= threshold:
                    document_id = doc.metadata.get("document_id")
                    index = doc.metadata.get("chunk_index")
                    # 旧索引可能没有分块序号，不能把整篇文档都算作第 0 块。
                    chunk_id = f"{document_id}:{index}" if document_id is not None and index is not None else None
                    search_results.append({
                        "chunk_id": chunk_id,
                        "id": f"{kb_id}_{doc.metadata.get('document_id', 'unknown')}",
                        "content": doc.page_content,
                        "chunk_index": doc.metadata.get("chunk_index", 0),
                        "filename": doc.metadata.get("source", "unknown"),
                        "file_type": doc.metadata.get("file_type", "txt"),
                        "score": relevance,
                        "metadata": doc.metadata,
                    })

            return search_results
            
        except Exception as e:
            # 此前是 print + 返回空列表，检索失败与「没搜到」无法区分，
            # 用户只看到空结果，完全不知道发生了什么
            logger.warning("知识库检索失败 kb=%s: %s", kb_id, e)
            raise
    
    async def similarity_search(
        self,
        query: str,
        kb_ids: List[str] = None,
        top_k: int = 5,
    ) -> List[LCDocument]:
        """纯相似度搜索"""
        kb_id = kb_ids[0] if kb_ids else self.kb_id
        if not kb_id:
            return []
        
        try:
            vector_store = await self._get_or_create_vector_store(kb_id)
            return await run_in_threadpool(
                vector_store.similarity_search, query, k=top_k
            )
        except Exception:
            return []
    
    async def get_context(
        self,
        query: str,
        kb_ids: List[str] = None,
        max_tokens: int = 2000,
        top_k: int = 10,
    ) -> str:
        """获取 RAG 上下文"""
        try:
            results = await self.search(query, kb_ids, top_k=top_k)
        except Exception as e:  # noqa: BLE001 - 检索失败不应让整个请求崩掉
            logger.warning("获取 RAG 上下文失败: %s", e)
            return ""
        
        context_parts = []
        total_chars = 0
        max_chars = max_tokens * 4
        
        for result in results:
            content = result["content"]
            if total_chars + len(content) > max_chars:
                break
            
            source = f"[{result.get('filename', '未知')}]"
            context_parts.append(f"{source}\n{content}")
            total_chars += len(content)
        
        if not context_parts:
            return ""
        
        return "\n\n---\n\n".join(context_parts)
    
    async def rag_chain(
        self,
        query: str,
        kb_ids: List[str] = None,
        system_prompt: str = None,
        model: str = None,
        temperature: float = 0.7,
        max_tokens: int = 2000,
    ) -> str:
        """RAG 链 - 检索 + 生成"""
        kb_id = kb_ids[0] if kb_ids else self.kb_id
        if not kb_id:
            return "请先选择知识库"
        
        try:
            vector_store = await self._get_or_create_vector_store(kb_id)
            retriever = vector_store.as_retriever(search_kwargs={"k": 5})
            
            # RAG Prompt
            default_prompt = """你是一个助手，需要根据提供的上下文信息回答用户的问题。
如果上下文中没有相关信息，请如实告知用户你无法从提供的内容中找到答案。

上下文信息:
{context}

用户问题: {question}

请基于上下文信息给出回答:"""
            
            prompt = ChatPromptTemplate.from_template(system_prompt or default_prompt)
            llm = self._get_llm(model, temperature)
            
            # 构建 RAG 链
            def format_docs(docs):
                return "\n\n---\n\n".join([d.page_content for d in docs])
            
            rag_chain = (
                {"context": retriever | format_docs, "question": RunnablePassthrough()}
                | prompt
                | llm
                | StrOutputParser()
            )
            
            result = await rag_chain.ainvoke(query)
            return result
            
        except Exception as e:
            return f"RAG 处理出错: {str(e)}"
    
    async def rag_chain_stream(
        self,
        query: str,
        kb_ids: List[str] = None,
        system_prompt: str = None,
        model: str = None,
        temperature: float = 0.7,
    ) -> AsyncIterator[str]:
        """RAG 链 - 流式输出"""
        kb_id = kb_ids[0] if kb_ids else self.kb_id
        if not kb_id:
            yield "请先选择知识库"
            return
        
        try:
            vector_store = await self._get_or_create_vector_store(kb_id)
            retriever = vector_store.as_retriever(search_kwargs={"k": 5})
            
            default_prompt = """你是一个助手，需要根据提供的上下文信息回答用户的问题。
如果上下文中没有相关信息，请如实告知用户你无法从提供的内容中找到答案。

上下文信息:
{context}

用户问题: {question}

请基于上下文信息给出回答:"""
            
            prompt = ChatPromptTemplate.from_template(system_prompt or default_prompt)
            llm = self._get_llm(model, temperature)
            
            def format_docs(docs):
                return "\n\n---\n\n".join([d.page_content for d in docs])
            
            rag_chain = (
                {"context": retriever | format_docs, "question": RunnablePassthrough()}
                | prompt
                | llm
            )
            
            async for chunk in rag_chain.astream(query):
                if chunk.content:
                    yield chunk.content
            
        except Exception as e:
            yield f"RAG 处理出错: {str(e)}"
    
    async def delete_document(self, document_id: int) -> bool:
        """删除文档"""
        # 获取文档信息
        stmt = select(Document).where(Document.id == document_id)
        result = await self.db.execute(stmt)
        doc = result.scalar_one_or_none()
        
        if not doc:
            return False
        
        kb_id = doc.kb_id
        
        # 从数据库删除
        stmt = delete(DocumentChunk).where(DocumentChunk.document_id == document_id)
        await self.db.execute(stmt)
        
        stmt = delete(Document).where(Document.id == document_id)
        await self.db.execute(stmt)
        
        await self.db.commit()
        
        # 重建向量存储（删除该文档的嵌入）
        await self._rebuild_vector_store(kb_id)
        
        return True
    
    async def _rebuild_vector_store(self, kb_id: str):
        """重建向量存储"""
        async with _vector_store_lock(kb_id):
            await self._rebuild_vector_store_locked(kb_id)

    async def _rebuild_vector_store_locked(self, kb_id: str):
        last_id = 0
        vector_store = None
        vs_path = self._get_vector_store_path(kb_id)

        while True:
            stmt = select(
                DocumentChunk.id,
                DocumentChunk.content,
                DocumentChunk.chunk_metadata,
                DocumentChunk.chunk_index,
            ).where(
                DocumentChunk.kb_id == kb_id
            ).where(
                DocumentChunk.id > last_id
            ).join(Document).where(
                Document.status == "done"
            ).order_by(
                DocumentChunk.id
            ).limit(REBUILD_BATCH_SIZE)

            result = await self.db.execute(stmt)
            rows = result.all()

            if not rows:
                break

            if vector_store is None:
                vector_store = _vector_stores.pop(kb_id, None)
                if vector_store is None:
                    vector_store = await self._load_vector_store(kb_id)

                await run_in_threadpool(vector_store.delete_collection)
                vector_store = await run_in_threadpool(
                    Chroma,
                    persist_directory=str(vs_path),
                    embedding_function=self._get_embeddings(),
                )

            texts = [row.content for row in rows]
            metadatas = []
            for row in rows:
                metadata = row.chunk_metadata or {}
                if isinstance(metadata, str):
                    metadata = json.loads(metadata)
                metadatas.append({**metadata, "chunk_index": row.chunk_index})

            await run_in_threadpool(
                vector_store.add_texts, texts=texts, metadatas=metadatas
            )

            last_id = rows[-1].id

        if vector_store is None:
            await self._clear_vector_store(kb_id)
            return

        await self._save_vector_store(kb_id, vector_store)
        _cache_vector_store(kb_id, vector_store)
    
    async def get_documents(self, kb_id: str) -> List[Document]:
        """获取知识库中的所有文档"""
        stmt = select(Document).where(Document.kb_id == kb_id).order_by(Document.created_at.desc())
        result = await self.db.execute(stmt)
        return result.scalars().all()
    
    async def get_kb_stats(self, kb_id: str) -> Dict[str, Any]:
        """获取知识库统计信息"""
        # 文档数 / 大小 / 状态分布用单条聚合，避免把整表 ORM 对象读进内存。
        doc_stmt = select(
            func.count(Document.id),
            func.coalesce(func.sum(Document.file_size), 0),
            func.coalesce(func.sum(case((Document.status == "done", 1), else_=0)), 0),
            func.coalesce(func.sum(case((Document.status == "failed", 1), else_=0)), 0),
        ).where(Document.kb_id == kb_id)
        doc_count, total_size, done_count, failed_count = (
            await self.db.execute(doc_stmt)
        ).one()

        # 分块数量单独 count(*)，同样不加载分块行。
        chunk_stmt = select(func.count(DocumentChunk.id)).where(
            DocumentChunk.kb_id == kb_id
        )
        chunk_count = (await self.db.execute(chunk_stmt)).scalar_one()

        return {
            "document_count": int(doc_count or 0),
            "chunk_count": int(chunk_count or 0),
            "total_size": int(total_size or 0),
            "done_count": int(done_count or 0),
            "failed_count": int(failed_count or 0),
        }
    
    async def query_with_history(
        self,
        query: str,
        chat_history: List[Dict[str, str]],
        kb_ids: List[str] = None,
        system_prompt: str = None,
    ) -> str:
        """带历史记录的问答"""
        kb_id = kb_ids[0] if kb_ids else self.kb_id
        if not kb_id:
            return "请先选择知识库"
        
        try:
            vector_store = await self._get_or_create_vector_store(kb_id)
            retriever = vector_store.as_retriever(search_kwargs={"k": 5})
            
            # 构建历史消息
            history_text = ""
            for msg in chat_history[-5:]:  # 最近5条
                role = "用户" if msg.get("role") == "user" else "助手"
                history_text += f"{role}: {msg.get('content')}\n"
            
            default_prompt = f"""你是一个助手，需要根据提供的上下文信息回答用户的问题。
请结合对话历史来理解用户意图。

对话历史:
{history_text}

上下文信息:
{{context}}

用户问题: {{question}}

请基于上下文信息和对话历史给出回答:"""
            
            prompt = ChatPromptTemplate.from_template(system_prompt or default_prompt)
            llm = self._get_llm()
            
            def format_docs(docs):
                return "\n\n---\n\n".join([d.page_content for d in docs])
            
            rag_chain = (
                {"context": retriever | format_docs, "question": RunnablePassthrough()}
                | prompt
                | llm
                | StrOutputParser()
            )
            
            result = await rag_chain.ainvoke(query)
            return result
            
        except Exception as e:
            return f"处理出错: {str(e)}"


def cosine_similarity(a: List[float], b: List[float]) -> float:
    """余弦相似度"""
    import numpy as np
    a = np.array(a)
    b = np.array(b)
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-8))
