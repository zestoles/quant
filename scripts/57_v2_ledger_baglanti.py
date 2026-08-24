"""V2 — Bağlantı kanıtı: preregistration + validation(arkatest) + registry(sinyal) + ledger.

Dört bileşenin GERÇEKTEN bağlı olduğunu gösterir (directive adım 1):
  1. Preregistration oluşturulur ve parmak izi üretilir.
  2. arkatest (doğrulama motoru) ile küçük bir backtest çalıştırılır.
  3. sinyal.aday_kaydet (strateji kayıt defteri) ile aday kaydedilir.
  4. ResearchLedger tümünü kalıcı olarak bağlar (fingerprint + sonuç + aday_id).

Bağımsız, pytest'siz bir kontrol betiğidir (venv'de pytest yok).
"""

from __future__ import annotations

import json
import tempfile
import os

from quant.v2 import prereg as pr
from quant.v2 import arkatest as ak
from quant.v2 import sinyal as sy
from quant.v2 import ledger as lg


def _sonuc_sinifi(kod: int) -> str:
    return "PASS" if kod == 0 else "FAIL"


def main() -> int:
    hatalar: list[str] = []

    # 1) Preregistration + fingerprint
    pre = pr.Preregistration(
        deney_id="BAGLANTI-TEST", aile="Trend Following",
        ekonomik_gerekce="Baglanti kaniti (gercek strateji degil).",
        sembol_evreni=["BTCUSDT"], zaman_dilimi="1d",
        sinyal_mantigi="SMA(2)>SMA(3) ise AL (test sinyali).",
        parametre_araligi={"kisa": 2, "uzun": 3},
        maks_deneme_sayisi=1, egitim_donemi="yok", oos_donemi="yok",
        walk_forward_plani="yok", maliyet_modeli="test", benchmark="yok",
        birincil_metrikler=["net"],
        reddetme_kriterleri=["x"], terfi_kriterleri=["y"])
    fp = pre.parmak_izi()
    if not fp or len(fp) != 64:
        hatalar.append("preregistration parmak izi gecersiz")

    # 2) arkatest (validation engine) — küçük sentetik seri
    k = [100.0, 101, 100, 102, 103, 102, 104, 105, 104, 106, 107, 106, 108]
    z = [i * 86_400_000 for i in range(len(k))]

    def sinyal_fn(gk, gz):
        if len(gk) < 4:
            return 0
        import numpy as np
        a = np.mean(gk[-2:]); b = np.mean(gk[-3:])
        return 1 if a > b else 0

    res = ak.backtest_et(kapanislar=k, zamanlar_ms=z, sinyal_fn=sinyal_fn)
    if not isinstance(res, ak.BacktestSonuc):
        hatalar.append("arkatest BacktestSonuc dondurmedi")

    # 3) sinyal registry (strateji kayit defteri)
    aday_id = "BAGLANTI-TEST"
    sy.aday_kaydet(
        aday_id,
        lambda s, p: int(sinyal_fn(list(s.kapanis), list(s.zaman_ms))))

    # 4) ledger — hepsini bagla
    with tempfile.TemporaryDirectory() as td:
        defter = lg.ResearchLedger(os.path.join(td, "ledger.jsonl"))
        kayit = defter.kaydet_deney(
            pre, trial_sayisi=1,
            sonuc={"backtest_son_usdt": res.son_usdt, "islem": res.islem_sayisi},
            sinif="REJECTED", aday_id=aday_id)
        ozet = defter.ozet()

        # Bağlantı iddialarını doğrula
        if kayit.parmak_izi != fp:
            hatalar.append("ledger fingerprint preregistration ile eslesmiyor")
        if not kayit.aday_id:
            hatalar.append("ledger aday_id bagli degil (registry baglantisi yok)")
        if ozet["arkatest_versiyon"] != "V2-E":
            hatalar.append("ledger arkatest versiyonu eksik")
        if not ozet["registry_aday_sayisi"] >= 1:
            hatalar.append("registry aday sayisi 0")
        if defter.toplam_trial() != 1:
            hatalar.append("ledger trial sayisi yanlis")

    if hatalar:
        print("BAGLANTI TESTI: FAIL")
        for h in hatalar:
            print("  - " + h)
        return 1
    print("BAGLANTI TESTI: PASS — prereg+fingerprint -> arkatest -> sinyal(registry) -> ledger hepsi bagli")
    print(f"  fingerprint={fp[:16]}  aday_id={aday_id}  arkatest=V2-E")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
