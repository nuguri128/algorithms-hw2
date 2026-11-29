"""A string-keyed hash table using Horner hashing and separate chaining."""

import math


class _Node:
    __slots__ = ("key", "value", "next")

    def __init__(self, key, value, next_node=None):
        self.key = key
        self.value = value
        self.next = next_node


def _is_prime(number):
    if number < 2:
        return False
    divisor = 2
    while divisor * divisor <= number:
        if number % divisor == 0:
            return False
        divisor += 1
    return True


def _next_prime(number):
    candidate = max(2, number)
    while not _is_prime(candidate):
        candidate += 1
    return candidate


class HashTable:
    """Store arbitrary values under string keys with separate chaining."""

    def __init__(self, capacity=97, max_load=1):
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
        self._buckets = [None] * capacity
        self._size = 0
        self._max_load = max_load

    @staticmethod
    def _validate_key(key):
        if not isinstance(key, str):
            raise TypeError("key must be a string")

    @staticmethod
    def _index_for(key, capacity):
        value = 0
        for character in key:
            value = (31 * value + ord(character)) % capacity
        return value

    def _find_node(self, key, index=None):
        self._validate_key(key)
        if index is None:
            index = self._index_for(key, len(self._buckets))
        node = self._buckets[index]
        while node is not None:
            if node.key == key:
                return node
            node = node.next
        return None

    def __getitem__(self, key):
        node = self._find_node(key)
        if node is None:
            raise KeyError(key)
        return node.value

    def __setitem__(self, key, value):
        self._validate_key(key)
        index = self._index_for(key, len(self._buckets))
        node = self._find_node(key, index)
        if node is not None:
            node.value = value
            return

        self._buckets[index] = _Node(key, value, self._buckets[index])
        self._size += 1
        if (
            self._max_load is not None
            and self._size / len(self._buckets) > self._max_load
        ):
            self._resize()

    def __delitem__(self, key):
        self._validate_key(key)
        index = self._index_for(key, len(self._buckets))
        node = self._buckets[index]
        previous = None

        while node is not None:
            if node.key == key:
                if previous is None:
                    self._buckets[index] = node.next
                else:
                    previous.next = node.next
                self._size -= 1
                return
            previous = node
            node = node.next

        raise KeyError(key)

    def __contains__(self, key):
        return self._find_node(key) is not None

    def __len__(self):
        return self._size

    def get(self, key, default=None):
        node = self._find_node(key)
        if node is None:
            return default
        return node.value

    def _resize(self):
        new_capacity = _next_prime(len(self._buckets) * 2)
        old_buckets = self._buckets
        self._buckets = [None] * new_capacity

        for head in old_buckets:
            node = head
            while node is not None:
                next_node = node.next
                index = self._index_for(node.key, new_capacity)
                node.next = self._buckets[index]
                self._buckets[index] = node
                node = next_node
