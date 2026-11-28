#!/usr/bin/env python3
"""Daily lane sizes from its real stop, once. No second ATR multiply and no $35 floor.
Pullback and quiet sizing are unchanged.
"""
import os
import shutil
import py_compile

TARGET = "main.py"
BACKUP = "main.py.bak_daily"

SIG_OLD = '''async def calculate_position_size(
    symbol: str, entry_price: float, atr: float,
    strategy_risk: float = 0.018, leverage: int = 5,
    equity: float = 50.0, tier: str = "B", risk_mult: float = 1.0
) -> float:
'''

SIG_NEW = '''async def calculate_position_size(
    symbol: str, entry_price: float, atr: float,
    strategy_risk: float = 0.018, leverage: int = 5,
    equity: float = 50.0, tier: str = "B", risk_mult: float = 1.0,
    final_stop: float = 0.0,
) -> float:
'''

STOP_OLD = '''        _, _, tier_min_notional, size_factor = get_equity_tier_params(equity)
        min_target_notional = max(config.MIN_TARGET_NOTIONAL, tier_min_notional)

        planned = min(max(float(strategy_risk), 0.0), float(config.MAX_RISK_PER_TRADE))
        if planned <= 0 or equity <= 0:
            return 0.0
        risk_amount = float(equity) * planned
        stop_dist = compute_stop_distance(entry_price, atr)
'''

STOP_NEW = '''        _, _, tier_min_notional, size_factor = get_equity_tier_params(equity)
        min_target_notional = max(config.MIN_TARGET_NOTIONAL, tier_min_notional)

        planned = min(max(float(strategy_risk), 0.0), float(config.MAX_RISK_PER_TRADE))
        if planned <= 0 or equity <= 0:
            return 0.0
        risk_amount = float(equity) * planned
        if float(final_stop or 0) > 0:
            stop_dist = float(final_stop)
            min_target_notional = 0.0
        else:
            stop_dist = compute_stop_distance(entry_price, atr)
'''

CALL_OLD = '''            qty = await calculate_position_size(
                symbol, entry_price, atr,
                strategy_risk=risk, leverage=used_leverage, equity=equity, tier=tier, risk_mult=risk_mult
            )
'''

CALL_NEW = '''            daily_final = float(stop_dist) if (quality_report or {}).get("daily_carry") else 0.0
            qty = await calculate_position_size(
                symbol, entry_price, atr,
                strategy_risk=risk, leverage=used_leverage, equity=equity, tier=tier, risk_mult=risk_mult,
                final_stop=daily_final,
            )
'''


def fail(msg):
    shutil.copy2(BACKUP, TARGET)
    print(msg)
    print(f"restored from {BACKUP} — bot file was not changed")


def put(text, old, new, label):
    n = text.count(old)
    if n != 1:
        raise RuntimeError(f"{label} count={n}")
    return text.replace(old, new, 1)


def main():
    if not os.path.exists(TARGET):
        print(f"STOPPED missing {TARGET}")
        return
    shutil.copy2(TARGET, BACKUP)
    text = open(TARGET, encoding="utf-8").read().replace("\r\n", "\n").replace("\r", "\n")
    if "final_stop: float = 0.0" in text:
        fail("STOPPED daily size patch is already in this file")
        return
    try:
        text = put(text, SIG_OLD, SIG_NEW, "sig")
        text = put(text, STOP_OLD, STOP_NEW, "stop")
        text = put(text, CALL_OLD, CALL_NEW, "call")
    except RuntimeError as e:
        fail(f"STOPPED {e}")
        return
    open(TARGET, "w", encoding="utf-8").write(text)
    try:
        py_compile.compile(TARGET, doraise=True)
    except Exception as e:
        fail(f"STOPPED compile: {e}")
        return
    print("DONE pieces=3")
    print(f"backup={BACKUP}")


if __name__ == "__main__":
    main()
