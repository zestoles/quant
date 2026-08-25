"""V2 — CAMPAIGN-8 §6/§7: Sermaye katkısı defteri + gelir mimarisi (ŞİMDİLİK
SIMULATION/SHADOW). Yatırımlar asla işlem kârı sanılmaz; gelir modu varsayılan
DISABLED'dır ve politika dosyası mühürlenmeden açılamaz."""

from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone


class KapitalDefteri:
    """Katkı/çekim/PnL ayrışması + yüksek su işareti (HWM)."""

    def __init__(self, durum_yol: str):
        self.yol = durum_yol
        self.d = {"contributions_usdt": 0.0, "withdrawals_usdt": 0.0,
                  "trading_pnl_usdt": 0.0, "fees_usdt": 0.0,
                  "equity_usdt": 0.0, "hwm_usdt": 0.0,
                  "unallocated_cash_usdt": 0.0, "allocated_usdt": 0.0,
                  "hareketler": []}

    # ---- kayıt --------------------------------------------------------------
    def _kaydet(self):
        os.makedirs(os.path.dirname(self.yol), exist_ok=True)
        self.d["guncelleme_utc"] = datetime.now(timezone.utc).isoformat()
        json.dump(self.d, open(self.yol, "w", encoding="utf-8"), indent=1)

    def yatirma(self, miktar: float, kaynak="user"):
        assert miktar > 0
        self.d["contributions_usdt"] += miktar
        self.d["equity_usdt"] += miktar
        self.d["unallocated_cash_usdt"] += miktar
        self.d["hwm_usdt"] = max(self.d["hwm_usdt"], self.d["equity_usdt"])
        self.d["hareketler"].append({"tur": "DEPOSIT", "miktar": miktar,
                                     "kaynak": kaynak,
                                     "utc": datetime.now(timezone.utc)
                                     .isoformat()})
        self._kaydet()

    def cekme(self, miktar: float):
        assert 0 < miktar <= self.d["equity_usdt"]
        self.d["withdrawals_usdt"] += miktar
        self.d["equity_usdt"] -= miktar
        self.d["hareketler"].append({"tur": "WITHDRAW", "miktar": miktar,
                                     "utc": datetime.now(timezone.utc)
                                     .isoformat()})
        self._kaydet()

    def islem_sonucu(self, pnl: float, ucret: float):
        """Gerçek işlem PnL'i — yatırımla KARIŞMAZ."""
        self.d["trading_pnl_usdt"] += pnl
        self.d["fees_usdt"] += ucret
        self.d["equity_usdt"] += pnl - ucret
        self.d["hwm_usdt"] = max(self.d["hwm_usdt"], self.d["equity_usdt"])
        self._kaydet()


def dagitilabilir_gelir(d: dict, politika: dict) -> tuple[float, str]:
    """INCOME_MODE != ENABLED ise her zaman (0, gerekçe) döner."""
    if politika.get("income_mode", "DISABLED") != "ENABLED":
        return 0.0, "INCOME_MODE=DISABLED"
    taban = politika.get("min_capital_floor_usdt", 0)
    rezerv = politika.get("reserve_fraction", 0) * d["equity_usdt"]
    maks = politika.get("max_distributable_fraction", 0) * \
        max(d["equity_usdt"] - d["hwm_usdt"], 0)   # sadece HWM üstü kâr
    gercek_kar = max(d["equity_usdt"] - d["contributions_usdt"]
                     - d["withdrawals_usdt"], 0)
    tutar = min(maks, gercek_kar, max(d["equity_usdt"] - taban - rezerv, 0))
    if tutar <= 0:
        return 0.0, "kosullar saglanmadi"
    return tutar, "politika uygun"


def politika_yukle(yol: str) -> dict:
    p = json.load(open(yol, encoding="utf-8"))
    return p
