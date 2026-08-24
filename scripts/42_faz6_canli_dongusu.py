"""FAZ 6 — CANLI DÖNGÜ (§6.2). GERÇEK PARA İÇERİR.

ÇALIŞMA SERMAYESİ MODELİ (2026-08-22):
Bot yalnızca `faz6.calisma_sermaye_usdt` (≈3.000 TL ≈ ~75 USDT) kadarlık
bütçeyle işlem kurar; cüzdandaki fazlas GÖRMEZDEN gelinir. K/Z ve
kill-switch BU çalışma sermayesi üzerinden ölçülür — testnet gibi musluk
bakiyeleri sonuçları kirletemez.

Her çalıştırmada sırayla:
  1. Bakiye + fiyat okunur; ÇALIŞMA değeri hesaplanır.
  2. KILL-SWITCH (S5): çalışma değeri girişten −%40 düştüyse çalışma
     pozisyonu kapatılır, sistem DURUR, Telegram'a gider. Her koşunun İLK işi.
  3. Son kapalı barın kararı hesaplanır (ma_kesisim 10/50 — §6.2 S3).
  4. Bekleyen hedef farklıysa + risk kapıları geçerse GERÇEK piyasa emri;
     gerçekleşme JSONL'e yazılır, Telegram'a haber gider.
  5. Mutabakat: cüzdan gerçek değeri kayıtla karşılaştırılır (bilgi amaçlı,
     çalışma sermayesinden bağımsız).

Güvenlik:
  * Anahtarlar ortam değişkeni (BINANCE_API_KEY/SECRET); yoksa çıkış 2.
  * `testnet: true` iken emirler testnet'e gider. FALSE bilinçli karardır.
  * KISA ÇALIŞTIRICI (TK-1): zamanlanmış görev çağırır; durum atomiktir,
    tekrar koşu idempotenttir; ilk koşu GEÇMİŞİ OYNATMAZ (yalnızca son bar).

Çıkış kodları: 0 tamam · 1 işlem hatası · 2 anahtar/yapılandırma eksik ·
3 kill-switch devrede.
"""

from __future__ import annotations

import argparse
import json
import time
from datetime import datetime, timezone

import numpy as np

from quant import config as konfig
from quant import kayit
from quant import logging_setup
from quant.arastirma import veri_erisimi
from quant.faz6 import bildirim, risk_yoneticisi as ry
from quant.provenance import atomik_yaz, simdi_utc
from quant.strateji.aileler import trend_takibi
from quant.v2 import emir_gunlugu as eg
from quant.v2 import mutabakat as mb
from quant.v2 import taze as tz
from quant.v2 import kalp_atisi as ka
from quant.v2 import durum_deposu as dd
from quant.v2 import risk as rk

UCRET_ORANI = 0.001          # taker — §6.2 varsayımı


def _ay_anahtari() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m")


def main() -> int:
    aparat = argparse.ArgumentParser(description="Faz 6 canlı döngü")
    aparat.add_argument("--dongue", action="store_true")
    args = aparat.parse_args()

    cfg = konfig.yukle()
    log = logging_setup.kur(cfg, "42_faz6_canli_dongusu")
    f6 = cfg["faz6"]

    cap = float(f6.get("calisma_sermaye_usdt", 0))
    if cap <= 0:
        log.error("faz6.calisma_sermaye_usdt tanımsız — çalışılmaz.")
        return 2

    log.info("=" * 74)
    if f6.get("testnet", True):
        log.info("FAZ 6 · TESTNET modunda (gerçek para DEĞİL)")
    else:
        log.warning("FAZ 6 · *** CANLI MOD — GERÇEK PARA ***")
    log.info("Çalışma sermayesi: %.2f USDT · kill-switch −%s%% · ay ≤%s işlem",
             cap, f6["kill_switch_dusus_yuzde"], f6["maks_islem_per_ay"])
    log.info("=" * 74)

    try:
        from quant.faz6.emir_adapter import EmirAdapter
        adapter = EmirAdapter(f6["sembol"], testnet=bool(f6.get("testnet", True)),
                              ucret_yuzde=float(f6.get("islem_ucreti_yuzde", 0.1)))
    except Exception as e:
        log.error("Adaptör kurulamadı: %s", e)
        return 2

    s = trend_takibi.varyant(f6["strateji"]["varyant"])
    params = dict(f6["strateji"]["parametreler"])
    s.uzay.dogrula(params)
    kurallar = adapter.piyasa_kurallari()
    # V2-C: tek deterministik risk kapısı (ajanlar bypass edemez).
    rk_core = rk.RiskCore(
        maks_islem_per_ay=int(f6["maks_islem_per_ay"]),
        kill_switch_dusus_yuzde=float(f6["kill_switch_dusus_yuzde"]),
        min_emir_usdt=float(f6["min_emir_usdt"]),
        islem_ucreti_yuzde=float(f6.get("islem_ucreti_yuzde", 0.1)),
        risk_yuzde=100.0)
    log.info("Borsa filtreleri: min_miktar=%s min_notional=%s",
             kurallar["min_miktar"], kurallar["min_notional"])

    olcum = cfg.yol("olcumler") / "faz6"
    durum_yolu = olcum / "durum.json"
    olay_yolu = olcum / "olaylar.jsonl"

    if durum_yolu.is_file():
        durum = json.loads(durum_yolu.read_text(encoding="utf-8"))
    else:
        durum = {
            "calisma_baslangic_usdt": cap,
            "calisma_usdt": cap,
            "calisma_taban": 0.0,
            "pozisyon": 0,                 # ilk koşuda borsadan senkronlanmaz:
            "bekleyen_hedef": None,        #   çalışma sermayesi 0 → NAKİT başlar
            "son_islenmis_zaman_ms": None,
            "aylik_islemler": {},
            "durdu": False,
            "islem_sayisi": 0,
        }
    # --- V2-A: emir günlüğü + nabız + başlangıç uzlaştırması (fail-closed) ---
    gunluk = eg.EmirGunlugu(olcum / "emir_gunlugu.jsonl")
    kalp = ka.KalpAtisi(current_state="BASLADI",
                        current_risk_mode=ka.RiskMod.NORMAL.value)
    kalp.last_cycle_start_ms = int(time.time() * 1000)
    try:
        borsa_tabani = adapter.bakiye().get("TABAN", 0.0)
        durum, uz = dd.baslangic_uzlasmasi(
            durum_yolu=durum_yolu, gunluk=gunluk, borsa_pozisyon=borsa_tabani,
            acik_emirler=adapter.acik_emirler())
        if uz.sinif == mb.MutabakatSinif.BELIRSIZ:
            log.error("BAŞLANGIÇ UZLAŞMASI BELİRSİZ → fail-closed: %s", uz.mesaj)
            bildirim.bildir(f"🛑 Faz6 uzlaşılamadı: {uz.mesaj}")
            kalp.current_risk_mode = ka.RiskMod.KARANTINA.value
            kalp.last_error = uz.mesaj
            kalp.yaz(olcum / "kalp_atisi.json")
            return 2
        kalp.last_reconciliation_ms = int(time.time() * 1000)
    except Exception as e:
        log.error("Uzlaştırma hatası: %s", e)
        kalp.last_error = str(e)
        kalp.current_risk_mode = ka.RiskMod.KARANTINA.value
        kalp.yaz(olcum / "kalp_atisi.json")
        return 2

    yeni_mi = durum.get("son_islenmis_zaman_ms") is None

    seri = veri_erisimi.yukle(f6["veri_sembol"], f6["zaman_dilimi"],
                              kaynak="binance", piyasa="spot")
    karar_full = np.asarray(s.durum(seri, params), dtype="float64")

    cikis = 0
    while True:
        try:
            bakiye = adapter.bakiye()
            fiyat = adapter.son_fiyat()
        except Exception as e:
            log.error("Borsa erişimi koptu (%s) — tur atlandı.", e)
            bildirim.bildir(f"⚠ Faz6: borsa erişimi koptu: {e}")
            cikis = max(cikis, 1)
            break

        calisma_deger = durum["calisma_usdt"] + \
            durum["calisma_taban"] * fiyat

        # --- S5: KILL-SWITCH (çalışma sermayesi bazlı) ---
        if rk_core.kill_switch(
                float(durum["calisma_baslangic_usdt"]), calisma_deger):
            log.error("KILL-SWITCH: çalışma değeri %.2f → %.2f USDT "
                      "(−%s%%)", cap, calisma_deger,
                      f6["kill_switch_dusus_yuzde"])
            satilacak = min(durum["calisma_taban"], bakiye["TABAN"])
            if satilacak > 0 and not durum.get("durdu"):
                try:
                    miktar = float(adapter.borsa.amount_to_precision(
                        f6["sembol"], satilacak))
                    mid = gunluk.niyet_yaz(sembol=f6["sembol"],
                                           bar_ms=int(time.time() * 1000),
                                           yon="SAT", miktar=miktar,
                                           fiyat_ref=bakiye.get("USDT", 0.0))
                    sonuc = adapter.piyasa_emri("SAT", miktar,
                                                musteri_emir_id=mid)
                    gunluk.yanit_yaz(musteri_emir_id=mid,
                                     durum=sonuc.get("durum", "FILLED"),
                                     borsa_emir_id=sonuc.get("emir_id"),
                                     dolum_miktar=sonuc.get("miktar", miktar),
                                     ortalama_fiyat=sonuc.get("fiyat", 0.0),
                                     ucret=sonuc.get("ucret", 0.0))
                    sonuc["neden"] = "kill_switch"
                    with kayit.JsonlKaydedici(olay_yolu) as k:
                        k.yaz({"oturum_tur": "emir", "portfoy": "CANLI",
                               **sonuc, "neden": "kill_switch"})
                    bildirim.bildir(
                        f"🛑 FAZ6 KILL-SWITCH: pozisyon kapandı @{sonuc['fiyat']}")
                    durum["calisma_usdt"] += miktar * sonuc["fiyat"]
                    durum["calisma_taban"] = max(
                        0.0, durum["calisma_taban"] - miktar)
                except Exception as e:
                    log.exception("Kill-switch satışı HATASI")
                    bildirim.bildir(f"🛑⚠ Faz6 kill-switch SATIM HATASI: {e}")
            durum["durdu"] = True
            durum["pozisyon"] = 0
            _kaydet = json.dumps(durum, ensure_ascii=False,
                                 indent=1).encode("utf-8")
            atomik_yaz(durum_yolu, _kaydet)
            return 3

        if durum.get("durdu"):
            log.info("Sistem kill-switch sonrası DURUMDA — işlem yok.")
            break

        # --- karar akışı ---
        z: list[int] = []
        wm = durum.get("son_islenmis_zaman_ms")
        if yeni_mi or wm is None:
            # İLK KOŞU: geçmiş OYNATILMAZ (9 yıl = yüzlerce gereksiz emir
            # demekti). Yalnızca son barın kararı hedef olur.
            hedef = int(karar_full[-1])
            durum["son_islenmis_zaman_ms"] = int(seri.zaman_ms[-1])
            durum["bekleyen_hedef"] = None if hedef == durum["pozisyon"] \
                else hedef
            yeni_mi = False
            log.info("İlk koşu: son bar kararı=%d · pozisyon=%d", hedef,
                     durum["pozisyon"])
            atomik_yaz(durum_yolu, json.dumps(
                durum, ensure_ascii=False, indent=1).encode("utf-8"))
        else:
            maske = seri.zaman_ms > wm
            zs = seri.zaman_ms[maske]
            ac = seri.acilis[maske]
            ka_karar = karar_full[maske]
            for j in range(len(zs)):
                bekleyen = durum.get("bekleyen_hedef")
                if bekleyen is not None and int(bekleyen) != durum["pozisyon"]:
                    yon = "AL" if int(bekleyen) == 1 else "SAT"
                    fiyat_ref = float(ac[j])
                    if yon == "AL":
                        # Boyutlandırma ANLIK piyasayla — eski bar açılışıyla
                        # değil (dolum aradaki farkı kayarsa bütçe aşılır;
                        # 2026-08-22'de +%18 aşım böyle yakalandı).
                        fiyat_simdi = adapter.son_fiyat()
                        pozisyon_degeri = \
                            durum["calisma_taban"] * fiyat_simdi
                        kalan_butce = max(0.0, cap - pozisyon_degeri)
                        kullanilabilir = min(
                            adapter.bakiye().get("USDT", 0.0), kalan_butce)
                        ham = kullanilabilir / (fiyat_simdi * (1.0 + UCRET_ORANI))
                        miktar = float(adapter.borsa.amount_to_precision(
                            f6["sembol"], ham))
                        emir_usdt = miktar * fiyat_simdi
                    else:
                        satilacak = min(durum["calisma_taban"],
                                        adapter.bakiye().get("TABAN", 0.0))
                        miktar = float(adapter.borsa.amount_to_precision(
                            f6["sembol"], satilacak))
                        emir_usdt = miktar * fiyat_ref
                    ay_sayisi = durum["aylik_islemler"].get(_ay_anahtari(), 0)
                    aylik = rk_core.aylik_kap(ay_sayisi)
                    if not aylik.izin:
                        log.warning("Emir reddedildi (aylık limit): %s", aylik.sebep)
                        izin, sebep = False, aylik.sebep
                    else:
                        karar_r = rk_core.izin(
                            emir_usdt=emir_usdt,
                            emir_miktar=miktar,
                            min_miktar_borsa=kurallar["min_miktar"])
                        izin, sebep = karar_r.izin, karar_r.sebep
                    if not izin:
                        log.warning("Emir reddedildi (%s): %s", yon, sebep)
                    elif miktar <= 0:
                        log.warning("Miktar sıfırlandı (%s) — atlandı.", yon)
                    else:
                        bar_ms = int(zs[j])
                        # --- V2-A/A5: bayat/kopuk veri → emir KURMA (fail-closed) ---
                        taze_acik, taze_hatalar = tz.kapilar_acik_mi(
                            son_bar_ms=bar_ms,
                            onceki_bar_ms=int(seri.zaman_ms[j - 1]) if j > 0 else None,
                            zaman_dilimi=f6["zaman_dilimi"],
                            borsa_ping=lambda: adapter.son_fiyat())
                        if not taze_acik:
                            log.warning("Emir engellendi (A5 bayat/kopuk): %s", taze_hatalar)
                            bildirim.bildir("⚠️ Faz6 emir engellendi: bayat/kopuk veri")
                            cikis = max(cikis, 1)
                        # --- V2-A/A2: aynı bar için yinelenen emir ENGELLE ---
                        elif gunluk.gonderildi_mi(f6["sembol"], bar_ms, yon):
                            log.warning("A2: aynı bar için emir zaten günlükte — atlandı")
                        else:
                            mid = gunluk.niyet_yaz(sembol=f6["sembol"], bar_ms=bar_ms,
                                                   yon=yon, miktar=miktar,
                                                   fiyat_ref=fiyat_ref)
                            try:
                                sonuc = adapter.piyasa_emri(
                                    yon, miktar, musteri_emir_id=mid)
                                gunluk.yanit_yaz(
                                    musteri_emir_id=mid,
                                    durum=sonuc.get("durum", "FILLED"),
                                    borsa_emir_id=sonuc.get("emir_id"),
                                    dolum_miktar=sonuc.get("miktar", miktar),
                                    ortalama_fiyat=sonuc.get("fiyat", 0.0),
                                    ucret=sonuc.get("ucret", 0.0))
                                sonuc["zaman_ms"] = bar_ms
                                with kayit.JsonlKaydedici(olay_yolu) as k:
                                    k.yaz({"oturum_tur": "emir",
                                           "portfoy": "CANLI", **sonuc})
                                gercek_miktar = sonuc.get("miktar") or miktar
                                if yon == "AL":
                                    durum["calisma_usdt"] -= \
                                        gercek_miktar * sonuc["fiyat"]
                                    durum["calisma_usdt"] -= sonuc.get("ucret") or 0
                                    durum["calisma_taban"] += gercek_miktar
                                else:
                                    durum["calisma_usdt"] += \
                                        gercek_miktar * sonuc["fiyat"] \
                                        - (sonuc.get("ucret") or 0)
                                    durum["calisma_taban"] = max(
                                        0.0, durum["calisma_taban"] - gercek_miktar)
                                durum["pozisyon"] = int(bekleyen)
                                durum["islem_sayisi"] += 1
                                durum["aylik_islemler"][_ay_anahtari()] = \
                                    durum["aylik_islemler"].get(_ay_anahtari(), 0) + 1
                                bildirim.bildir(
                                    f"🤖 Faz6 {yon} {gercek_miktar} @ "
                                    f"{sonuc['fiyat']}")
                                log.info("EMİR %s %s @ %s", yon, gercek_miktar,
                                         sonuc["fiyat"])
                            except Exception as e:
                                log.exception("EMİR HATASI (%s)", yon)
                                bildirim.bildir(f"⚠️ Faz6 EMİR HATASI {yon}: {e}")
                                cikis = max(cikis, 1)
                k_deger = int(ka_karar[j]) if j < len(ka_karar) else 0
                durum["bekleyen_hedef"] = \
                    None if k_deger == durum["pozisyon"] else k_deger
                durum["son_islenmis_zaman_ms"] = int(zs[j])
            z = list(zs)

        # --- mutabakat + özet ---
        try:
            bakiye = adapter.bakiye()
            fiyat = adapter.son_fiyat()
        except Exception as e:
            log.error("Mutabakat için borsa erişilemedi: %s", e)
            break
        calisma_deger = durum["calisma_usdt"] + \
            durum["calisma_taban"] * fiyat
        cuzdan_deger = bakiye.get("USDT", 0.0) + \
            bakiye.get("TABAN", 0.0) * fiyat
        _durum_yaz = dict(durum)
        _durum_yaz["cuzdan_toplam_usdt"] = round(cuzdan_deger, 2)
        _durum_yaz["calisma_deger_usdt"] = round(calisma_deger, 2)
        atomik_yaz(durum_yolu, json.dumps(
            _durum_yaz, ensure_ascii=False, indent=1).encode("utf-8"))
        with kayit.JsonlKaydedici(olay_yolu) as k:
            k.yaz({"oturum_tur": "ozet", "portfoy": "CANLI",
                   "zaman_utc": simdi_utc(),
                   "calisma_deger_usdt": round(calisma_deger, 2),
                   "cuzdan_deger_usdt": round(cuzdan_deger, 2),
                   "pozisyon": durum["pozisyon"],
                   "islenen_bar": len(z)})
        log.info("tur sonu: bar=%d · çalışma=%.2f USDT (başlangıç %.2f) · "
                  "cüzdan=%.2f · pozisyon=%d", len(z), calisma_deger, cap,
                  cuzdan_deger, durum["pozisyon"])

        # --- V2-A/A6: nabız yaz ---
        kalp.last_successful_cycle_ms = int(time.time() * 1000)
        kalp.last_market_data_ts_ms = int(seri.zaman_ms[-1])
        kalp.last_exchange_comm_ms = kalp.last_successful_cycle_ms
        kalp.current_state = "CALISIYOR"
        kalp.current_position = float(durum["calisma_taban"])
        kalp.yaz(olcum / "kalp_atisi.json")

        if args.dongue:
            time.sleep(int(cfg.al("faz5.dongu_araligi_saniye", 3600)))
        else:
            break

    return cikis


if __name__ == "__main__":
    raise SystemExit(main())
