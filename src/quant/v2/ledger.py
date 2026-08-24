"""V2 — Araştırma defteri (research ledger).

Her deneyin ön-kaydı, fingerprint'ı, gerçek trial sayısı, doğrulama motoru
(`arkatest`) çıktısı, strateji kayıt defteri (`sinyal`) aday ID'si ve nihai
sınıflandırması burada kalıcı olarak tutulur. Brute-force'ı engellemek için
toplam trial sayısı ve bütçe aşımları açıkça izlenir.

Bağlantı kanıtı: `57_v2_ledger_baglanti.py` bu modülü `prereg`, `arkatest`
ve `sinyal` ile birlikte kullanır.
"""

from __future__ import annotations

import json
import os
import threading
from dataclasses import dataclass, field
from typing import Any

from quant.v2 import prereg as pr
from quant.v2 import arkatest as ak
from quant.v2 import sinyal as sy

KILIT = threading.Lock()


@dataclass
class LedgerKaydi:
    deney_id: str
    aile: str
    parmak_izi: str
    prereg: dict[str, Any]
    trial_sayisi: int
    maks_trial: int
    aday_id: str | None
    sinif: str
    sonuc: dict[str, Any]
    not_: str = ""

    def sozluk(self) -> dict[str, Any]:
        return {
            "deney_id": self.deney_id,
            "aile": self.aile,
            "parmak_izi": self.parmak_izi,
            "prereg_fingerprint": self.parmak_izi,
            "prereg": self.prereg,
            "trial_sayisi": self.trial_sayisi,
            "maks_trial": self.maks_trial,
            "aday_id": self.aday_id,
            "sinif": self.sinif,
            "sonuc_ozeti": self.sonuc,
            "not": self.not_,
            "arkatest_versiyon": "V2-E",
            "registry_bagli": self.aday_id is not None,
        }


class ResearchLedger:
    def __init__(self, yol: str = "measurements/research_ledger.jsonl") -> None:
        self.yol = yol
        os.makedirs(os.path.dirname(yol), exist_ok=True)
        self._kayitlar: list[LedgerKaydi] = []
        self._yukle()

    def _yukle(self) -> None:
        if not os.path.exists(self.yol):
            return
        with KILIT, open(self.yol, "r", encoding="utf-8") as f:
            for satir in f:
                satir = satir.strip()
                if not satir:
                    continue
                d = json.loads(satir)
                self._kayitlar.append(
                    LedgerKaydi(
                        deney_id=d["deney_id"], aile=d["aile"],
                        parmak_izi=d["parmak_izi"], prereg=d["prereg"],
                        trial_sayisi=d["trial_sayisi"], maks_trial=d["maks_trial"],
                        aday_id=d.get("aday_id"), sinif=d["sinif"],
                        sonuc=d["sonuc_ozeti"], not_=d.get("not", ""),
                    )
                )

    def ekle(self, kayit: LedgerKaydi) -> None:
        with KILIT:
            # Aynı deney_id varsa üzerine yazma: yeni ID açılmalı (prereg kuralı).
            if any(k.deney_id == kayit.deney_id for k in self._kayitlar):
                raise ValueError(
                    f"Deney ID '{kayit.deney_id}' zaten defterde. "
                    "Preregistration değişmez; yeni deney ID'si açın.")
            self._kayitlar.append(kayit)
            with open(self.yol, "a", encoding="utf-8") as f:
                f.write(json.dumps(kayit.sozluk(), ensure_ascii=False,
                                   default=str) + "\n")

    def kaydet_deney(
        self,
        pre: pr.Preregistration,
        trial_sayisi: int,
        sonuc: dict[str, Any],
        sinif: str,
        aday_id: str | None = None,
        not_: str = "",
    ) -> LedgerKaydi:
        if trial_sayisi > pre.maks_deneme_sayisi:
            raise ValueError(
                f"Trial sayısı bütçeyi aştı: {trial_sayisi} > "
                f"{pre.maks_deneme_sayisi} ({pre.deney_id})")
        kayit = LedgerKaydi(
            deney_id=pre.deney_id, aile=pre.aile,
            parmak_izi=pre.parmak_izi(), prereg=pre.sozluk(),
            trial_sayisi=trial_sayisi, maks_trial=pre.maks_deneme_sayisi,
            aday_id=aday_id, sinif=sinif, sonuc=sonuc, not_=not_,
        )
        self.ekle(kayit)
        return kayit

    def toplam_trial(self) -> int:
        return sum(k.trial_sayisi for k in self._kayitlar)

    def liste(self) -> list[LedgerKaydi]:
        return list(self._kayitlar)

    def ozet(self) -> dict[str, Any]:
        siniflar: dict[str, int] = {}
        for k in self._kayitlar:
            siniflar[k.sinif] = siniflar.get(k.sinif, 0) + 1
        return {
            "deney_sayisi": len(self._kayitlar),
            "toplam_trial": self.toplam_trial(),
            "sinif_dagilimi": siniflar,
            "arkatest_versiyon": "V2-E",
            "registry_aday_sayisi": len(sy.tum_adaylar()),
        }
