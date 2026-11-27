"""
tests/test_blockchain.py
Test integritas blockchain: hash cocok, chain nyambung, tamper terdeteksi.
Jalankan: pytest tests/test_blockchain.py -v
"""
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from blockchain.block import Block, utc_now_iso
from blockchain.chain import SimpleBlockchain


def test_genesis_block():
    bc = SimpleBlockchain()
    assert len(bc) == 1
    assert bc.chain[0].index == 0
    assert bc.chain[0].previous_hash == "0"


def test_add_block():
    bc = SimpleBlockchain()
    b1 = bc.add_block({"signal": "BUY", "price": 1000})
    b2 = bc.add_block({"signal": "SELL", "price": 1100})
    assert len(bc) == 3
    assert b2.previous_hash == b1.hash
    assert b2.index == b1.index + 1


def test_chain_valid():
    bc = SimpleBlockchain()
    bc.add_block({"a": 1})
    bc.add_block({"b": 2})
    assert bc.is_valid() is True


def test_tamper_detected():
    bc = SimpleBlockchain()
    bc.add_block({"signal": "BUY", "price": 1000})
    bc.add_block({"signal": "SELL", "price": 1100})
    # Ubah data blok tengah → hash harus berubah
    bc.chain[1].data["price"] = 9999
    assert bc.is_valid() is False


def test_hash_deterministic():
    b1 = Block(1, "2026-01-01T00:00:00+00:00", {"x": 1}, "prevhash")
    b2 = Block(1, "2026-01-01T00:00:00+00:00", {"x": 1}, "prevhash")
    assert b1.hash == b2.hash


def test_hash_sensitive_to_change():
    b1 = Block(1, "2026-01-01T00:00:00+00:00", {"x": 1}, "prevhash")
    b2 = Block(1, "2026-01-01T00:00:00+00:00", {"x": 2}, "prevhash")
    assert b1.hash != b2.hash