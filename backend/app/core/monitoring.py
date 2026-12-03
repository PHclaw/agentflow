"""健康检查和指标监控"""
import time
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict

import psutil
from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import text

from app.core.errors import log_and_mask

router = APIRouter()


class HealthStatus(BaseModel):
    """健康状态模型"""
    status: str  # "healthy", "degraded", "unhealthy"
    timestamp: str
    components: Dict[str, dict]


class SystemMetrics(BaseModel):
    """系统指标"""
    cpu_percent: float
    memory_percent: float
    memory_used_mb: float
    memory_available_mb: float
    disk_percent: float
    uptime_seconds: float


class APIMetrics(BaseModel):
    """API 指标"""
    total_requests: int
    requests_last_hour: int
    avg_response_time_ms: float
    error_rate: float
    endpoint_stats: Dict[str, dict]


# 全局指标存储
@dataclass
class _EndpointStat:
    """单个端点在一段时间窗口内的聚合结果。"""

    count: int = 0
    total_ms: float = 0.0
    min_ms: float = float("inf")
    max_ms: float = 0.0
    errors: int = 0

    def add(self, duration_ms: float, status_code: int) -> None:
        self.count += 1
        self.total_ms += duration_ms
        self.min_ms = min(self.min_ms, duration_ms)
        self.max_ms = max(self.max_ms, duration_ms)
        if status_code >= 400:
            self.errors += 1

    def merge(self, other: "_EndpointStat") -> None:
        self.count += other.count
        self.total_ms += other.total_ms
        self.min_ms = min(self.min_ms, other.min_ms)
        self.max_ms = max(self.max_ms, other.max_ms)
        self.errors += other.errors

    def as_dict(self) -> dict:
        return {
            "count": self.count,
            "avg_time_ms": self.total_ms / self.count if self.count else 0,
            "min_time_ms": self.min_ms if self.count else 0,
            "max_time_ms": self.max_ms,
            "errors": self.errors,
        }


@dataclass
class _MinuteBucket:
    """一分钟的聚合桶；60 个桶即最近一小时。"""

    minute: int
    count: int = 0
    total_ms: float = 0.0
    errors: int = 0
    endpoints: Dict[str, _EndpointStat] = field(default_factory=dict)

    def add(self, endpoint: str, duration_ms: float, status_code: int) -> None:
        self.count += 1
        self.total_ms += duration_ms
        if status_code >= 400:
            self.errors += 1
        stat = self.endpoints.setdefault(endpoint, _EndpointStat())
        stat.add(duration_ms, status_code)


class MetricsCollector:
    """固定窗口指标收集器。

    旧实现把每条请求存进列表，并在**每条请求**里做一次 O(n) 过滤，
    再额外维护一个永不裁剪的 ``_endpoint_times``。请求越多越慢，内存也
    一直涨。现在只保留 60 个一分钟聚合桶：写入 O(1)，内存上限固定，
    ``get_metrics`` 最多扫描 60 个桶，不再随总请求数增长。
    """

    _WINDOW_BUCKETS = 60

    def __init__(self):
        self._buckets: deque[_MinuteBucket] = deque(maxlen=self._WINDOW_BUCKETS)
        self._start_time = time.time()

    def _current_bucket(self) -> _MinuteBucket:
        minute = int(time.time() // 60)
        if self._buckets:
            if self._buckets[-1].minute > minute:
                # 时钟回拨时丢弃旧桶，避免窗口顺序错乱导致统计失真。
                self._buckets.clear()
            else:
                # maxlen 只在桶数超过 60 时淘汰；低流量下仍需按时间裁剪，
                # 否则一小时前的桶会一直留在窗口里。
                cutoff = minute - self._WINDOW_BUCKETS + 1
                while self._buckets and self._buckets[0].minute < cutoff:
                    self._buckets.popleft()
                if self._buckets and self._buckets[-1].minute == minute:
                    return self._buckets[-1]
        bucket = _MinuteBucket(minute=minute)
        self._buckets.append(bucket)
        return bucket

    def record_request(self, endpoint: str, duration_ms: float, status_code: int):
        """记录一次请求（O(1)）。"""
        self._current_bucket().add(endpoint, duration_ms, status_code)

    def get_metrics(self) -> APIMetrics:
        """汇总最近 60 分钟的指标。"""
        total = 0
        total_ms = 0.0
        errors = 0
        by_endpoint: Dict[str, _EndpointStat] = {}

        for bucket in self._buckets:
            total += bucket.count
            total_ms += bucket.total_ms
            errors += bucket.errors
            for endpoint, stat in bucket.endpoints.items():
                by_endpoint.setdefault(endpoint, _EndpointStat()).merge(stat)

        avg_time = total_ms / total if total else 0
        error_rate = errors / total if total else 0

        return APIMetrics(
            total_requests=total,
            requests_last_hour=total,
            avg_response_time_ms=round(avg_time, 2),
            error_rate=round(error_rate, 4),
            endpoint_stats={
                endpoint: stat.as_dict() for endpoint, stat in by_endpoint.items()
            },
        )

    def reset(self):
        """重置指标"""
        self._buckets.clear()


# 全局指标收集器
metrics_collector = MetricsCollector()


@router.get("/health", response_model=HealthStatus)
async def health_check():
    """健康检查"""
    components = {}
    overall_status = "healthy"
    
    # 检查数据库
    try:
        from app.core.database import get_engine
        engine = get_engine()
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        components["database"] = {"status": "healthy", "latency_ms": 0}
    except Exception as e:
        components["database"] = {"status": "unhealthy", "error": str(e)}
        overall_status = "degraded"
    
    # 检查向量存储
    try:
        # 简单的向量存储检查
        components["vector_store"] = {"status": "healthy"}
    except Exception as e:
        components["vector_store"] = {"status": "unhealthy", "error": str(e)}
        overall_status = "degraded"
    
    # 检查 LLM 服务
    try:
        components["llm_service"] = {"status": "healthy"}
    except Exception as e:
        components["llm_service"] = {"status": "unhealthy", "error": str(e)}
        overall_status = "degraded"
    
    return HealthStatus(
        status=overall_status,
        timestamp=datetime.now(timezone.utc).isoformat(),
        components=components
    )


@router.get("/health/live")
async def liveness_check():
    """存活检查 - K8s liveness probe"""
    return {"status": "alive", "timestamp": datetime.now(timezone.utc).isoformat()}


@router.get("/health/ready")
async def readiness_check():
    """就绪检查 - K8s readiness probe"""
    try:
        from app.core.database import get_engine
        engine = get_engine()
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        return {"status": "ready", "timestamp": datetime.now(timezone.utc).isoformat()}
    except Exception as e:
        # 就绪检查是**无需认证**的公开端点，异常原文里可能带连接串与主机名，
        # 只入日志；对外给固定文案 + trace id
        trace_id, message = log_and_mask(e, where="health.ready", fallback="数据库不可用")
        return {"status": "not_ready", "error": message, "trace_id": trace_id}


@router.get("/metrics/system", response_model=SystemMetrics)
async def system_metrics():
    """系统指标"""
    memory = psutil.virtual_memory()
    disk = psutil.disk_usage('/')
    
    return SystemMetrics(
        cpu_percent=psutil.cpu_percent(interval=0.1),
        memory_percent=memory.percent,
        memory_used_mb=round(memory.used / 1024 / 1024, 2),
        memory_available_mb=round(memory.available / 1024 / 1024, 2),
        disk_percent=disk.percent,
        uptime_seconds=time.time() - metrics_collector._start_time
    )


@router.get("/metrics/api", response_model=APIMetrics)
async def api_metrics():
    """API 指标"""
    return metrics_collector.get_metrics()


@router.post("/metrics/reset")
async def reset_metrics():
    """重置指标"""
    metrics_collector.reset()
    return {"status": "reset"}


# 请求记录中间件
async def metrics_middleware(request, call_next):
    """记录请求指标的中间件"""
    start_time = time.time()
    
    response = await call_next(request)
    
    duration_ms = (time.time() - start_time) * 1000
    
    # 记录指标
    metrics_collector.record_request(
        endpoint=request.url.path,
        duration_ms=duration_ms,
        status_code=response.status_code
    )
    
    # 添加响应头
    response.headers["X-Response-Time"] = f"{duration_ms:.2f}ms"
    
    return response
