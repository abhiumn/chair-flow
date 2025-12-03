#!/usr/bin/env python3
"""
Demo: Compliance and Observability in Action

This example demonstrates how to use the chair-flow framework
for implementing compliance controls and observability in your application.
"""

import sys
from pathlib import Path

# Add src to path for running the example directly
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from compliance import (
    AuditLogger,
    AuditLevel,
    PolicyEngine,
    PolicyResult,
    DataClassifier,
    DataSensitivity,
    console_audit_handler,
)
from compliance.policy import create_role_policy, create_rate_limit_policy
from observability import (
    MetricsCollector,
    Tracer,
    SpanKind,
    StructuredLogger,
    LogLevel,
)
from observability.tracing import console_span_exporter


def demo_audit_logging() -> None:
    """Demonstrate audit logging capabilities."""
    print("\n" + "=" * 60)
    print("AUDIT LOGGING DEMO")
    print("=" * 60)

    # Create an audit logger with console output
    audit = AuditLogger("demo-service", handlers=[console_audit_handler])

    # Log various events
    audit.log_authentication("user@example.com", "success", ip_address="192.168.1.1")
    audit.log_access("user@example.com", "/api/users/123", method="GET")
    audit.log_modification("admin@example.com", "/api/users/123", changes={"role": "admin"})
    audit.log_deletion("admin@example.com", "/api/users/456", reason="User requested deletion")

    # Query events
    print("\n--- Query Results ---")
    admin_events = audit.get_events(actor="admin@example.com")
    print(f"Admin actions: {len(admin_events)}")

    critical_events = audit.get_events(level=AuditLevel.CRITICAL)
    print(f"Critical events: {len(critical_events)}")


def demo_policy_engine() -> None:
    """Demonstrate policy enforcement."""
    print("\n" + "=" * 60)
    print("POLICY ENGINE DEMO")
    print("=" * 60)

    engine = PolicyEngine()

    # Add some policies
    engine.add_policy(create_role_policy("admin-only-delete", ["admin"], "delete"))
    engine.add_policy(create_rate_limit_policy("rate-limit-api", max_requests=100))

    # Test policy evaluation
    test_cases = [
        {"action": "delete", "roles": ["user"], "resource": "/api/data"},
        {"action": "delete", "roles": ["admin"], "resource": "/api/data"},
        {"action": "read", "roles": ["user"], "request_count": 50},
        {"action": "read", "roles": ["user"], "request_count": 150},
    ]

    for ctx in test_cases:
        result, matched = engine.evaluate(ctx)
        print(f"\nContext: {ctx}")
        print(f"Result: {result.value}")
        if matched:
            print(f"Matched policies: {matched}")


def demo_data_classification() -> None:
    """Demonstrate data classification and masking."""
    print("\n" + "=" * 60)
    print("DATA CLASSIFICATION DEMO")
    print("=" * 60)

    classifier = DataClassifier()

    # Test data samples
    samples = [
        "Contact me at john.doe@example.com",
        "My SSN is 123-45-6789",
        "Card: 4111-1111-1111-1111",
        "Patient MRN: 12345678",
        "This is public information",
    ]

    print("\n--- Classification Results ---")
    for sample in samples:
        result = classifier.classify(sample)
        print(f"\nOriginal: {sample}")
        print(f"Sensitivity: {result.sensitivity.value}")
        print(f"Confidence: {result.confidence:.1%}")
        print(f"Patterns: {result.matched_patterns}")
        if result.matched_patterns:
            print(f"Masked: {classifier.mask_sensitive(sample)}")

    # Classify a dictionary
    print("\n--- Dictionary Classification ---")
    user_data = {
        "name": "John Doe",
        "email": "john@example.com",
        "phone": "555-123-4567",
        "address": {"city": "New York", "zip": "10001"},
    }

    field_results = classifier.classify_dict(user_data)
    for field_path, result in field_results.items():
        print(f"{field_path}: {result.sensitivity.value} ({result.matched_patterns})")


def demo_metrics() -> None:
    """Demonstrate metrics collection."""
    print("\n" + "=" * 60)
    print("METRICS DEMO")
    print("=" * 60)

    metrics = MetricsCollector("demo-service")

    # Create and use metrics
    request_counter = metrics.counter("http_requests_total", "Total HTTP requests")
    active_connections = metrics.gauge("active_connections", "Active connections")
    request_duration = metrics.histogram(
        "request_duration_seconds",
        "Request duration",
        buckets=(0.1, 0.25, 0.5, 1.0, 2.5),
    )

    # Simulate some activity
    for _ in range(10):
        request_counter.inc()

    active_connections.set(42)

    # Simulate request durations
    import random

    for _ in range(100):
        request_duration.observe(random.uniform(0.05, 1.5))

    # Export metrics
    print("\n--- Exported Metrics ---")
    import json

    exported = metrics.export()
    print(json.dumps(exported, indent=2, default=str))


def demo_tracing() -> None:
    """Demonstrate distributed tracing."""
    print("\n" + "=" * 60)
    print("TRACING DEMO")
    print("=" * 60)

    tracer = Tracer("demo-service")
    tracer.add_exporter(console_span_exporter)

    # Create a trace with nested spans
    with tracer.span("handle_request", SpanKind.SERVER, {"http.method": "GET"}) as parent:
        parent.set_attribute("http.url", "/api/users")

        # Nested database span
        with tracer.span("db.query", SpanKind.CLIENT) as db_span:
            db_span.set_attribute("db.system", "postgresql")
            db_span.set_attribute("db.statement", "SELECT * FROM users")
            db_span.add_event("query_started")
            # Simulate work
            import time

            time.sleep(0.01)
            db_span.add_event("query_completed", {"rows": 42})

        # Nested cache span
        with tracer.span("cache.get", SpanKind.CLIENT) as cache_span:
            cache_span.set_attribute("cache.type", "redis")
            cache_span.set_attribute("cache.hit", True)

        parent.set_attribute("http.status_code", 200)


def demo_structured_logging() -> None:
    """Demonstrate structured logging."""
    print("\n" + "=" * 60)
    print("STRUCTURED LOGGING DEMO")
    print("=" * 60)

    # Create a logger with bound context
    logger = StructuredLogger("demo.app", level=LogLevel.DEBUG)
    logger = logger.bind(environment="development", version="1.0.0")

    # Log with different levels
    logger.debug("Application starting", config_path="/etc/app/config.yaml")
    logger.info("Server listening", port=8080, host="0.0.0.0")
    logger.warning("High memory usage detected", memory_percent=85.5)

    # Log with request context
    request_logger = logger.bind(request_id="req-12345", user_id="user-789")
    request_logger.info("Processing request", path="/api/data")

    # Log an error
    try:
        raise ValueError("Invalid input parameter")
    except ValueError as e:
        logger.error("Request failed", exception=e, error_code="INVALID_INPUT")


def demo_integrated_example() -> None:
    """Demonstrate all components working together."""
    print("\n" + "=" * 60)
    print("INTEGRATED EXAMPLE")
    print("=" * 60)
    print("Simulating a request with full compliance and observability\n")

    # Initialize all components
    audit = AuditLogger("api-service")
    policy_engine = PolicyEngine()
    classifier = DataClassifier()
    metrics = MetricsCollector("api-service")
    tracer = Tracer("api-service")
    logger = StructuredLogger("api.handler", level=LogLevel.DEBUG)

    # Configure policies
    policy_engine.add_policy(create_role_policy("pii-access", ["admin", "support"], "read_pii"))

    # Create metrics
    requests = metrics.counter("api_requests_total")
    request_duration = metrics.histogram("api_request_duration_seconds")

    # Simulate a request
    request_context = {
        "user_id": "user-123",
        "roles": ["user"],
        "action": "read_pii",
        "resource": "/api/users/456",
    }

    # Start tracing
    with tracer.span("api.request", SpanKind.SERVER) as span:
        span.set_attribute("user.id", request_context["user_id"])
        requests.inc()

        # Log the request
        request_logger = logger.bind(
            user_id=request_context["user_id"],
            trace_id=span.context.trace_id,
        )
        request_logger.info("Request received", path=request_context["resource"])

        # Check policy
        result, matched = policy_engine.evaluate(request_context)
        request_logger.info("Policy evaluated", result=result.value)

        if result == PolicyResult.DENY:
            # Log policy violation
            request_logger.warning("Access denied by policy", policies=[p[0] for p in matched])
            audit.log(
                "policy_violation",
                request_context["user_id"],
                request_context["resource"],
                AuditLevel.WARNING,
                "failure",
                policy=matched[0][0] if matched else "unknown",
            )
            span.set_attribute("access.denied", True)
        else:
            # Simulate data access with classification
            sample_data = "User email: john@example.com, Phone: 555-123-4567"
            classification = classifier.classify(sample_data)

            if classification.sensitivity in (DataSensitivity.PII, DataSensitivity.PHI):
                # Mask sensitive data in logs
                masked = classifier.mask_sensitive(sample_data)
                request_logger.info("Returning sensitive data", masked_preview=masked[:50])

            audit.log_access(
                request_context["user_id"],
                request_context["resource"],
                data_sensitivity=classification.sensitivity.value,
            )
            span.set_attribute("data.sensitivity", classification.sensitivity.value)

    print("\n--- Final Metrics ---")
    import json

    print(json.dumps(metrics.export(), indent=2, default=str))


def main() -> None:
    """Run all demos."""
    print("=" * 60)
    print("CHAIR-FLOW: Compliance and Observability Framework")
    print("=" * 60)

    demo_audit_logging()
    demo_policy_engine()
    demo_data_classification()
    demo_metrics()
    demo_tracing()
    demo_structured_logging()
    demo_integrated_example()

    print("\n" + "=" * 60)
    print("All demos completed successfully!")
    print("=" * 60)


if __name__ == "__main__":
    main()
