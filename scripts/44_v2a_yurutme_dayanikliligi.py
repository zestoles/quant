"""V2-A yürütme dayanıklılığı testleri (K17 — çözümleme/kurtarma).

Ağ GEREKTİRMEZ. Tüm senaryolar deterministik sahte (fake) nesnelerle kurulur.
Kapsar: A1 uzlaştırma sınıflandırması, A2 çökme-penceresi/yinelenen emir
önleme, A3 kısmi dolum, A4 atomik yazma, A5 bayat-veri fail-closed, A6 nabız.

Çıkış: 0 = tümü geçti, 1 = en az bir hata. Hiçbir test zayıflatılmaz.
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from quant.v2 import emir_gunlugu as eg
from quant.v2 import mutabakat as mb
from quant.v2 import taze as tz
from quant.v2 import kalp_atisi as ka
from quant.provenance import atomik_yaz


class _Sonuc:
    def __init__(self) -> None:
        self.gecen = 0
        self.hatalar: list[str] = []

    def ok(self, ad: str, kosul: bool, detay: str = "") -> None:
        if kosul:
            self.gecen += 1
            print(f"  ✓ {ad}")
        else:
            self.hatalar.append(f"{ad} :: {detay}")
            print(f"  ✗ {ad} :: {detay}")

    @property
    def toplam(self) -> int:
        return self.gecen + len(self.hatalar)


def test_a1_uzlastirma(s: _Sonuc) -> None:
    # tutarlı
    r = mb.mutabakat_et(yerel_pozisyon=0.5, borsa_pozisyon=0.5)
    s.ok("A1 tutarlı → TAMAM", r.sinif == mb.MutabakatSinif.TAMAM, str(r))
    # fark + açık emir yok → uyuşmazlık (beklenmedik)
    r = mb.mutabakat_et(yerel_pozisyon=0.5, borsa_pozisyon=0.0)
    s.ok("A1 fark (açık emir yok) → UYUSMAZLIK",
         r.sinif == mb.MutabakatSinif.UYUSMAZLIK, str(r))
    # fark + açık emir → belirsiz (fail-closed)
    r = mb.mutabakat_et(yerel_pozisyon=0.5, borsa_pozisyon=0.0,
                        acik_emirler=[{"id": 1}])
    s.ok("A1 fark + açık emir → BELİRSİZ",
         r.sinif == mb.MutabakatSinif.BELIRSIZ and r.fail_closed, str(r))


def test_a2_cokme_penceresi(s: _Sonuc) -> None:
    tmp = Path(tempfile.mkdtemp()) / "emir_gunlugu.jsonl"
    sembol, bar, yon = "BTC/USDT", 1_700_000_000_000, "AL"

    # --- 1. süreç: niyet yazılır (emir borsaya gitti varsayılır) ---
    with eg.EmirGunlugu(tmp) as g:
        mid = g.niyet_yaz(sembol=sembol, bar_ms=bar, yon=yon,
                          miktar=0.001, fiyat_ref=30000.0)
        g.yanit_yaz(musteri_emir_id=mid, durum="FILLED",
                    borsa_emir_id="X1", dolum_miktar=0.001,
                    ortalama_fiyat=30000.0)
    # --- 2. çökme: yeni süreç aynı günlüğü açar ---
    g2 = eg.EmirGunlugu(tmp)
    s.ok("A2 çökme sonrası niyet GÖRÜLÜR (yeniden gönderilmez)",
         g2.gonderildi_mi(sembol, bar, yon) is True)
    # journal'dan yeniden inşa: net dolum +0.001
    s.ok("A2 replay net dolum = +0.001",
         abs(g2.toplam_dolum(sembol) - 0.001) < 1e-12, str(g2.toplam_dolum(sembol)))
    g2.kapat()

    # --- yinelenen ekonomik emir ÖNLENMELİ ---
    # Aynı bar için ikinci kez niyet yazmaya ÇALIŞILMAMALI (çağıran kontrol eder)
    g3 = eg.EmirGunlugu(tmp)
    zaten = g3.gonderildi_mi(sembol, bar, yon)
    s.ok("A2 aynı bar için yinelenen emir ENGELLENİR",
         zaten is True, "gonderildi_mi=False olmamalı")
    g3.kapat()


def test_a3_kismi_dolum(s: _Sonuc) -> None:
    d = mb.EmirDurum.from_ccxt("PARTIALLY_FILLED")
    s.ok("A3 PARTIALLY_FILLED tam dolum SAYILMAZ", d.doldu_mu is False)
    s.ok("A3 PARTIALLY_FILLED kısmi olarak işaretlenir", d.kismi_mi is True)
    d2 = mb.EmirDurum.from_ccxt("FILLED")
    s.ok("A3 FILLED tam dolum sayılır", d2.doldu_mu is True)
    # açık emir + kısmi dolum → belirsiz (fail-closed)
    r = mb.mutabakat_et(yerel_pozisyon=0.0, borsa_pozisyon=0.0,
                        acik_emirler=[{"id": 1}],
                        son_dolumlar=[{"durum": "PARTIALLY_FILLED"}])
    s.ok("A3 açık+kısmi → BELİRSİZ",
         r.sinif == mb.MutabakatSinif.BELIRSIZ and r.kismi_dolum_var, str(r))


def test_a4_atomik_yazma(s: _Sonuc) -> None:
    tmp = Path(tempfile.mkdtemp()) / "durum.json"
    atomik_yaz(tmp, b'{"a":1}')
    s.ok("A4 dosya yazıldı", tmp.is_file())
    s.ok("A4 .tmp kalıntısı YOK", not tmp.with_name(tmp.name + ".tmp").exists())
    # üzerine yazım da atomik
    atomik_yaz(tmp, b'{"a":2}')
    s.ok("A4 üzerine yazım korunur", json_ok(tmp, '{"a":2}'))


def json_ok(yol: Path, beklenen: str) -> bool:
    try:
        return yol.read_text(encoding="utf-8").strip() == beklenen
    except Exception:
        return False


def test_a5_bayat_veri(s: _Sonuc) -> None:
    simdi = 1_700_000_000_000
    # 1d bar: son bar 2 gün önce → bayat
    bayat_bar = simdi - 2 * 86_400_000
    taze, _ = tz.bar_taze_mi(bayat_bar, "1d", simdi_ms=simdi)
    s.ok("A5 2 gün önceki 1d bar → BAYAT", taze is False)
    # taze: 30 dk önceki 1d bar → taze
    taze2, _ = tz.bar_taze_mi(simdi - 30 * 60_000, "1d", simdi_ms=simdi)
    s.ok("A5 30dk önceki 1d bar → TAZE", taze2 is True)
    # kapılar: bayat veri ile emir kapalı
    acik, hatalar = tz.kapilar_acik_mi(
        son_bar_ms=bayat_bar, onceki_bar_ms=None, zaman_dilimi="1d",
        simdi_ms=simdi)
    s.ok("A5 bayat veri → kapılar KAPALI", acik is False and any(
        "BAYAT" in h for h in hatalar), str(hatalar))
    # kopuk veri
    acik2, h2 = tz.kapilar_acik_mi(
        son_bar_ms=simdi, onceki_bar_ms=simdi - 10 * 86_400_000,
        zaman_dilimi="1d", simdi_ms=simdi)
    s.ok("A5 kopuk bar aralığı → KAPALI",
         acik2 is False and any("KOPUK" in h for h in h2), str(h2))


def test_a6_nabiz(s: _Sonuc) -> None:
    tmp = Path(tempfile.mkdtemp()) / "kalp.json"
    k = ka.KalpAtisi(current_state="CALISIYOR", current_position=0.001,
                     current_risk_mode=ka.RiskMod.NORMAL.value)
    k.yaz(tmp)
    y = ka.yukle(tmp)
    s.ok("A6 nabız alanları yazıldı/okundu",
         y is not None and y.current_state == "CALISIYOR"
         and y.current_position == 0.001)
    # karantina modu → bekçi yeniden başlatMAZ
    k2 = ka.KalpAtisi(current_risk_mode=ka.RiskMod.KARANTINA.value)
    k2.yaz(tmp)
    karar = ka.bekci_karari(kalp=ka.yukle(tmp))
    s.ok("A6 KARANTINA → bekçi YENİDEN BAŞLATMAZ",
         karar == ka.BekciKarar.KARANTINA, str(karar))
    # nabız yok → yeniden başlat
    karar2 = ka.bekci_karari(kalp=None)
    s.ok("A6 nabız yok → YENİDEN BAŞLAT", karar2 == ka.BekciKarar.YENIDEN_BASLAT)


def main() -> int:
    print("V2-A YÜRÜTME DAYANIKLILIĞI TESTLERİ")
    s = _Sonuc()
    test_a1_uzlastirma(s)
    test_a2_cokme_penceresi(s)
    test_a3_kismi_dolum(s)
    test_a4_atomik_yazma(s)
    test_a5_bayat_veri(s)
    test_a6_nabiz(s)
    print(f"\nTOPLAM {s.toplam} · GEÇEN {s.gecen} · HATA {len(s.hatalar)}")
    for h in s.hatalar:
        print(f"  HATA: {h}")
    return 0 if not s.hatalar else 1


if __name__ == "__main__":
    raise SystemExit(main())
