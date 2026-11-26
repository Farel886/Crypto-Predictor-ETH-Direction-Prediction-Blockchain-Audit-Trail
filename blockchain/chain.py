"""
blockchain/chain.py
Class SimpleBlockchain: kumpulan Block yang saling terhubung.
"""
from blockchain.block import Block, utc_now_iso


class SimpleBlockchain:
    def __init__(self):
        self.chain = [self._create_genesis_block()]

    def _create_genesis_block(self) -> Block:
        return Block(
            index=0,
            timestamp=utc_now_iso(),
            data={"message": "Genesis Block"},
            previous_hash="0",
        )

    def get_latest_block(self) -> Block:
        return self.chain[-1]

    def add_block(self, data: dict) -> Block:
        latest = self.get_latest_block()
        new_block = Block(
            index=latest.index + 1,
            timestamp=utc_now_iso(),
            data=data,
            previous_hash=latest.hash,
        )
        self.chain.append(new_block)
        return new_block

    def is_valid(self) -> bool:
        for i in range(1, len(self.chain)):
            current = self.chain[i]
            previous = self.chain[i - 1]
            if current.hash != current.calculate_hash():
                return False
            if current.previous_hash != previous.hash:
                return False
        return True

    def to_list(self) -> list[dict]:
        return [b.to_dict() for b in self.chain]

    def __len__(self):
        return len(self.chain)