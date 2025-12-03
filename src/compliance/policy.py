"""Policy engine for compliance rule enforcement."""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable


class PolicyResult(str, Enum):
    """Result of a policy evaluation."""

    ALLOW = "allow"
    DENY = "deny"
    WARN = "warn"


@dataclass
class Policy:
    """
    Represents a compliance policy rule.

    A policy defines conditions under which certain actions are allowed,
    denied, or flagged for review.
    """

    name: str
    description: str
    condition: Callable[[dict[str, Any]], bool]
    result_on_match: PolicyResult = PolicyResult.DENY
    priority: int = 100
    tags: list[str] = field(default_factory=list)

    def evaluate(self, context: dict[str, Any]) -> tuple[bool, PolicyResult]:
        """
        Evaluate the policy against the given context.

        Returns:
            Tuple of (matched, result) where matched indicates if the
            condition was met, and result is the policy outcome.
        """
        matched = self.condition(context)
        return matched, self.result_on_match if matched else PolicyResult.ALLOW


class PolicyEngine:
    """
    Engine for evaluating compliance policies.

    Supports multiple policies with priority-based evaluation.
    """

    def __init__(self):
        self._policies: list[Policy] = []

    def add_policy(self, policy: Policy) -> None:
        """Add a policy to the engine."""
        self._policies.append(policy)
        # Sort by priority (lower number = higher priority)
        self._policies.sort(key=lambda p: p.priority)

    def remove_policy(self, name: str) -> bool:
        """Remove a policy by name. Returns True if removed."""
        initial_count = len(self._policies)
        self._policies = [p for p in self._policies if p.name != name]
        return len(self._policies) < initial_count

    def evaluate(
        self, context: dict[str, Any]
    ) -> tuple[PolicyResult, list[tuple[str, PolicyResult]]]:
        """
        Evaluate all policies against the given context.

        Args:
            context: Dictionary containing request context
                    (actor, resource, action, etc.)

        Returns:
            Tuple of (final_result, matched_policies) where final_result
            is the most restrictive result, and matched_policies lists
            all policies that matched with their results.
        """
        matched_policies: list[tuple[str, PolicyResult]] = []
        final_result = PolicyResult.ALLOW

        for policy in self._policies:
            matched, result = policy.evaluate(context)
            if matched:
                matched_policies.append((policy.name, result))

                # DENY takes precedence over WARN, which takes precedence over ALLOW
                if result == PolicyResult.DENY:
                    final_result = PolicyResult.DENY
                elif result == PolicyResult.WARN and final_result != PolicyResult.DENY:
                    final_result = PolicyResult.WARN

        return final_result, matched_policies

    def check(self, context: dict[str, Any]) -> bool:
        """
        Simple check if an action is allowed.

        Returns True if the action is allowed (ALLOW or WARN), False if DENY.
        """
        result, _ = self.evaluate(context)
        return result != PolicyResult.DENY

    def list_policies(self, tag: str | None = None) -> list[Policy]:
        """List all registered policies, optionally filtered by tag."""
        if tag:
            return [p for p in self._policies if tag in p.tags]
        return list(self._policies)


# Common policy factory functions
def create_rate_limit_policy(
    name: str, max_requests: int, resource_pattern: str | None = None
) -> Policy:
    """Create a rate limiting policy."""

    def condition(ctx: dict[str, Any]) -> bool:
        request_count = ctx.get("request_count", 0)
        resource = ctx.get("resource", "")

        if resource_pattern and resource_pattern not in resource:
            return False

        return request_count > max_requests

    return Policy(
        name=name,
        description=f"Deny if request count exceeds {max_requests}",
        condition=condition,
        result_on_match=PolicyResult.DENY,
        priority=50,
        tags=["rate-limit", "security"],
    )


def create_role_policy(name: str, required_roles: list[str], action: str) -> Policy:
    """Create a role-based access control policy."""

    def condition(ctx: dict[str, Any]) -> bool:
        ctx_action = ctx.get("action", "")
        user_roles = ctx.get("roles", [])

        if ctx_action != action:
            return False

        # Check if user has any of the required roles
        return not any(role in user_roles for role in required_roles)

    return Policy(
        name=name,
        description=f"Require roles {required_roles} for action '{action}'",
        condition=condition,
        result_on_match=PolicyResult.DENY,
        priority=10,
        tags=["rbac", "access-control"],
    )


def create_time_restriction_policy(
    name: str, allowed_hours: tuple[int, int]
) -> Policy:
    """Create a time-based access restriction policy."""
    from datetime import datetime

    def condition(ctx: dict[str, Any]) -> bool:
        current_hour = datetime.now().hour
        start, end = allowed_hours

        if start <= end:
            return not (start <= current_hour < end)
        else:
            # Handle overnight ranges (e.g., 22:00 - 06:00)
            return not (current_hour >= start or current_hour < end)

    return Policy(
        name=name,
        description=f"Restrict access outside hours {allowed_hours[0]}-{allowed_hours[1]}",
        condition=condition,
        result_on_match=PolicyResult.WARN,
        priority=80,
        tags=["time-restriction", "security"],
    )
