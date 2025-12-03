"""Distributed tracing for observability."""

import time
import uuid
from contextlib import contextmanager
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Generator


class SpanKind(str, Enum):
    """The type of span."""

    INTERNAL = "internal"
    SERVER = "server"
    CLIENT = "client"
    PRODUCER = "producer"
    CONSUMER = "consumer"


class SpanStatus(str, Enum):
    """Status of a span."""

    UNSET = "unset"
    OK = "ok"
    ERROR = "error"


@dataclass
class SpanContext:
    """Context for trace propagation."""

    trace_id: str
    span_id: str
    parent_span_id: str | None = None
    baggage: dict[str, str] = field(default_factory=dict)

    def to_headers(self) -> dict[str, str]:
        """Convert context to HTTP headers for propagation."""
        headers = {
            "traceparent": f"00-{self.trace_id}-{self.span_id}-01",
        }
        if self.baggage:
            headers["baggage"] = ",".join(f"{k}={v}" for k, v in self.baggage.items())
        return headers

    @classmethod
    def from_headers(cls, headers: dict[str, str]) -> "SpanContext | None":
        """Parse context from HTTP headers."""
        traceparent = headers.get("traceparent")
        if not traceparent:
            return None

        parts = traceparent.split("-")
        if len(parts) < 4:
            return None

        trace_id = parts[1]
        span_id = parts[2]

        baggage = {}
        if "baggage" in headers:
            for item in headers["baggage"].split(","):
                if "=" in item:
                    k, v = item.split("=", 1)
                    baggage[k.strip()] = v.strip()

        return cls(
            trace_id=trace_id,
            span_id=span_id,
            baggage=baggage,
        )


@dataclass
class Span:
    """Represents a single operation within a trace."""

    name: str
    context: SpanContext
    kind: SpanKind = SpanKind.INTERNAL
    start_time: float = field(default_factory=time.time)
    end_time: float | None = None
    status: SpanStatus = SpanStatus.UNSET
    attributes: dict[str, Any] = field(default_factory=dict)
    events: list[dict[str, Any]] = field(default_factory=list)

    def set_attribute(self, key: str, value: Any) -> None:
        """Set an attribute on the span."""
        self.attributes[key] = value

    def add_event(self, name: str, attributes: dict[str, Any] | None = None) -> None:
        """Add an event to the span."""
        self.events.append({
            "name": name,
            "timestamp": time.time(),
            "attributes": attributes or {},
        })

    def set_status(self, status: SpanStatus, description: str | None = None) -> None:
        """Set the status of the span."""
        self.status = status
        if description:
            self.attributes["status_description"] = description

    def end(self) -> None:
        """End the span."""
        self.end_time = time.time()

    def duration_ms(self) -> float | None:
        """Get span duration in milliseconds."""
        if self.end_time is None:
            return None
        return (self.end_time - self.start_time) * 1000

    def to_dict(self) -> dict[str, Any]:
        """Convert span to dictionary for export."""
        return {
            "name": self.name,
            "trace_id": self.context.trace_id,
            "span_id": self.context.span_id,
            "parent_span_id": self.context.parent_span_id,
            "kind": self.kind.value,
            "start_time": self.start_time,
            "end_time": self.end_time,
            "duration_ms": self.duration_ms(),
            "status": self.status.value,
            "attributes": self.attributes,
            "events": self.events,
        }


class Tracer:
    """
    Tracer for creating and managing distributed traces.

    Provides a simple interface for creating spans and propagating context.
    """

    def __init__(self, service_name: str):
        self.service_name = service_name
        self._active_span: Span | None = None
        self._spans: list[Span] = []
        self._exporters: list[Any] = []

    def _generate_id(self, length: int = 16) -> str:
        """Generate a random hex ID."""
        return uuid.uuid4().hex[:length]

    def start_span(
        self,
        name: str,
        kind: SpanKind = SpanKind.INTERNAL,
        parent_context: SpanContext | None = None,
        attributes: dict[str, Any] | None = None,
    ) -> Span:
        """
        Start a new span.

        Args:
            name: Name of the span
            kind: The kind of span
            parent_context: Optional parent context for trace propagation
            attributes: Initial attributes to set on the span

        Returns:
            The created Span
        """
        # Determine trace context
        if parent_context:
            trace_id = parent_context.trace_id
            parent_span_id = parent_context.span_id
        elif self._active_span:
            trace_id = self._active_span.context.trace_id
            parent_span_id = self._active_span.context.span_id
        else:
            trace_id = self._generate_id(32)
            parent_span_id = None

        context = SpanContext(
            trace_id=trace_id,
            span_id=self._generate_id(16),
            parent_span_id=parent_span_id,
        )

        span = Span(
            name=name,
            context=context,
            kind=kind,
            attributes={"service.name": self.service_name, **(attributes or {})},
        )

        self._active_span = span
        return span

    def end_span(self, span: Span) -> None:
        """End a span and record it."""
        span.end()
        self._spans.append(span)

        # Export to all registered exporters
        for exporter in self._exporters:
            exporter(span)

        # Reset active span to parent if exists
        if span.context.parent_span_id:
            # Find parent span
            for s in reversed(self._spans):
                if s.context.span_id == span.context.parent_span_id:
                    self._active_span = s
                    break
        else:
            self._active_span = None

    @contextmanager
    def span(
        self,
        name: str,
        kind: SpanKind = SpanKind.INTERNAL,
        attributes: dict[str, Any] | None = None,
    ) -> Generator[Span, None, None]:
        """
        Context manager for creating and managing spans.

        Example:
            with tracer.span("process_request") as span:
                span.set_attribute("user_id", user.id)
                process_request()
        """
        span = self.start_span(name, kind, attributes=attributes)
        try:
            yield span
            span.set_status(SpanStatus.OK)
        except Exception as e:
            span.set_status(SpanStatus.ERROR, str(e))
            span.set_attribute("error.type", type(e).__name__)
            span.set_attribute("error.message", str(e))
            raise
        finally:
            self.end_span(span)

    def get_active_span(self) -> Span | None:
        """Get the currently active span."""
        return self._active_span

    def add_exporter(self, exporter: Any) -> None:
        """Add a span exporter."""
        self._exporters.append(exporter)

    def get_recorded_spans(self) -> list[Span]:
        """Get all recorded spans."""
        return list(self._spans)

    def inject_context(self, headers: dict[str, str]) -> dict[str, str]:
        """Inject the current trace context into headers."""
        if self._active_span:
            headers.update(self._active_span.context.to_headers())
        return headers

    def extract_context(self, headers: dict[str, str]) -> SpanContext | None:
        """Extract trace context from headers."""
        return SpanContext.from_headers(headers)


# Console exporter for development
def console_span_exporter(span: Span) -> None:
    """Export spans to console for debugging."""
    import json

    print(f"[TRACE] {json.dumps(span.to_dict(), indent=2)}")
