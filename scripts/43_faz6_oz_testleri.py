"""Faz 6 modülleri K6 öz-testleri — bilinen cevaplı, AĞSIZ.

Kural: gerçek paraya dokunan her satır, bilinen cevaplı girdiyle sınanır.
Borsa adaptörü SAHTE bir borsa nesnesiyle (mock) test edilir — hiçbir istek
ağa çıkmaz. BİR TEST bile dönerse canlı döngü BAŞLATILMAZ.

Gruplar:
  G1  kill-switch matematiği (§6.2 S5)
  G2  emir izin kuralları (aylık limit, minimum notional, borsa minimumu)
  G3  hedef miktar hesabı (ücret + hassasiyet, güvenli yuvarlama)
  G4  adaptör yapıştırıcısı (sahte borsa ile: bakiye/emir/ücret ayrıştırma)
  G5  yapılandırma tutarlılığı (strateji parametreleri ızgarada mı)

Çalıştırma:
    .venv\\Scripts\\python.exe scripts\\43_faz6_oz_testleri.py
"""

from __future__ import annotations

import os

import numpy as np

from quant.faz6 import risk_yoneticisi as ry
from quant.strateji.aileler import trend_takibi

_SAYAC = {"gec": 0, "kaldi": 0}


def _denetle(ad: str, kosul: bool) -> None:
    if kosul:
        _SAYAC["gec"] += 1
        print(f"  {ad:<56} GEÇTİ")
    else:
        _SAYAC["kaldi"] += 1
        print(f"  {ad:<56} KALDI")


# ---------------------------------------------------------------------------
def g1_kill_switch() -> None:
    print("\n--- kill_switch ---")
    _denetle("−%40 tam sınırda TETİKLENİR",
             ry.kill_switch_gerekli(10_000, 6_000, 40))
    _denetle("−%39,99'de tetiklenmez",
             not ry.kill_switch_gerekli(10_000, 6_000.1, 40))
    _denetle("−%40.001'te tetiklenir",
             ry.kill_switch_gerekli(10_000, 5_999, 40))
    _denetle("değer artınca tetiklenmez",
             not ry.kill_switch_gerekli(10_000, 12_000, 40))
    try:
        ry.kill_switch_gerekli(0, 100, 40)
        _denetle("geçersiz giriş REDDEDİLDİ", False)
    except ValueError:
        _denetle("geçersiz giriş REDDEDİLDİ", True)
    try:
        ry.kill_switch_gerekli(10_000, 9_000, 0)
        _denetle("eşik=%0 REDDEDİLDİ", False)
    except ValueError:
        _denetle("eşik=%0 REDDEDİLDİ", True)


def g2_emir_izni() -> None:
    print("\n--- emir_izni ---")
    ok, sebep = ry.emir_izni(son_ay_islem=3, maks_islem_per_ay=4,
                             emir_usdt=90, min_emir_usdt=11)
    _denetle("normal durumda izin VAR", ok)
    ok, sebep = ry.emir_izni(son_ay_islem=4, maks_islem_per_ay=4,
                             emir_usdt=90, min_emir_usdt=11)
    _denetle("aylık limit dolunca RED", not ok and "limit" in sebep)
    ok, sebep = ry.emir_izni(son_ay_islem=1, maks_islem_per_ay=4,
                             emir_usdt=9.5, min_emir_usdt=11)
    _denetle("minimum notional altında RED",
             (not ok) and "notional" in sebep)
    ok, sebep = ry.emir_izni(son_ay_islem=1, maks_islem_per_ay=4,
                             emir_usdt=20, min_emir_usdt=11,
                             min_miktar_borsa=0.0001, emir_miktar=0.00005)
    _denetle("borsa minimum miktarı altında RED", not ok)


def g3_hedef_miktar() -> None:
    print("\n--- hedef_miktar ---")
    # el hesabı: 100 USDT @50, ücret %0.1 → ham = 100/(50*1.001)=1.998001998...
    # hane=6 AŞAĞI yuvarlama: 1.998001
    m = ry.hedef_miktar(100.0, 50.0, 0.001, 6)
    _denetle("ücret düşülmüş + hane=6 zemin", abs(m - 1.998001) < 1e-9)
    m2 = ry.hedef_miktar(100.0, 50.0, 0.001, 4)
    _denetle("hassasiyete AŞAĞI yuvarlanıyor", abs(m2 - 1.998) < 1e-12 and m2 < m)
    try:
        ry.hedef_miktar(100.0, 0.0, 0.001, 6)
        _denetle("fiyat=0 REDDEDİLDİ", False)
    except ValueError:
        _denetle("fiyat=0 REDDEDİLDİ", True)


class SahteBorsa:
    """ccxt.binance taklidi — hiçbir istek ağa çıkmaz."""

    def __init__(self):
        self.sandbox = False
        self.markets_yuklu = False

    def set_sandbox_mode(self, v):
        self.sandbox = v

    def load_markets(self):
        self.markets_yuklu = True

    def fetch_balance(self):
        return {"free": {"USDT": 123.45, "BTC": 0.004}}

    def fetch_ticker(self, sembol):
        return {"last": 117_000.0}

    def market(self, sembol):
        return {"limits": {"amount": {"min": 0.00001},
                           "cost": {"min": 10.0}},
                "precision": {"amount": 6}}

    def create_order(self, sembol, tip, taraf, miktar, params=None):
        return {"id": "SAHTE-1", "status": "closed", "filled": miktar,
                "average": 117_000.0, "price": None,
                "fee": {"cost": 0.00001 * 117_000.0},
                "info": {}}


def g4_adapter() -> None:
    print("\n--- adapter (sahte borsa) ---")
    import ccxt
    from quant.faz6 import emir_adapter as ea

    orijinal = ccxt.binance
    ccxt.binance = lambda cfg=None: SahteBorsa()
    os.environ["BINANCE_API_KEY"] = "test-key"
    os.environ["BINANCE_API_SECRET"] = "test-secret"
    try:
        ad = ea.EmirAdapter("BTC/USDT", testnet=True)
        _denetle("testnet moduna geçildi", ad.borsa.sandbox is True)
        b = ad.bakiye()
        _denetle("bakiye ayrıştırma (USDT/TABAN)",
                 abs(b["USDT"] - 123.45) < 1e-9 and abs(b["TABAN"] - 0.004) < 1e-12)
        _denetle("son fiyat okuma", ad.son_fiyat() == 117_000.0)
        k = ad.piyasa_kurallari()
        _denetle("piyasa filtreleri okundu",
                 k["min_notional"] == 10.0 and k["min_miktar"] == 0.00001
                 and k["miktar_hassasiyeti"] == 6)
        sonuc = ad.piyasa_emri("AL", 0.001)
        _denetle("emir yanıtı ayrıştırma (fiyat/ücret/id)",
                 sonuc["fiyat"] == 117_000.0 and sonuc["yon"] == "AL"
                 and sonuc["emir_id"] == "SAHTE-1" and sonuc["ucret"] > 0)
        del os.environ["BINANCE_API_KEY"]
        del os.environ["BINANCE_API_SECRET"]
        try:
            ea.EmirAdapter("BTC/USDT", testnet=True)
            _denetle("anahtarsız kurulum REDDEDİLDİ", False)
        except ea.AnahtarYok:
            _denetle("anahtarsız kurulum REDDEDİLDİ", True)
    finally:
        ccxt.binance = orijinal


def g5_config() -> None:
    print("\n--- config_tutarliligi ---")
    from quant import config as konfig
    cfg = konfig.yukle()
    f6 = cfg["faz6"]
    s = trend_takibi.varyant(f6["strateji"]["varyant"])
    try:
        s.uzay.dogrula(dict(f6["strateji"]["parametreler"]))
        _denetle("faz6 strateji parametreleri ızgarada", True)
    except ValueError as e:
        print(f"      hata: {e}")
        _denetle("faz6 strateji parametreleri ızgarada", False)
    _denetle("kill-switch eşiği makul aralıkta",
             10 <= float(f6["kill_switch_dusus_yuzde"]) <= 60)
    _denetle("aylık işlem limiti ≤ 4 (§6.2 S4)",
             int(f6["maks_islem_per_ay"]) <= 4)
    _denetle("canlı sermaye tavanı 3000 TL (§6.2 S1)",
             float(f6["canli_sermaye_cap_tl"]) == 3000)


def main() -> int:
    print("=" * 70)
    print("FAZ 6 MODÜLLERİ — K6 ÖZ-TESTLERİ (bilinen cevaplı, ağısız)")
    print("=" * 70)
    g1_kill_switch()
    g2_emir_izni()
    g3_hedef_miktar()
    g4_adapter()
    g5_config()
    toplam = _SAYAC["gec"] + _SAYAC["kaldi"]
    print("=" * 70)
    print(f"TOPLAM: {_SAYAC['gec']}/{toplam}")
    print("=" * 70)
    return 0 if _SAYAC["kaldi"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
