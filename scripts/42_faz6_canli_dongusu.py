"""FAZ 6 — CANLI DÖNGÜ (§6.2). GERÇEK PARA İÇERİR.

Her çalıştırmada:
  1. Borsa bakiyesi okunur → toplam değer hesaplanır.
  2. KILL-SWITCH (S5): girişten −%40 düşüş varsa HER ŞEY satılır, sistem
     durur, Telegram'a haber gider. Bu kontrol her koşuda İLK iştir.
  3. Son kapalı barın kararı hesaplanır (ma_kesisim 10/50, §6.2 S3).
  4. Bekleyen hedef pozisyondan farklıysa ve risk kapıları izin veriyorsa
     GERÇEK piyasa emri gönderilir; gerçekleşme JSONL'e yazılır.
  5. Yerel durum ↔ borsa bakiyesi MUTABAKATI denetlenir; sapma uyarıdır.

Güvenlik davranışı:
  * Anahtarlar ortam değişkenidir (BINANCE_API_KEY/SECRET) — yoksa çıkış kodu 2.
  * `faz6.testnet: true` iken emirler TESTNET'e gider (varsayılan). FALSE'a
    almak bilinçli bir karardır ve her koşuda ekrana büyük uyarı basılır.
  * Sunucu değil KISA ÇALIŞTIRICI'dır (TK-1): zamanlanmış görevle çağrılır;
    durum dosyası atomiktir, tekrar koşu idempotenttir.

Çalıştırma:
    .venv\\Scripts\\python.exe scripts\\42_faz6_canli_dongusu.py            # tek tur
    .venv\\Scripts\\python.exe scripts\\42_faz6_canli_dongusu.py --dongue   # döngü

Çıkış kodları: 0 tamam · 1 işlem hatası · 2 anahtar/yapılandırma eksik ·
3 kill-switch devrede.
"""

from __future__ import annotations

import argparse
import time
from datetime import datetime, timezone

import numpy as np

from quant import config as konfig
from quant import kayit
from quant import logging_setup
from quant import provenance
from quant.arastirma import veri_erisimi
from quant.faz6 import bildirim, risk_yoneticisi as ry
from quant.provenance import atomik_yaz, simdi_utc
from quant.strateji.aileler import trend_takibi


def _ay_anahtari() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m")


def _durum_yukle(yol):
    if yol.is_file():
        return json.loads(yol.read_text(encoding="utf-8"))
    return None


import json  # noqa: E402  (üstte tutarlılık için buraya taşındı)


def _durum_kaydet(yol, durum) -> None:
    atomik_yaz(yol, json.dumps(durum, ensure_ascii=False, indent=1).encode("utf-8"))


def main() -> int:
    aparat = argparse.ArgumentParser(description="Faz 6 canlı döngü")
    aparat.add_argument("--dongue", action="store_true")
    args = aparat.parse_args()

    cfg = konfig.yukle()
    log = logging_setup.kur(cfg, "42_faz6_canli_dongusu")
    f6 = cfg["faz6"]

    log.info("=" * 74)
    if f6.get("testnet", True):
        log.info("FAZ 6 · TESTNET modunda (gerçek para DEĞİL)")
    else:
        log.warning("FAZ 6 · *** CANLI MOD — GERÇEK PARA *** (§6.2 S1-S8)")
        log.warning("  sermaye tavanı %s TL · kill-switch −%s%% · "
                    "aylık ≤%s işlem",
                    f6["canli_sermaye_cap_tl"], f6["kill_switch_dusus_yuzde"],
                    f6["maks_islem_per_ay"])
    log.info("=" * 74)

    try:
        from quant.faz6.emir_adapter import EmirAdapter
        adapter = EmirAdapter(f6["sembol"], testnet=bool(f6.get("testnet", True)))
    except Exception as e:
        log.error("Adaptör kurulamadı: %s", e)
        return 2

    s = trend_takibi.varyant(f6["strateji"]["varyant"])
    params = dict(f6["strateji"]["parametreler"])
    s.uzay.dogrula(params)                       # K1: başlangıçta doğrula
    kurallar = adapter.piyasa_kurallari()
    log.info("Borsa filtreleri: min_miktar=%s min_notional=%s hassasiyet=%s",
             kurallar["min_miktar"], kurallar["min_notional"],
             kurallar["miktar_hassasiyeti"])

    olcum = cfg.yol("olcumler") / "faz6"
    durum_yolu = olcum / "durum.json"
    durum = _durum_yukle(durum_yolu)
    yeni_mi = durum is None
    if yeni_mi:
        durum = {
            "giris_toplam_deger_usdt": None,   # ilk koşuda piyasa değeriyle set edilir
            "pozisyon": 0,
            "bekleyen_hedef": None,
            "son_islenmis_zaman_ms": None,
            "aylik_islemler": {},
            "durdu": False,
            "kayitli_taban": 0.0,
            "kayitli_usdt": None,
        }

    seri = veri_erisimi.yukle(f6["veri_sembol"], f6["zaman_dilimi"],
                              kaynak="binance", piyasa="spot")
    karar_full = np.asarray(s.durum(seri, params), dtype="float64")

    olay_yolu = olcum / "olaylar.jsonl"
    cikis = 0

    while True:
        try:
            bakiye = adapter.bakiye()
            fiyat = adapter.son_fiyat()
        except Exception as e:
            log.error("Borsa erişimi başarısız (%s) — bu tur atlandı.", e)
            bildirim.bildir(f"⚠ Faz6: borsa erişimi koptu: {e}")
            cikis = max(cikis, 1)
            break

        toplam_deger = bakiye["USDT"] + bakiye["TABAN"] * fiyat
        if yeni_mi or durum.get("giris_toplam_deger_usdt") is None:
            durum["giris_toplam_deger_usdt"] = round(toplam_deger, 2)
            log.info("Referans (giriş) değer: %.2f USDT", toplam_deger)

        # --- S5: KILL-SWITCH ---
        if ry.kill_switch_gerekli(
                float(durum["giris_toplam_deger_usdt"]), toplam_deger,
                float(f6["kill_switch_dusus_yuzde"])):
            log.error("KILL-SWITCH: değer %.2f → %.2f USDT (−%s%% eşiği aşılı)",
                      durum["giris_toplam_deger_usdt"], toplam_deger,
                      f6["kill_switch_dusus_yuzde"])
            if bakiye["TABAN"] > 0 and not durum.get("durdu"):
                try:
                    miktar = float(adapter.borsa.amount_to_precision(
                        f6["sembol"], bakiye["TABAN"]))
                    ok, sebep = ry.emir_izni(
                        son_ay_islem=0, maks_islem_per_ay=10**9,
                        emir_usdt=miktar * fiyat,
                        min_emir_usdt=float(f6["min_emir_usdt"]),
                        min_miktar_borsa=kurallar["min_miktar"],
                        emir_miktar=miktar)
                    if ok:
                        sonuc = adapter.piyasa_emri("SAT", miktar)
                        with kayit.JsonlKaydedici(olay_yolu) as k:
                            k.yaz({"oturum_tur": "emir", "portfoy": "CANLI",
                                   **sonuc, "neden": "kill_switch"})
                        bildirim.bildir(
                            f"🛑 FAZ6 KILL-SWITCH: tüm pozisyon kapatıldı "
                            f"@{sonuc['fiyat']}")
                    else:
                        log.error("Kill-switch satışı reddedildi: %s", sebep)
                except Exception as e:
                    log.exception("Kill-switch satışı HATASI")
                    bildirim.bildir(f"🛑⚠ Faz6 kill-switch SATIM HATASI: {e}")
            durum["durdu"] = True
            durum["pozisyon"] = 0
            _durum_kaydet(durum_yolu, durum)
            return 3

        if durum.get("durdu"):
            log.info("Sistem kill-switch sonrası DURUMDA — işlem yok.")
            break

        # --- yeni kapalı barlar ---
        z = []                                   # ilk-koşu yolunda boş kalır
        wm = durum.get("son_islenmis_zaman_ms")
        if yeni_mi or wm is None:
            # İLK KOŞU: geçmişi ASLA oynatma (9 yıllık bar = yüzlerce gereksiz
            # gerçek emir demekti — 2026-08-22'de yakalandı). Yalnızca son
            # kapalı barın kararı hedef olur; borsadaki MEVCUT varlıktan
            # başlangıç pozisyonu senkronlanır.
            fiyat_ref = adapter.son_fiyat()
            taban = bakiye["TABAN"]
            durum["pozisyon"] = \
                1 if taban * fiyat_ref >= float(f6["min_emir_usdt"]) else 0
            hedef = int(karar_full[-1])
            durum["son_islenmis_zaman_ms"] = int(seri.zaman_ms[-1])
            durum["bekleyen_hedef"] = None if hedef == durum["pozisyon"] else hedef
            yeni_mi = False
            log.info("İlk koşu: son bar kararı=%d · mevcut pozisyon=%d "
                     "(geçmiş oynatılmadı)", hedef, durum["pozisyon"])
            _durum_kaydet(durum_yolu, durum)
        else:
            maske = seri.zaman_ms > wm
            z = seri.zaman_ms[maske]
            a = seri.acilis[maske]
            karar = karar_full[maske]

            emir_sayisi = 0
            for j in range(len(z)):
                bekleyen = durum.get("bekleyen_hedef")
                if bekleyen is not None and int(bekleyen) != durum["pozisyon"]:
                    yon = "AL" if int(bekleyen) == 1 else "SAT"
                    bakiye = adapter.bakiye()
                    fiyat_acilis = float(a[j])
                    if yon == "AL":
                        nakit = bakiye["USDT"]
                        ham = nakit / (fiyat_acilis * 1.001)
                        # Borsanın KENDİ hassasiyet fonksiyonu — elle hane
                        # tahmini yok (testnet hassasiyet=0 raporluyordu).
                        miktar = float(adapter.borsa.amount_to_precision(
                            f6["sembol"], ham))
                        emir_usdt = miktar * fiyat_acilis
                    else:
                        miktar = float(adapter.borsa.amount_to_precision(
                            f6["sembol"], bakiye["TABAN"]))
                        emir_usdt = miktar * fiyat_acilis
                    ay_sayisi = durum["aylik_islemler"].get(_ay_anahtari(), 0)
                    ok, sebep = ry.emir_izni(
                        son_ay_islem=ay_sayisi,
                        maks_islem_per_ay=int(f6["maks_islem_per_ay"]),
                        emir_usdt=emir_usdt,
                        min_emir_usdt=float(f6["min_emir_usdt"]),
                        min_miktar_borsa=kurallar["min_miktar"],
                        emir_miktar=miktar)
                    if not ok:
                        log.warning("Emir reddedildi (%s): %s", yon, sebep)
                    else:
                        try:
                            sonuc = adapter.piyasa_emri(yon, miktar)
                            sonuc["zaman_ms"] = int(z[j])
                            with kayit.JsonlKaydedici(olay_yolu) as k:
                                k.yaz({"oturum_tur": "emir",
                                       "portfoy": "CANLI", **sonuc})
                            durum["pozisyon"] = int(bekleyen)
                            durum["islem_sayisi"] = \
                                durum.get("islem_sayisi", 0) + 1
                            durum["aylik_islemler"][_ay_anahtari()] = \
                                durum["aylik_islemler"].get(_ay_anahtari(), 0) + 1
                            bildirim.bildir(
                                f"🤖 Faz6 {yon} {sonuc['miktar']} @ "
                                f"{sonuc['fiyat']} (ücret {sonuc['ucret']:.2f})")
                            log.info("EMİR %s %s @ %s", yon, miktar,
                                     sonuc["fiyat"])
                        except Exception as e:
                            log.exception("EMİR HATASI (%s)", yon)
                            bildirim.bildir(f"⚠️ Faz6 EMİR HATASI {yon}: {e}")
                            cikis = max(cikis, 1)
                k_deger = int(karar[j]) if j < len(karar) else 0
                durum["bekleyen_hedef"] = \
                    None if k_deger == durum["pozisyon"] else k_deger
                durum["son_islenmis_zaman_ms"] = int(z[j])

        # --- mutabakat ---
        bakiye = adapter.bakiye()
        fiyat = adapter.son_fiyat()
        gercek = bakiye["USDT"] + bakiye["TABAN"] * fiyat
        fark_usdt = abs(gercek - toplam_deger)
        mutabakat_ok = fark_usdt < 1.0
        durum["kayitli_taban"] = bakiye["TABAN"]
        durum["kayitli_usdt"] = bakiye["USDT"]
        durum["toplam_deger_usdt"] = round(gercek, 2)
        _durum_kaydet(durum_yolu, durum)
        with kayit.JsonlKaydedici(olay_yolu) as k:
            k.yaz({"oturum_tur": "ozet", "portfoy": "CANLI",
                   "zaman_utc": simdi_utc(),
                   "toplam_deger_usdt": round(gercek, 2),
                   "mutabakat_fark_usdt": round(fark_usdt, 4),
                   "mutabakat_ok": bool(mutabakat_ok),
                   "pozisyon": durum["pozisyon"],
                   "islenen_bar": len(z)})
        if not mutabakat_ok:
            bildirim.bildir(
                f"⚠ Faz6 MUTABAKAT SAPMASI: {fark_usdt:.2f} USDT "
                f"(yerel {toplam_deger:.2f} ↔ borsa {gercek:.2f})")
        log.info("tur sonu: bar=%d · değer=%.2f USDT · mutabakat=%s · "
                 "pozisyon=%d", len(z), gercek,
                 "OK" if mutabakat_ok else f"SAPMA {fark_usdt:.2f}",
                 durum["pozisyon"])
        yeni_mi = False

        if args.dongue:
            time.sleep(int(cfg.al("faz5.dongu_araligi_saniye", 3600)))
        else:
            break

    return cikis


if __name__ == "__main__":
    raise SystemExit(main())
