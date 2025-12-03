"""Data classification for compliance and sensitivity tagging."""

import re
from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class DataSensitivity(str, Enum):
    """Data sensitivity levels following common compliance frameworks."""

    PUBLIC = "public"
    INTERNAL = "internal"
    CONFIDENTIAL = "confidential"
    RESTRICTED = "restricted"
    PII = "pii"  # Personally Identifiable Information
    PHI = "phi"  # Protected Health Information
    PCI = "pci"  # Payment Card Industry data


@dataclass
class ClassificationResult:
    """Result of data classification."""

    sensitivity: DataSensitivity
    confidence: float
    matched_patterns: list[str]
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class ClassificationPattern:
    """Pattern for detecting sensitive data."""

    name: str
    pattern: str
    sensitivity: DataSensitivity
    description: str = ""


class DataClassifier:
    """
    Classifier for detecting and tagging sensitive data.

    Supports pattern-based detection for PII, PHI, PCI, and custom patterns.
    """

    # Built-in patterns for common sensitive data types
    DEFAULT_PATTERNS = [
        ClassificationPattern(
            name="email",
            pattern=r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}",
            sensitivity=DataSensitivity.PII,
            description="Email address",
        ),
        ClassificationPattern(
            name="ssn",
            pattern=r"\b\d{3}-\d{2}-\d{4}\b",
            sensitivity=DataSensitivity.PII,
            description="Social Security Number (US)",
        ),
        ClassificationPattern(
            name="phone",
            pattern=r"\b\d{3}[-.]?\d{3}[-.]?\d{4}\b",
            sensitivity=DataSensitivity.PII,
            description="Phone number",
        ),
        ClassificationPattern(
            name="credit_card",
            pattern=r"\b(?:\d{4}[-\s]?){3}\d{4}\b",
            sensitivity=DataSensitivity.PCI,
            description="Credit card number",
        ),
        ClassificationPattern(
            name="ip_address",
            pattern=r"\b(?:\d{1,3}\.){3}\d{1,3}\b",
            sensitivity=DataSensitivity.INTERNAL,
            description="IP address",
        ),
        ClassificationPattern(
            name="api_key",
            pattern=r"\b(?:api[_-]?key|apikey)[=:\s]+['\"]?[\w-]{20,}['\"]?",
            sensitivity=DataSensitivity.RESTRICTED,
            description="API key",
        ),
        ClassificationPattern(
            name="password",
            pattern=r"\b(?:password|passwd|pwd)[=:\s]+['\"]?[^\s'\"]{8,}['\"]?",
            sensitivity=DataSensitivity.RESTRICTED,
            description="Password field",
        ),
        ClassificationPattern(
            name="medical_record",
            pattern=r"\b(?:MRN|medical\s*record|patient\s*id)[=:\s#]+\w+",
            sensitivity=DataSensitivity.PHI,
            description="Medical record identifier",
        ),
    ]

    def __init__(self, include_defaults: bool = True):
        self._patterns: list[ClassificationPattern] = []
        if include_defaults:
            self._patterns.extend(self.DEFAULT_PATTERNS)

    def add_pattern(self, pattern: ClassificationPattern) -> None:
        """Add a custom classification pattern."""
        self._patterns.append(pattern)

    def classify(self, data: str) -> ClassificationResult:
        """
        Classify a string of data for sensitivity.

        Args:
            data: The data to classify

        Returns:
            ClassificationResult with the highest sensitivity level found
        """
        matched: list[str] = []
        highest_sensitivity = DataSensitivity.PUBLIC

        # Priority order for sensitivity levels
        sensitivity_priority = {
            DataSensitivity.PUBLIC: 0,
            DataSensitivity.INTERNAL: 1,
            DataSensitivity.CONFIDENTIAL: 2,
            DataSensitivity.PII: 3,
            DataSensitivity.PHI: 4,
            DataSensitivity.PCI: 4,
            DataSensitivity.RESTRICTED: 5,
        }

        for pattern in self._patterns:
            if re.search(pattern.pattern, data, re.IGNORECASE):
                matched.append(pattern.name)
                if sensitivity_priority.get(
                    pattern.sensitivity, 0
                ) > sensitivity_priority.get(highest_sensitivity, 0):
                    highest_sensitivity = pattern.sensitivity

        confidence = min(1.0, len(matched) * 0.3 + 0.4) if matched else 0.0

        return ClassificationResult(
            sensitivity=highest_sensitivity,
            confidence=confidence,
            matched_patterns=matched,
        )

    def classify_dict(
        self, data: dict[str, Any], recursive: bool = True
    ) -> dict[str, ClassificationResult]:
        """
        Classify all string values in a dictionary.

        Args:
            data: Dictionary to classify
            recursive: Whether to classify nested dictionaries

        Returns:
            Dictionary mapping field paths to their classification results
        """
        results: dict[str, ClassificationResult] = {}

        def process_value(value: Any, path: str) -> None:
            if isinstance(value, str):
                result = self.classify(value)
                if result.matched_patterns:
                    results[path] = result
            elif isinstance(value, dict) and recursive:
                for k, v in value.items():
                    process_value(v, f"{path}.{k}" if path else k)
            elif isinstance(value, list) and recursive:
                for i, item in enumerate(value):
                    process_value(item, f"{path}[{i}]")

        process_value(data, "")
        return results

    def mask_sensitive(self, data: str, mask_char: str = "*") -> str:
        """
        Mask sensitive data in a string.

        Args:
            data: The data to mask
            mask_char: Character to use for masking

        Returns:
            String with sensitive data masked
        """
        result = data

        for pattern in self._patterns:
            if pattern.sensitivity in (
                DataSensitivity.PII,
                DataSensitivity.PHI,
                DataSensitivity.PCI,
                DataSensitivity.RESTRICTED,
            ):

                def mask_match(match: re.Match) -> str:
                    matched_text = match.group(0)
                    # Keep first and last 2 characters visible
                    if len(matched_text) > 6:
                        return (
                            matched_text[:2]
                            + mask_char * (len(matched_text) - 4)
                            + matched_text[-2:]
                        )
                    return mask_char * len(matched_text)

                result = re.sub(pattern.pattern, mask_match, result, flags=re.IGNORECASE)

        return result

    def get_patterns(
        self, sensitivity: DataSensitivity | None = None
    ) -> list[ClassificationPattern]:
        """List registered patterns, optionally filtered by sensitivity."""
        if sensitivity:
            return [p for p in self._patterns if p.sensitivity == sensitivity]
        return list(self._patterns)
