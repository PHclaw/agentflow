"""
AgentFlow - AI Agent 部署平台
生产级架构，支持 WebSocket、缓存、监控、日志
"""
import asyncio
import time
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api import admin as admin_api
from app.api import agents, auth, billing, chat, connectors, groups, llm_configs, skills, templates, users
from app.api import pi_agent as pi_agent_api
from app.api.agent_routes import router as agent_routes_router
from app.api.knowledge import router as knowledge_api_router
from app.api.workflow import router as workflow_router
from app.core.config import settings
from app.core.database import get_async_session_factory, init_db
from app.core.errors import log_and_mask
from app.core.logging import logger, setup_logging
from app.core.monitoring import router as monitoring_router
from app.core.paths import generated_root, static_root
from app.core.websocket import router as websocket_router
from app.services.entitlement import HTTP_QUOTA_EXCEEDED, QuotaExceeded

# 导入模型以便创建表

# 初始化日志
setup_logging(level=settings.LOG_LEVEL)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期"""
    logger.info("AgentFlow starting...")
    
    # 启动时初始化数据库
    await init_db()
    logger.info("Database initialized")
    
    # 播种模板数据
    from app.core.seed import seed_templates
    async with get_async_session_factory()() as db:
        await seed_templates(db)
        logger.info("Templates seeded")

        # 预加载「大模型 API 配置」的生效快照，保证首个请求就能用上
        from app.services import llm_config
        active = await llm_config.ensure_fresh(db, force=True)
        logger.info(
            "LLM config loaded: alias=%s source=%s",
            active.alias if active else "-",
            active.source if active else "none",
        )

    # 注册验证码：把「邮件没配」和「验证码落在哪个后端」在启动时就写清楚，
    # 否则要等到用户注册失败才发现
    from app.services import verification
    await verification.log_store_backend()
    if not settings.REQUIRE_EMAIL_CODE:
        logger.warning(
            "⚠️  REQUIRE_EMAIL_CODE=false：注册不校验邮箱验证码。"
            "仅建议用于自动化测试与内网演示。"
        )
    elif not settings.MAIL_ENABLED:
        logger.warning(
            "⚠️  MAIL_ENABLED=false：注册需要验证码，但邮件不会真的发出，"
            "验证码只打印在后端日志里（[MAIL_ENABLED=false] 开头）。"
        )

    # 工作区 TTL 兜底清理：默认部署没有 Celery worker，celery beat 里的清理任务
    # 不会执行，所以进程内再起一个后台任务周期清理超期的 PiAgent 工作区残留（#182）。
    from app.services.pi_agent import workspace_ttl_sweeper

    ttl_sweeper_task = asyncio.create_task(workspace_ttl_sweeper())

    yield

    # 关闭时清理资源
    ttl_sweeper_task.cancel()
    with suppress(asyncio.CancelledError):
        await ttl_sweeper_task
    logger.info("AgentFlow shutting down...")


app = FastAPI(
    title="AgentFlow API",
    description="🚀 AI Agent 部署平台 | 可视化工作流 | RAG 知识库 | 多模型集成",
    version="2.0.3",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)

# CORS 配置
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 大模型配置热刷新中间件
# 快照带 TTL，这里只在过期时才查库，因此正常请求几乎无额外开销；
# 多 worker 部署时依靠它让「改了配置」在 TTL 秒内对所有进程生效。
@app.middleware("http")
async def refresh_llm_config(request: Request, call_next):
    try:
        from app.services import llm_config

        # 中间件跑在依赖解析之前，只能自己开连接 —— 测试期间必须停掉，
        # 否则它查的是**真实库**，会把真实配置写进全局快照，
        # 让所有断言「生效配置」的用例失真。
        if llm_config.middleware_refresh_enabled() and llm_config.is_stale():
            async with get_async_session_factory()() as db:
                await llm_config.ensure_fresh(db)
    except Exception:  # noqa: BLE001 - 刷新失败不应阻断请求（会继续用旧快照）
        logger.warning("刷新大模型配置快照失败", exc_info=True)

    return await call_next(request)


# 请求日志中间件
@app.middleware("http")
async def log_requests(request: Request, call_next):
    """记录所有请求"""
    start_time = time.time()

    # 处理请求
    response = await call_next(request)

    # 计算耗时
    duration_ms = (time.time() - start_time) * 1000

    # 记录日志
    logger.info(
        f"{request.method} {request.url.path} - {response.status_code} - {duration_ms:.2f}ms"
    )

    # 记录到 metrics collector
    try:
        from app.core.monitoring import metrics_collector
        metrics_collector.record_request(
            endpoint=request.url.path,
            duration_ms=duration_ms,
            status_code=response.status_code
        )
    except Exception:
        pass

    # 添加响应头
    response.headers["X-Response-Time"] = f"{duration_ms:.2f}ms"
    response.headers["X-Service"] = "AgentFlow"

    return response


# 注册路由
app.include_router(auth.router, prefix="/api/v1/auth", tags=["认证"])
app.include_router(users.router, prefix="/api/v1/users", tags=["用户"])
app.include_router(agent_routes_router, prefix="/api/v1/agents", tags=["Agent-增强"])
app.include_router(agents.router, prefix="/api/v1/agents", tags=["Agent"])
app.include_router(templates.router, prefix="/api/v1/templates", tags=["模板"])
app.include_router(knowledge_api_router, tags=["知识库"])
app.include_router(chat.router, prefix="/api/v1/chat", tags=["对话"])
app.include_router(groups.router, prefix="/api/v1/groups", tags=["多智能体群聊"])
app.include_router(billing.router, prefix="/api/v1/billing", tags=["支付"])
app.include_router(workflow_router, prefix="/api/v1/workflow", tags=["工作流"])
app.include_router(skills.router, prefix="/api/v1/skills", tags=["Skill 广场"])
app.include_router(pi_agent_api.router, prefix="/api/v1/pi", tags=["PiAgent 引擎"])
app.include_router(llm_configs.router, prefix="/api/v1/llm-configs", tags=["大模型 API 配置"])
app.include_router(connectors.router, prefix="/api/v1/connectors", tags=["外部数据连接器"])
app.include_router(admin_api.router, prefix="/api/v1/admin", tags=["管理后台"])

# Skill 工具产出（Excel/PDF/PPT 等）
_static_root = static_root()
generated_root()
app.mount("/static", StaticFiles(directory=str(_static_root)), name="static")

# WebSocket 路由
app.include_router(websocket_router, prefix="/ws", tags=["WebSocket"])

# 监控路由
app.include_router(monitoring_router, prefix="/api/v1/monitoring", tags=["监控"])


@app.get("/")
async def root():
    """根路径"""
    return {
        "name": "AgentFlow API",
        "version": "2.0.3",
        "docs": "/docs",
        "health": "/api/v1/monitoring/health",
        "features": [
            "AI Agent 可视化编排",
            "RAG 知识库检索",
            "多模型集成 (OpenAI/Claude/DeepSeek)",
            "实时 WebSocket 通信",
            "工作流版本控制",
            "Model Lab Skill 广场（Excel/PDF/PPT/统计等）",
        ]
    }


@app.get("/health")
async def health():
    """健康检查"""
    return {
        "status": "healthy",
        "service": "AgentFlow",
        "version": "2.0.3",
        "timestamp": time.time()
    }


# 全局异常处理
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """全局异常处理

    不把 str(exc) 回给客户端：堆栈、文件路径、SQL 片段这些内部细节一旦出门，
    等于免费给攻击者做信息收集。完整异常只进日志，响应里给 trace id 供报障对照。
    """
    trace_id, message = log_and_mask(exc, where=f"unhandled:{request.url.path}")
    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal Server Error",
            "message": message,
            "trace_id": trace_id,
            "path": request.url.path,
        },
    )


# 配额超限处理
# 单独注册而不是让 QuotaExceeded 落到全局 Exception 处理器里变成 500：
# 前端要靠 402 + error code 区分「该升级了」和「服务挂了」，弹不同的引导。
@app.exception_handler(QuotaExceeded)
async def quota_exceeded_handler(request: Request, exc: QuotaExceeded):
    return JSONResponse(
        status_code=HTTP_QUOTA_EXCEEDED,
        content={**exc.to_payload(), "path": request.url.path},
    )


# HTTPException 处理
# 注意：不能直接注册 exception_handler(404)，那样会把所有业务 404（如「文档不存在」）
# 的 detail 一并替换成「路由不存在」，前端只能拿到无意义的报错。
@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    detail = exc.detail
    if exc.status_code == 404 and detail in (None, "Not Found"):
        detail = f"路由 {request.url.path} 不存在"

    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": detail, "path": request.url.path},
        headers=getattr(exc, "headers", None),
    )
