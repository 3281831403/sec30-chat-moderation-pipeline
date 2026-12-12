"""Bounded store for assembled result lists.

The store is keyed by an opaque key the caller builds.  When the store is full
the least recently used resident is evicted, so a burst of distinct conditions
cannot grow it without bound and the choice of victim never depends on random
state: the same sequence of calls always leaves the same residents behind.

A capacity of zero or less means nothing is retained.  Stored lists are copied
on the way in and on the way out, so a caller mutating a result cannot poison
the answer of a later question.
"""

from __future__ import annotations

import copy
from collections import OrderedDict


class Cache:
    """A small key/value store with a bounded resident count."""

    def __init__(self, capacity=8):
        self.capacity = int(capacity)
        self._data = OrderedDict()
        self.hits = 0
        self.misses = 0

    def get(self, key):
        if key in self._data:
            self.hits += 1
            self._data.move_to_end(key)
            return copy.deepcopy(self._data[key])
        self.misses += 1
        return None

    def put(self, key, value):
        if self.capacity <= 0:
            return
        if key in self._data:
            self._data.move_to_end(key)
        self._data[key] = copy.deepcopy(value)
        while len(self._data) > self.capacity:
            self._data.popitem(last=False)

    def stats(self):
        return {
            "hits": self.hits,
            "misses": self.misses,
            "size": len(self._data),
        }

    def keys(self):
        return sorted(self._data)
