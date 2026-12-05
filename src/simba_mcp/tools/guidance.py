"""Bounded local guidance lookup. No backend state or authorisation decisions."""

from typing import Any

from simba_mcp.guidance import read_guidance


async def get_workflow_guidance(
    topic: str = "index", section: str = "entrypoint"
) -> dict[str, Any]:
    """Read versioned Simba workflow guidance when native Skills are unavailable.

    Use topic="index" to discover the current topic and section IDs, then request
    the relevant section. For a named topic the default section is entrypoint.
    It names detailed sections and when they are needed. Arguments are
    identifiers, never paths. Returns a complete section within a 24,000-byte structured-payload
    limit or a refusal, never truncated instructions. This local read makes no
    backend request. Guidance does not authorize writes or replace validation.
    Lookup is optional when the caller already has the relevant versioned guidance.
    """
    return read_guidance(topic, section)
