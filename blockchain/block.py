"""
blockchain/block.py
Class Block: satu blok berisi data + hash + previous_hash.
"""
import hashlib
import json
from datetime import datetime, timezone


def utc_now_iso() -> str:
    """Timestamp UTC konsisten: 2026-11-26T03:30:00+00:00"""
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class Block:
    def __init__(self, index: int, timestamp: str, data: dict, previous_hash: str):
        self.index = index
        self.timestamp = timestamp
        self.data = data
        self.previous_hash = previous_hash
        self.hash = self.calculate_hash()

    def calculate_hash(self) -> str:
        block_string = json.dumps({
            "index": self.index,
            "timestamp": self.timestamp,
            "data": self.data,
            "previous_hash": self.previous_hash,
        }, sort_keys=True).encode()
        return hashlib.sha256(block_string).hexdigest()

    def to_dict(self) -> dict:
        return {
            "index": self.index,
            "timestamp": self.timestamp,
            "data": self.data,
            "hash": self.hash,
            "previous_hash": self.previous_hash,
        }

    def __repr__(self):
        return f"Block(index={self.index}, hash={self.hash[:12]}..., prev={self.previous_hash[:12]}...)"