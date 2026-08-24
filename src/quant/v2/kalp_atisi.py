"""V2-A/A6 — Faz 6 nabız (heartbeat) ve bekçi kararı.

Gerekli alanlar (direktif A6):
  process_alive, last_cycle_start, last_successful_cycle, last_market_data_ts,
  last_exchange_comm, last_reconciliation, current_state, current_position,
  current_risk_mode, last_error.

Bekçi (watchdog): ölü servisi yeniden başlatabilir, ANCAK durumu finansal
olarak belirsiz (AMBIGUOUS) olan bir sistemi TEKRAR TEKRAR başlatmaz →
karantina + görünür uyarı.
"""

from __future__ import annotations

import json
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any


class RiskMod(Enum):
    NORMAL = "NORMAL"
    CAUTION = "CAUTION"
    RISK_REDUCTION = "RISK_REDUCTION"
    DEFENSIVE = "DEFENSIVE"
    CAPITAL_PRESERVATION = "CAPITAL_PRESERVATION"
    EMERGENCY_STOP = "EMERGENCY_STOP"
    KARANTINA = "QUARANTINE"


@dataclass
class KalpAtisi:
    process_alive: bool = True
    last_cycle_start_ms: int | None = None
    last_successful_cycle_ms: int | None = None
    last_market_data_ts_ms: int | None = None
    last_exchange_comm_ms: int | None = None
    last_reconciliation_ms: int | None = None
    current_state: str = "BILINMIYOR"
    current_position: float = 0.0
    current_risk_mode: str = RiskMod.NORMAL.value
    last_error: str | None = None
    updated_ms: int = field(default_factory=lambda: int(time.time() * 1000))

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def yaz(self, yol: Path) -> None:
        yol = Path(yol)
        yol.parent.mkdir(parents=True, exist_ok=True)
        gecici = yol.with_name(yol.name + ".tmp")
        with open(gecici, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, ensure_ascii=False, indent=1)
            f.flush()
        # atomik: yarım nabız kalmaz
        import os
        os.replace(gecici, yol)


def yukle(yol: Path) -> KalpAtisi | None:
    yol = Path(yol)
    if not yol.is_file():
        return None
    try:
        return KalpAtisi(**json.loads(yol.read_text(encoding="utf-8")))
    except Exception:
        return None


class BekciKarar(Enum):
    SAGLIKLI = "SAGLIKLI"
    YENIDEN_BASLAT = "YENIDEN_BASLAT"
    KARANTINA = "KARANTINA"


def bekci_karari(
    *,
    kalp: KalpAtisi | None,
    simdi_ms: int | None = None,
    canli_kabul_ms: int = 3 * 3_600_000,      # 3 saat içinde nabız yoksa ölü
    risk_mod: str | None = None,
) -> BekciKarar:
    """Bekçi, nabza ve risk moduna göre karar verir.

    * Nabız yok / çok eski → YENIDEN_BASLAT (servis ölmüş olabilir).
    * Risk modu KARANTINA veya EMERGENCY_STOP → KARANTINA (ASLA tekrar
      başlatma; insan müdahalesi gerekir).
    * Aksi hâlde SAGLIKLI.
    """
    simdi = int(time.time() * 1000) if simdi_ms is None else int(simdi_ms)
    mod = risk_mod or (kalp.current_risk_mode if kalp else None)
    if mod in (RiskMod.KARANTINA.value, RiskMod.EMERGENCY_STOP.value):
        return BekciKarar.KARANTINA
    if kalp is None:
        return BekciKarar.YENIDEN_BASLAT
    son = kalp.last_successful_cycle_ms or kalp.last_cycle_start_ms or 0
    if son == 0 or (simdi - son) > canli_kabul_ms:
        return BekciKarar.YENIDEN_BASLAT
    return BekciKarar.SAGLIKLI
