# chair-flow

A barebones Python framework for compliance and observability.

## Features

### Compliance Module

- **Audit Logging**: Immutable audit trail for all system activities
- **Policy Engine**: Rule-based policy enforcement with RBAC, rate limiting, and time restrictions
- **Data Classification**: Automatic detection and masking of sensitive data (PII, PHI, PCI)

### Observability Module

- **Metrics**: Counters, gauges, and histograms for application metrics
- **Tracing**: Distributed tracing with context propagation
- **Structured Logging**: JSON-formatted logs with context binding

## Installation

```bash
pip install -e .
```

Or install dependencies directly:

```bash
pip install -r requirements.txt
```

## Quick Start

### Audit Logging

```python
from src.compliance import AuditLogger, console_audit_handler

audit = AuditLogger("my-service", handlers=[console_audit_handler])

# Log events
audit.log_access("user@example.com", "/api/data")
audit.log_modification("admin@example.com", "/api/users/123", changes={"role": "admin"})
```

### Policy Enforcement

```python
from src.compliance import PolicyEngine
from src.compliance.policy import create_role_policy

engine = PolicyEngine()
engine.add_policy(create_role_policy("admin-delete", ["admin"], "delete"))

# Evaluate request
result, matched = engine.evaluate({
    "action": "delete",
    "roles": ["user"],
})
# result == PolicyResult.DENY
```

### Data Classification

```python
from src.compliance import DataClassifier

classifier = DataClassifier()

result = classifier.classify("Contact: john@example.com, SSN: 123-45-6789")
print(result.sensitivity)  # DataSensitivity.PII
print(classifier.mask_sensitive("SSN: 123-45-6789"))  # "SSN: 12*****89"
```

### Metrics Collection

```python
from src.observability import MetricsCollector

metrics = MetricsCollector("my-service")

counter = metrics.counter("requests_total", "Total requests")
counter.inc()

histogram = metrics.histogram("request_duration_seconds", "Request duration")
with histogram.time():
    process_request()
```

### Distributed Tracing

```python
from src.observability import Tracer, SpanKind

tracer = Tracer("my-service")

with tracer.span("handle_request", SpanKind.SERVER) as span:
    span.set_attribute("http.method", "GET")

    with tracer.span("db.query", SpanKind.CLIENT) as db_span:
        db_span.set_attribute("db.statement", "SELECT * FROM users")
        execute_query()
```

### Structured Logging

```python
from src.observability import StructuredLogger, LogLevel

logger = StructuredLogger("my.app", level=LogLevel.INFO)
logger = logger.bind(service="api", version="1.0")

logger.info("Request received", path="/api/users", method="GET")
# Output: {"timestamp": "...", "level": "INFO", "message": "Request received", ...}
```

## Running the Demo

```bash
python examples/demo.py
```

## Project Structure

```
chair-flow/
├── src/
│   ├── compliance/
│   │   ├── __init__.py
│   │   ├── audit.py              # Audit logging
│   │   ├── policy.py             # Policy engine
│   │   └── data_classification.py # Data classification
│   └── observability/
│       ├── __init__.py
│       ├── metrics.py            # Metrics collection
│       ├── tracing.py            # Distributed tracing
│       └── logging.py            # Structured logging
├── examples/
│   └── demo.py                   # Demo application
├── requirements.txt
├── pyproject.toml
└── README.md
```

## License

MIT
