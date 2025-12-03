"""Metrics collection for observability."""

import time
from dataclasses import dataclass, field
from typing import Any, Callable


@dataclass
class Counter:
    """A monotonically increasing counter metric."""

    name: str
    description: str
    labels: dict[str, str] = field(default_factory=dict)
    _value: float = field(default=0.0, repr=False)

    def inc(self, value: float = 1.0) -> None:
        """Increment the counter by the given value."""
        if value < 0:
            raise ValueError("Counter can only be incremented by non-negative values")
        self._value += value

    def get(self) -> float:
        """Get the current counter value."""
        return self._value

    def reset(self) -> None:
        """Reset the counter to zero."""
        self._value = 0.0


@dataclass
class Gauge:
    """A metric that can go up and down."""

    name: str
    description: str
    labels: dict[str, str] = field(default_factory=dict)
    _value: float = field(default=0.0, repr=False)

    def set(self, value: float) -> None:
        """Set the gauge to the given value."""
        self._value = value

    def inc(self, value: float = 1.0) -> None:
        """Increment the gauge by the given value."""
        self._value += value

    def dec(self, value: float = 1.0) -> None:
        """Decrement the gauge by the given value."""
        self._value -= value

    def get(self) -> float:
        """Get the current gauge value."""
        return self._value


@dataclass
class Histogram:
    """A metric that samples observations and counts them in buckets."""

    name: str
    description: str
    buckets: tuple[float, ...] = (0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0)
    labels: dict[str, str] = field(default_factory=dict)
    _observations: list[float] = field(default_factory=list, repr=False)
    _sum: float = field(default=0.0, repr=False)
    _count: int = field(default=0, repr=False)

    def observe(self, value: float) -> None:
        """Record an observation."""
        self._observations.append(value)
        self._sum += value
        self._count += 1

    def get_bucket_counts(self) -> dict[float, int]:
        """Get the count of observations per bucket."""
        bucket_counts = {b: 0 for b in self.buckets}
        bucket_counts[float("inf")] = 0

        for obs in self._observations:
            for bucket in self.buckets:
                if obs <= bucket:
                    bucket_counts[bucket] += 1
                    break
            else:
                bucket_counts[float("inf")] += 1

        return bucket_counts

    def get_sum(self) -> float:
        """Get the sum of all observations."""
        return self._sum

    def get_count(self) -> int:
        """Get the total count of observations."""
        return self._count

    def time(self) -> "HistogramTimer":
        """Return a context manager for timing operations."""
        return HistogramTimer(self)


class HistogramTimer:
    """Context manager for timing operations with a histogram."""

    def __init__(self, histogram: Histogram):
        self.histogram = histogram
        self.start_time: float = 0.0

    def __enter__(self) -> "HistogramTimer":
        self.start_time = time.perf_counter()
        return self

    def __exit__(self, *args: Any) -> None:
        elapsed = time.perf_counter() - self.start_time
        self.histogram.observe(elapsed)


class MetricsCollector:
    """
    Central collector for all application metrics.

    Provides a unified interface for creating and managing metrics.
    """

    def __init__(self, service_name: str):
        self.service_name = service_name
        self._counters: dict[str, Counter] = {}
        self._gauges: dict[str, Gauge] = {}
        self._histograms: dict[str, Histogram] = {}
        self._exporters: list[Callable[["MetricsCollector"], None]] = []

    def counter(
        self,
        name: str,
        description: str = "",
        labels: dict[str, str] | None = None,
    ) -> Counter:
        """Get or create a counter metric."""
        key = self._make_key(name, labels)
        if key not in self._counters:
            self._counters[key] = Counter(
                name=name,
                description=description,
                labels=labels or {},
            )
        return self._counters[key]

    def gauge(
        self,
        name: str,
        description: str = "",
        labels: dict[str, str] | None = None,
    ) -> Gauge:
        """Get or create a gauge metric."""
        key = self._make_key(name, labels)
        if key not in self._gauges:
            self._gauges[key] = Gauge(
                name=name,
                description=description,
                labels=labels or {},
            )
        return self._gauges[key]

    def histogram(
        self,
        name: str,
        description: str = "",
        buckets: tuple[float, ...] | None = None,
        labels: dict[str, str] | None = None,
    ) -> Histogram:
        """Get or create a histogram metric."""
        key = self._make_key(name, labels)
        if key not in self._histograms:
            self._histograms[key] = Histogram(
                name=name,
                description=description,
                buckets=buckets or Histogram.buckets,
                labels=labels or {},
            )
        return self._histograms[key]

    def add_exporter(self, exporter: Callable[["MetricsCollector"], None]) -> None:
        """Add an exporter function that will be called on export."""
        self._exporters.append(exporter)

    def export(self) -> dict[str, Any]:
        """
        Export all metrics as a dictionary.

        Also triggers all registered exporters.
        """
        # Trigger exporters
        for exporter in self._exporters:
            exporter(self)

        return {
            "service": self.service_name,
            "timestamp": time.time(),
            "counters": {
                k: {"value": v.get(), "labels": v.labels, "description": v.description}
                for k, v in self._counters.items()
            },
            "gauges": {
                k: {"value": v.get(), "labels": v.labels, "description": v.description}
                for k, v in self._gauges.items()
            },
            "histograms": {
                k: {
                    "sum": v.get_sum(),
                    "count": v.get_count(),
                    "buckets": v.get_bucket_counts(),
                    "labels": v.labels,
                    "description": v.description,
                }
                for k, v in self._histograms.items()
            },
        }

    def _make_key(self, name: str, labels: dict[str, str] | None) -> str:
        """Create a unique key for a metric based on name and labels."""
        if not labels:
            return name
        label_str = ",".join(f"{k}={v}" for k, v in sorted(labels.items()))
        return f"{name}{{{label_str}}}"


# Common pre-built metrics
def create_http_metrics(collector: MetricsCollector) -> dict[str, Any]:
    """Create standard HTTP metrics."""
    return {
        "requests_total": collector.counter(
            "http_requests_total",
            "Total number of HTTP requests",
        ),
        "request_duration": collector.histogram(
            "http_request_duration_seconds",
            "HTTP request duration in seconds",
            buckets=(0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0),
        ),
        "requests_in_progress": collector.gauge(
            "http_requests_in_progress",
            "Number of HTTP requests currently in progress",
        ),
    }
