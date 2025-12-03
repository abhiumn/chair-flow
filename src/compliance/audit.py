"""Audit logging for compliance tracking."""

import json
import uuid
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Callable


class AuditLevel(str, Enum):
    """Audit event severity levels."""

    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"


@dataclass
class AuditEvent:
    """Represents an auditable event in the system."""

    action: str
    actor: str
    resource: str
    level: AuditLevel = AuditLevel.INFO
    event_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    outcome: str = "success"
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Convert event to dictionary for serialization."""
        data = asdict(self)
        data["level"] = self.level.value
        return data

    def to_json(self) -> str:
        """Convert event to JSON string."""
        return json.dumps(self.to_dict(), indent=2)


class AuditLogger:
    """
    Audit logger for compliance events.

    Provides immutable audit trail for all system activities.
    """

    def __init__(
        self,
        service_name: str,
        handlers: list[Callable[[AuditEvent], None]] | None = None,
    ):
        self.service_name = service_name
        self._handlers: list[Callable[[AuditEvent], None]] = handlers or []
        self._events: list[AuditEvent] = []

    def add_handler(self, handler: Callable[[AuditEvent], None]) -> None:
        """Add a handler to process audit events."""
        self._handlers.append(handler)

    def log(
        self,
        action: str,
        actor: str,
        resource: str,
        level: AuditLevel = AuditLevel.INFO,
        outcome: str = "success",
        **metadata: Any,
    ) -> AuditEvent:
        """
        Log an audit event.

        Args:
            action: The action being performed (e.g., "read", "write", "delete")
            actor: The entity performing the action (user ID, service name)
            resource: The resource being accessed
            level: Severity level of the event
            outcome: Result of the action ("success" or "failure")
            **metadata: Additional context for the event

        Returns:
            The created AuditEvent
        """
        event = AuditEvent(
            action=action,
            actor=actor,
            resource=resource,
            level=level,
            outcome=outcome,
            metadata={"service": self.service_name, **metadata},
        )

        # Store event (in production, this would go to persistent storage)
        self._events.append(event)

        # Dispatch to all handlers
        for handler in self._handlers:
            handler(event)

        return event

    def log_access(self, actor: str, resource: str, **metadata: Any) -> AuditEvent:
        """Log a resource access event."""
        return self.log("access", actor, resource, AuditLevel.INFO, **metadata)

    def log_modification(
        self, actor: str, resource: str, **metadata: Any
    ) -> AuditEvent:
        """Log a resource modification event."""
        return self.log("modify", actor, resource, AuditLevel.WARNING, **metadata)

    def log_deletion(self, actor: str, resource: str, **metadata: Any) -> AuditEvent:
        """Log a resource deletion event."""
        return self.log("delete", actor, resource, AuditLevel.CRITICAL, **metadata)

    def log_authentication(
        self, actor: str, outcome: str = "success", **metadata: Any
    ) -> AuditEvent:
        """Log an authentication event."""
        level = AuditLevel.INFO if outcome == "success" else AuditLevel.WARNING
        return self.log("authenticate", actor, "auth_system", level, outcome, **metadata)

    def get_events(
        self,
        actor: str | None = None,
        resource: str | None = None,
        level: AuditLevel | None = None,
    ) -> list[AuditEvent]:
        """Query stored audit events with optional filters."""
        events = self._events

        if actor:
            events = [e for e in events if e.actor == actor]
        if resource:
            events = [e for e in events if e.resource == resource]
        if level:
            events = [e for e in events if e.level == level]

        return events


# Default console handler for audit events
def console_audit_handler(event: AuditEvent) -> None:
    """Print audit events to console in JSON format."""
    print(f"[AUDIT] {event.to_json()}")
