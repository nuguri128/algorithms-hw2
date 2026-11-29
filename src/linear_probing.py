"""A string-keyed hash table using linear probing."""

import math

from src.hash_table import HashTable, _next_prime


class _Entry:
    __slots__ = ("key", "value")

    def __init__(self, key, value):
        self.key = key
        self.value = value


class LinearProbingHashTable:
    """Store arbitrary values in an open-addressed table."""

    def __init__(self, capacity=97, max_load=0.5):
        if (
            not isinstance(capacity, int)
            or isinstance(capacity, bool)
            or capacity <= 0
        ):
            raise ValueError("capacity must be a positive integer")
        if max_load is not None and (
            not isinstance(max_load, (int, float))
            or isinstance(max_load, bool)
            or (isinstance(max_load, float) and not math.isfinite(max_load))
            or max_load <= 0
        ):
            raise ValueError("max_load must be a positive finite number or None")

        self._slots = [None] * capacity
        self._size = 0
        self._max_load = max_load

    @staticmethod
    def _validate_key(key):
        if not isinstance(key, str):
            raise TypeError("key must be a string")

    @staticmethod
    def _index_for(key, capacity):
        return HashTable._index_for(key, capacity)

    def _find_slot(self, key):
        capacity = len(self._slots)
        index = self._index_for(key, capacity)
        for _ in range(capacity):
            entry = self._slots[index]
            if entry is None or entry.key == key:
                return index
            index = (index + 1) % capacity
        return None

    def __getitem__(self, key):
        self._validate_key(key)
        index = self._find_slot(key)
        if index is None or self._slots[index] is None:
            raise KeyError(key)
        return self._slots[index].value

    def __setitem__(self, key, value):
        self._validate_key(key)
        index = self._find_slot(key)
        if index is not None and self._slots[index] is not None:
            self._slots[index].value = value
            return

        if self._max_load is not None:
            while (
                self._size + 1 > len(self._slots)
                or (self._size + 1) / len(self._slots) > self._max_load
            ):
                self._resize()
                index = self._find_slot(key)
        elif index is None:
            raise OverflowError("hash table is full and resizing is disabled")

        if index is None:
            raise OverflowError("hash table is full and resizing is disabled")
        self._slots[index] = _Entry(key, value)
        self._size += 1

    def __delitem__(self, key):
        self._validate_key(key)
        index = self._find_slot(key)
        if index is None or self._slots[index] is None:
            raise KeyError(key)

        self._slots[index] = None
        self._size -= 1
        index = (index + 1) % len(self._slots)
        displaced = []

        while self._slots[index] is not None:
            entry = self._slots[index]
            self._slots[index] = None
            self._size -= 1
            displaced.append(entry)
            index = (index + 1) % len(self._slots)

        for entry in displaced:
            self._insert_without_resize(entry.key, entry.value)

    def _insert_without_resize(self, key, value):
        index = self._index_for(key, len(self._slots))
        while self._slots[index] is not None:
            index = (index + 1) % len(self._slots)
        self._slots[index] = _Entry(key, value)
        self._size += 1

    def __contains__(self, key):
        self._validate_key(key)
        index = self._find_slot(key)
        return index is not None and self._slots[index] is not None

    def __len__(self):
        return self._size

    def get(self, key, default=None):
        self._validate_key(key)
        index = self._find_slot(key)
        if index is None or self._slots[index] is None:
            return default
        return self._slots[index].value

    def _resize(self):
        old_slots = self._slots
        self._slots = [None] * _next_prime(len(old_slots) * 2)
        self._size = 0
        for entry in old_slots:
            if entry is not None:
                self._insert_without_resize(entry.key, entry.value)
