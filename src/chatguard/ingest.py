"""Intake for one semicolon separated line per Chat moderation event.

Every line is checked against the documented five segments.  A line failing any
check is dropped and counted under a short reason code; the accepted record
carries normalised note text and an id assigned in acceptance order starting
at 0.  One unit is charged per line examined, whether it is kept or refused.
"""

from __future__ import annotations

import re

from . import ENTITY_KEY, PHASE_KEY, PHASES, Meter

DELIM = ";"
FIELDS = 5
AT_MIN = 1600000000
AT_MAX = 1900000000
NOTE_MAX = 160
NUM_MIN = 1
NUM_MAX = 100

_AT = re.compile(r"[0-9]{10}\Z")
_ENTITY = re.compile(r"[a-z][a-z0-9._-]{2,31}\Z")
_NUM = re.compile(r"[1-9][0-9]{0,2}\Z")
_PHASES = frozenset(PHASES)


def parse_lines(lines, meter=None):
    """Split raw lines into validated records.

    Returns ``(records, reasons)``.  ``reasons`` maps a short code to the
    number of lines dropped for it; the reason counts always sum to the number
    of refused lines.
    """
    meter = meter if meter is not None else Meter()
    records = []
    reasons = {}

    def reject(code):
        reasons[code] = reasons.get(code, 0) + 1

    for line in lines:
        meter.charge(1)
        if not isinstance(line, str):
            reject("bad_fields")
            continue
        parts = line.strip().split(DELIM)
        if len(parts) != FIELDS:
            reject("bad_fields")
            continue
        at_text, entity, num_text, ladder, note_text = parts
        if not _AT.match(at_text) or not AT_MIN <= int(at_text) <= AT_MAX:
            reject("bad_at")
            continue
        if not _ENTITY.match(entity):
            reject("bad_entity")
            continue
        if not _NUM.match(num_text) or not NUM_MIN <= int(num_text) <= NUM_MAX:
            reject("bad_num")
            continue
        if ladder not in _PHASES:
            reject("bad_phase")
            continue
        note = " ".join(note_text.split())
        if not note or len(note) > NOTE_MAX:
            reject("bad_note")
            continue
        records.append(
            {
                "id": len(records),
                "at": int(at_text),
                ENTITY_KEY: entity,
                "risk": int(num_text),
                PHASE_KEY: ladder,
                "note": note,
            }
        )
    return records, reasons
