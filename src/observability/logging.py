"""Structured logging for observability."""

import json
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import IntEnum
from typing import Any, Callable, TextIO


class LogLevel(IntEnum):
    """Log severity levels."""

    DEBUG = 10
    INFO = 20
    WARNING = 30
    ERROR = 40
    CRITICAL = 50


@dataclass
class LogRecord:
    """Represents a single log entry."""

    level: LogLevel
    message: str
    logger_name: str
    timestamp: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    context: dict[str, Any] = field(default_factory=dict)
    exception: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """Convert log record to dictionary."""
        data = {
            "timestamp": self.timestamp,
            "level": self.level.name,
            "logger": self.logger_name,
            "message": self.message,
        }

        if self.context:
            data["context"] = self.context

        if self.exception:
            data["exception"] = self.exception

        return data

    def to_json(self) -> str:
        """Convert log record to JSON string."""
        return json.dumps(self.to_dict())


class StructuredLogger:
    """
    Structured logger with context binding and JSON output.

    Provides a modern logging interface with support for structured
    context that is automatically included in all log entries.
    """

    def __init__(
        self,
        name: str,
        level: LogLevel = LogLevel.INFO,
        output: TextIO | None = None,
        processors: list[Callable[[LogRecord], LogRecord]] | None = None,
    ):
        self.name = name
        self.level = level
        self.output = output or sys.stdout
        self._context: dict[str, Any] = {}
        self._processors = processors or []

    def bind(self, **context: Any) -> "StructuredLogger":
        """
        Create a new logger with additional bound context.

        Args:
            **context: Key-value pairs to add to log context

        Returns:
            New logger instance with merged context
        """
        new_logger = StructuredLogger(
            name=self.name,
            level=self.level,
            output=self.output,
            processors=self._processors.copy(),
        )
        new_logger._context = {**self._context, **context}
        return new_logger

    def unbind(self, *keys: str) -> "StructuredLogger":
        """
        Create a new logger with specified context keys removed.

        Args:
            *keys: Keys to remove from context

        Returns:
            New logger instance with reduced context
        """
        new_logger = StructuredLogger(
            name=self.name,
            level=self.level,
            output=self.output,
            processors=self._processors.copy(),
        )
        new_logger._context = {k: v for k, v in self._context.items() if k not in keys}
        return new_logger

    def add_processor(self, processor: Callable[[LogRecord], LogRecord]) -> None:
        """Add a log processor that will be applied to all records."""
        self._processors.append(processor)

    def _log(
        self,
        level: LogLevel,
        message: str,
        exception: str | None = None,
        **kwargs: Any,
    ) -> None:
        """Internal logging method."""
        if level < self.level:
            return

        # Merge bound context with call-specific context
        context = {**self._context, **kwargs}

        record = LogRecord(
            level=level,
            message=message,
            logger_name=self.name,
            context=context,
            exception=exception,
        )

        # Apply processors
        for processor in self._processors:
            record = processor(record)

        # Output the log
        self.output.write(record.to_json() + "\n")
        self.output.flush()

    def debug(self, message: str, **kwargs: Any) -> None:
        """Log a debug message."""
        self._log(LogLevel.DEBUG, message, **kwargs)

    def info(self, message: str, **kwargs: Any) -> None:
        """Log an info message."""
        self._log(LogLevel.INFO, message, **kwargs)

    def warning(self, message: str, **kwargs: Any) -> None:
        """Log a warning message."""
        self._log(LogLevel.WARNING, message, **kwargs)

    def error(self, message: str, exception: Exception | None = None, **kwargs: Any) -> None:
        """Log an error message."""
        exc_str = None
        if exception:
            exc_str = f"{type(exception).__name__}: {exception}"
        self._log(LogLevel.ERROR, message, exception=exc_str, **kwargs)

    def critical(self, message: str, exception: Exception | None = None, **kwargs: Any) -> None:
        """Log a critical message."""
        exc_str = None
        if exception:
            exc_str = f"{type(exception).__name__}: {exception}"
        self._log(LogLevel.CRITICAL, message, exception=exc_str, **kwargs)

    def exception(self, message: str, exception: Exception, **kwargs: Any) -> None:
        """Log an exception with traceback."""
        import traceback

        tb = "".join(traceback.format_exception(type(exception), exception, exception.__traceback__))
        self._log(LogLevel.ERROR, message, exception=tb, **kwargs)


# Common log processors
def add_timestamp_processor(record: LogRecord) -> LogRecord:
    """Processor that ensures timestamp is present."""
    if not record.timestamp:
        record.timestamp = datetime.now(timezone.utc).isoformat()
    return record


def add_hostname_processor(record: LogRecord) -> LogRecord:
    """Processor that adds hostname to context."""
    import socket

    record.context["hostname"] = socket.gethostname()
    return record


def timing_processor(record: LogRecord) -> LogRecord:
    """Processor that adds processing time."""
    record.context["logged_at_unix"] = time.time()
    return record


# Factory for creating pre-configured loggers
def create_logger(
    name: str,
    level: LogLevel = LogLevel.INFO,
    include_hostname: bool = True,
) -> StructuredLogger:
    """
    Create a pre-configured structured logger.

    Args:
        name: Logger name (usually the module name)
        level: Minimum log level to output
        include_hostname: Whether to include hostname in logs

    Returns:
        Configured StructuredLogger instance
    """
    logger = StructuredLogger(name=name, level=level)
    logger.add_processor(add_timestamp_processor)

    if include_hostname:
        logger.add_processor(add_hostname_processor)

    return logger
