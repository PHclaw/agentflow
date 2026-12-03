"""指标收集器测试：聚合正确性、窗口过期与内存有界。"""
from types import SimpleNamespace

import pytest

import app.core.monitoring as monitoring


class TestMetricsCollector:
    def test_get_metrics_aggregates_requests(self, monkeypatch):
        now = 1_700_000_000.0
        monkeypatch.setattr(monitoring, "time", SimpleNamespace(time=lambda: now))

        collector = monitoring.MetricsCollector()
        collector.record_request("/a", 10, 200)
        collector.record_request("/a", 30, 500)
        collector.record_request("/b", 20, 200)

        metrics = collector.get_metrics()
        assert metrics.total_requests == 3
        assert metrics.requests_last_hour == 3
        assert metrics.avg_response_time_ms == 20.0
        assert metrics.error_rate == pytest.approx(0.3333)

        assert metrics.endpoint_stats["/a"] == {
            "count": 2,
            "avg_time_ms": 20.0,
            "min_time_ms": 10.0,
            "max_time_ms": 30.0,
            "errors": 1,
        }
        assert metrics.endpoint_stats["/b"]["count"] == 1
        assert metrics.endpoint_stats["/b"]["errors"] == 0

    def test_bucket_count_is_bounded(self, monkeypatch):
        """跨 200 分钟写入后，只保留最近 60 个桶，不再无限增长。"""
        base = 1_700_000_000
        values = [base + i * 60 for i in range(201)]
        index = 0

        def fake_time() -> float:
            nonlocal index
            value = values[index]
            index += 1
            return value

        monkeypatch.setattr(monitoring, "time", SimpleNamespace(time=fake_time))

        collector = monitoring.MetricsCollector()
        for _ in range(200):
            collector.record_request("/x", 1, 200)

        assert len(collector._buckets) == collector._WINDOW_BUCKETS == 60
        assert collector.get_metrics().total_requests == 60

    def test_old_buckets_expire(self, monkeypatch):
        """超过一小时的桶不再计入指标。"""
        base = 1_700_000_000
        values = iter([base, base, base + 61 * 60])
        monkeypatch.setattr(
            monitoring, "time", SimpleNamespace(time=lambda: next(values))
        )

        collector = monitoring.MetricsCollector()
        collector.record_request("/old", 5, 200)
        collector.record_request("/new", 7, 200)

        metrics = collector.get_metrics()
        assert metrics.total_requests == 1
        assert list(metrics.endpoint_stats) == ["/new"]
        assert metrics.avg_response_time_ms == 7.0

    def test_reset_clears_all_buckets(self):
        collector = monitoring.MetricsCollector()
        collector.record_request("/x", 1, 200)
        collector.reset()

        metrics = collector.get_metrics()
        assert metrics.total_requests == 0
        assert metrics.endpoint_stats == {}
