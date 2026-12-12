"""Condition checks and hit assembly.

A condition carries an entity, a ladder floor, a starting timestamp and a
limit.  Nothing reaches assembly unless :func:`validate` accepts it, and a
refused condition is answered before any meter, cache or index state is
touched, so rejected traffic cannot move the run counters.

Assembly walks the entity posting, which the index already keeps newest first,
applies the timestamp and ladder floors, and stops as soon as the requested
number of hits has been collected.  One unit is charged per record examined.
"""

from __future__ import annotations

from . import (
    ENTITY_KEY,
    FLOOR_KEY,
    LIMIT_MAX,
    PHASES,
    POSITIONAL,
    RANK,
    Meter,
)
from .ingest import _ENTITY

_SPEC_KEYS = frozenset((ENTITY_KEY, FLOOR_KEY, "since", "limit"))


def validate(spec):
    """Return ``(ok, reason)`` for a condition."""
    if not isinstance(spec, dict):
        return False, "spec_not_mapping"
    if frozenset(spec) != _SPEC_KEYS:
        return False, "spec_fields"
    entity = spec[ENTITY_KEY]
    if not isinstance(entity, str) or not _ENTITY.match(entity):
        return False, "bad_entity"
    floor = spec[FLOOR_KEY]
    if floor not in RANK:
        return False, "bad_floor"
    since = spec["since"]
    if isinstance(since, bool) or not isinstance(since, int):
        return False, "bad_since"
    limit = spec["limit"]
    if isinstance(limit, bool) or not isinstance(limit, int):
        return False, "bad_limit"
    if not 1 <= limit <= LIMIT_MAX:
        return False, "bad_limit"
    return True, ""


def _hit(record):
    return {name: record[name] for name in POSITIONAL}


def run(index, cache, spec, meter=None):
    """Assemble the hits for an already validated condition."""
    meter = meter if meter is not None else Meter()
    entity = spec[ENTITY_KEY]
    floor_rank = RANK[spec[FLOOR_KEY]]
    since = spec["since"]
    limit = spec["limit"]
    key = (entity, floor_rank, since, limit)
    hits = cache.get(key)
    if hits is None:
        records = index["records"]
        ranks = index["ranks"]
        hits = []
        for identifier in index["postings"].get(entity, ()):
            meter.charge(1)
            record = records[identifier]
            if record["at"] < since:
                break
            if ranks[identifier] >= floor_rank:
                hits.append(_hit(record))
                if len(hits) >= limit:
                    break
        cache.put(key, hits)
    return hits
