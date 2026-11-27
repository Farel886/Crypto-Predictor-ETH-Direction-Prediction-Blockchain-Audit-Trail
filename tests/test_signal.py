"""
tests/test_signal.py
Test ambang batas sinyal BUY/SELL/WAIT.
Jalankan: pytest tests/test_signal.py -v
"""
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ml.generate_signal import prob_to_signal, BUY_THRESHOLD, SELL_THRESHOLD


def test_buy_signal():
    assert prob_to_signal(0.60) == "BUY"
    assert prob_to_signal(0.75) == "BUY"
    assert prob_to_signal(0.99) == "BUY"


def test_sell_signal():
    assert prob_to_signal(0.40) == "SELL"
    assert prob_to_signal(0.25) == "SELL"
    assert prob_to_signal(0.01) == "SELL"


def test_wait_signal():
    assert prob_to_signal(0.50) == "WAIT"
    assert prob_to_signal(0.55) == "WAIT"
    assert prob_to_signal(0.45) == "WAIT"


def test_threshold_boundaries():
    assert prob_to_signal(BUY_THRESHOLD) == "BUY"
    assert prob_to_signal(SELL_THRESHOLD) == "SELL"
    assert prob_to_signal((BUY_THRESHOLD + SELL_THRESHOLD) / 2) == "WAIT"