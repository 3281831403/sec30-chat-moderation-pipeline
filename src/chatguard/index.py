"""Lookup structures over accepted records.

Postings are filed under the entity and kept newest first, so a floor question
walks only the one entity it asked about and can stop as soon as the limit is
reached.  Every record also carries a numeric rank for its ladder name.

Serialisation is a compact, self describing and fully deterministic binary
form: a magic and version header, vocabulary tables for the repeated channel
and note strings, fixed slot record rows, and varint entity postings.
No wall clock value is written, so two exports of the same index are byte
identical, and :func:`deserialize` rebuilds an index that serialises back to
the identical byte string.

One unit is charged per record filed.
"""

from __future__ import annotations

from . import ENTITY_KEY, PHASE_KEY, PHASES, RANK, Meter

_MAGIC = b"CHT4"
_VERSION = 1


def rank_of(name):
    """Numeric rank for a ladder name; unknown names sort with the lowest one."""
    return RANK.get(name, 0)


def _ordered_postings(records, postings):
    by_id = {record["id"]: record for record in records}
    return {
        name: sorted(
            ids, key=lambda identifier: (-by_id[identifier]["at"], identifier)
        )
        for name, ids in postings.items()
    }


def _structure(records, postings):
    ranks = [rank_of(record[PHASE_KEY]) for record in records]
    by_floor = {rank: [] for rank in range(len(PHASES))}
    for record, rank in zip(records, ranks):
        by_floor[rank].append(record["id"])
    return {
        "records": [dict(record) for record in records],
        "postings": _ordered_postings(records, postings),
        "ranks": ranks,
        "by_floor": by_floor,
        "vocab": sorted(postings),
    }


def build(records, meter=None):
    """Build the lookup structures; one unit is charged per record filed."""
    meter = meter if meter is not None else Meter()
    postings = {}
    for record in records:
        meter.charge(1)
        postings.setdefault(record[ENTITY_KEY], []).append(record["id"])
    return _structure(records, postings)


def _encode_varint(value):
    """Encode a non-negative integer as LEB128 bytes."""
    out = bytearray()
    while value >= 0x80:
        out.append((value & 0x7F) | 0x80)
        value >>= 7
    out.append(value)
    return bytes(out)


class _Reader:
    def __init__(self, data, pos=0):
        self.data = data
        self.pos = pos

    def byte(self):
        value = self.data[self.pos]
        self.pos += 1
        return value

    def varint(self):
        shift = 0
        value = 0
        while True:
            piece = self.byte()
            value |= (piece & 0x7F) << shift
            if not piece & 0x80:
                return value
            shift += 7

    def take(self, size):
        chunk = self.data[self.pos:self.pos + size]
        if len(chunk) != size:
            raise ValueError("truncated payload")
        self.pos += size
        return chunk


def _encode_text(text):
    raw = text.encode("utf-8")
    return _encode_varint(len(raw)) + raw


def serialize(index):
    """Write the lookup structures out as deterministic compact bytes."""
    out = bytearray()
    out += _MAGIC
    out.append(_VERSION)

    channels = sorted({record[ENTITY_KEY] for record in index["records"]})
    notes = sorted({record["note"] for record in index["records"]})
    channel_pos = {name: pos for pos, name in enumerate(channels)}
    note_pos = {text: pos for pos, text in enumerate(notes)}

    out += _encode_varint(len(channels))
    for name in channels:
        out += _encode_text(name)
    out += _encode_varint(len(notes))
    for text in notes:
        out += _encode_text(text)

    records = index["records"]
    out += _encode_varint(len(records))
    for record in records:
        out += _encode_varint(record["at"])
        out += _encode_varint(channel_pos[record[ENTITY_KEY]])
        out += _encode_varint(record["risk"])
        out.append(rank_of(record[PHASE_KEY]))
        out += _encode_varint(note_pos[record["note"]])

    postings = sorted(index["postings"].items())
    out += _encode_varint(len(postings))
    for name, identifiers in postings:
        out += _encode_varint(channel_pos[name])
        out += _encode_varint(len(identifiers))
        for identifier in identifiers:
            out += _encode_varint(identifier)
    return bytes(out)


def deserialize(data):
    """Rebuild lookup structures from :func:`serialize` output."""
    if not isinstance(data, (bytes, bytearray)):
        raise ValueError("unknown payload")
    reader = _Reader(data)
    if reader.take(len(_MAGIC)) != _MAGIC or reader.byte() != _VERSION:
        raise ValueError("unknown payload")

    channels = [
        reader.take(reader.varint()).decode("utf-8")
        for _ in range(reader.varint())
    ]
    notes = [
        reader.take(reader.varint()).decode("utf-8")
        for _ in range(reader.varint())
    ]

    records = []
    for identifier in range(reader.varint()):
        at = reader.varint()
        channel = channels[reader.varint()]
        risk = reader.varint()
        phase = PHASES[reader.byte()]
        note = notes[reader.varint()]
        records.append(
            {
                "id": identifier,
                "at": at,
                ENTITY_KEY: channel,
                "risk": risk,
                PHASE_KEY: phase,
                "note": note,
            }
        )

    postings = {}
    for _ in range(reader.varint()):
        name = channels[reader.varint()]
        identifiers = [reader.varint() for _ in range(reader.varint())]
        postings[name] = identifiers

    if reader.pos != len(data):
        raise ValueError("trailing payload")
    return _structure(records, postings)
