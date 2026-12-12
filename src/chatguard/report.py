"""Run summary.

The summary is the only thing most operators look at, so it stays small and
flat.  Every field is derived from deterministic state: counters, the cache
ledger and the accepted records.  No wall clock reading is taken, so rendering
the same state twice produces the same text byte for byte, and the rendered
form is pasted into incident tickets without further editing.
"""

from __future__ import annotations

import json

from . import VERSION


def build(state):
    """Collect the counters for a run."""
    stats = state["stats"]
    cache = state["cache"]
    records = state["records"]
    return {
        "accepted": int(stats.get("accepted", 0)),
        "rejected": int(stats.get("rejected", 0)),
        "reject_reasons": dict(sorted(stats.get("reject_reasons", {}).items())),
        "records": len(records),
        "keys": cache.keys(),
        "requests": int(stats.get("requests", 0)),
        "hits": int(stats.get("hits", 0)),
        "cache_hits": int(cache.hits),
        "cache_misses": int(cache.misses),
        "largest_risk": max((record["risk"] for record in records), default=0),
        "version": VERSION,
    }


def render(report):
    """Render a summary as text."""
    return json.dumps(report, indent=1, sort_keys=True)
