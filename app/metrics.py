from dataclasses import dataclass


@dataclass
class LLMMetrics:
    """In-memory counters shared by the client and recommendation service."""

    total_calls: int = 0
    failed_calls: int = 0
    discarded_items: int = 0
    fallback_count: int = 0
