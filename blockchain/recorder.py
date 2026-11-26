"""
blockchain/recorder.py
Ambil sinyal terbaru dari Supabase, catat ke blockchain,
simpan blok ke tabel blockchain_blocks, update trade_signals.block_hash.
"""
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from blockchain.block import Block, utc_now_iso
from database.client import (
    get_signals,
    get_all_blocks,
    insert_block,
    supabase,
)


def rebuild_chain_from_db() -> list[Block]:
    """Bangun ulang chain dari tabel blockchain_blocks (hash dihitung ulang)."""
    rows = get_all_blocks()
    blocks = []
    for r in rows:
        b = Block(
            index=r["index"],
            timestamp=r["timestamp"],
            data=r["data"],
            previous_hash=r["previous_hash"],
        )
        # Simpan hash dari DB buat dibandingkan, tapi hash dihitung ulang
        b.stored_hash = r["hash"]
        blocks.append(b)
    return blocks


def record_signal_to_blockchain(signal_row: dict) -> Block:
    existing = rebuild_chain_from_db()

    if existing:
        latest = existing[-1]
    else:
        genesis = Block(
            index=0,
            timestamp=utc_now_iso(),
            data={"message": "Genesis Block"},
            previous_hash="0",
        )
        insert_block(
            index=genesis.index,
            timestamp=genesis.timestamp,
            data=genesis.data,
            hash_=genesis.hash,
            previous_hash=genesis.previous_hash,
        )
        print(f"Genesis block dibuat: {genesis.hash[:12]}...")
        latest = genesis

    data = {
        "signal_id": signal_row["id"],
        "ticker": "ETH",
        "signal": signal_row["signal"],
        "price": float(signal_row["price"]),
        "prediction_id": signal_row["prediction_id"],
    }
    new_block = Block(
        index=latest.index + 1,
        timestamp=utc_now_iso(),
        data=data,
        previous_hash=latest.hash,
    )

    insert_block(
        index=new_block.index,
        timestamp=new_block.timestamp,
        data=new_block.data,
        hash_=new_block.hash,
        previous_hash=new_block.previous_hash,
    )

    supabase.table("trade_signals").update(
        {"block_hash": new_block.hash}
    ).eq("id", signal_row["id"]).execute()

    return new_block


def verify_chain() -> bool:
    blocks = rebuild_chain_from_db()
    if not blocks:
        print("Chain kosong.")
        return True

    for i, b in enumerate(blocks):
        if b.hash != b.stored_hash:
            print(f"❌ Block {b.index}: hash tidak cocok (data diubah?)")
            return False
        if i > 0 and b.previous_hash != blocks[i - 1].stored_hash:
            print(f"❌ Block {b.index}: previous_hash tidak nyambung")
            return False
    print(f"✅ Chain valid ({len(blocks)} blok)")
    return True


def main():
    all_signals = get_signals("ETH", limit=100)
    pending = [s for s in all_signals if not s.get("block_hash")]

    if not pending:
        print("Tidak ada sinyal baru yang perlu dicatat ke blockchain.")
        verify_chain()
        return

    for s in reversed(pending):
        block = record_signal_to_blockchain(s)
        print(
            f"Sinyal id={s['id']} ({s['signal']}) → "
            f"Block #{block.index} hash={block.hash[:12]}..."
        )

    verify_chain()


if __name__ == "__main__":
    main()