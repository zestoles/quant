"""ADIM 7 — Solana public RPC ucunun 6 saatlik arşiv ölçümü.

Bu bir ARŞİV KAYDIDIR. Proje başında zincir üstü latency-kritik stratejiler
değerlendirilip ücretsiz altyapıyla uygulanamaz bulunmuştu; burada amaç bu
sonucu kendi rakamlarımızla kayda geçirmek. Üzerine hiçbir şey inşa edilmeyecek
ve kapsamı genişletilmeyecektir.

Kaydedilenler:
  * gidiş-dönüş süresi (RTT)
  * HTTP durum kodu
  * dönen slot ile o anki gerçek slot farkı (bağımsız ikinci public uç referans)
  * 429 oranı

Çıktı: p50/p95/p99 gecikme ve slot gecikmesi dağılımı.

SONDA SIKLIĞI muhafazakârdır: 10 saniye = dakikada 6 istek = uç başına 6 saatte
2.160 istek. Public RPC hız sınırlarının çok altındadır. 429 alınırsa uç
listeden ÇIKARILMAZ; geçici olarak seyrekleştirilir ve hem 429 hem de
seyrekleştirme ayrı olay olarak kaydedilir.

Çalıştırma:
    .venv\\Scripts\\python.exe scripts\\04_solana_arsiv_sondasi.py
"""

from __future__ import annotations

import argparse
import json
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from quant import config as konfig
from quant import kayit, logging_setup, provenance, sonda

SCRIPT_ADI = "04_solana_arsiv_sondasi"


def slot_sorgula(oturum, url: str, zaman_asimi: float) -> dict[str, Any]:
    """getSlot çağrısı yapar ve ölçümü döndürür. Hiçbir kimlik bilgisi kullanılmaz."""
    govde = {"jsonrpc": "2.0", "id": 1, "method": "getSlot",
             "params": [{"commitment": "processed"}]}
    t0 = time.perf_counter()
    try:
        y = oturum.post(url, json=govde, timeout=zaman_asimi)
        rtt = (time.perf_counter() - t0) * 1000
        sonuc: dict[str, Any] = {
            "basarili": True,
            "http_kodu": y.status_code,
            "rtt_ms": round(rtt, 3),
            "olcum_epoch": time.time(),
            "hiz_siniri_basliklari": {
                k: v for k, v in y.headers.items()
                if k.lower().startswith(("x-ratelimit", "retry-after", "ratelimit"))
            } or None,
        }
        try:
            j = y.json()
            sonuc["slot"] = j.get("result")
            if "error" in j:
                sonuc["rpc_hatasi"] = str(j["error"])[:300]
                sonuc["basarili"] = False
        except ValueError:
            sonuc["basarili"] = False
            sonuc["ayristirma_hatasi"] = y.text[:200]
        return sonuc
    except Exception as e:
        rtt = (time.perf_counter() - t0) * 1000
        return {"basarili": False, "http_kodu": None, "rtt_ms": round(rtt, 3),
                "olcum_epoch": time.time(),
                "hata_turu": type(e).__name__, "hata": str(e)[:200]}


def yuzdelik(degerler: list[float], p: float) -> float | None:
    """Doğrusal interpolasyonlu yüzdelik. numpy'a bağımlı olmasın diye elle."""
    if not degerler:
        return None
    s = sorted(degerler)
    if len(s) == 1:
        return round(s[0], 3)
    k = (len(s) - 1) * (p / 100.0)
    alt, ust = int(k), min(int(k) + 1, len(s) - 1)
    return round(s[alt] + (s[ust] - s[alt]) * (k - alt), 3)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--yeniden-basla", action="store_true")
    args = ap.parse_args()

    cfg = konfig.yukle()
    log = logging_setup.kur(cfg, SCRIPT_ADI)
    s_cfg = cfg["solana_arsiv"]
    olcum_klasoru = cfg.yol("olcumler")

    durum_yolu = olcum_klasoru / "04_solana_durum.json"
    sonda_yolu = olcum_klasoru / "04_solana_sondalar.jsonl"
    olay_yolu = olcum_klasoru / "04_solana_olaylar.jsonl"

    if args.yeniden_basla:
        for p in (sonda_yolu, olay_yolu):
            if p.is_file():
                p.rename(p.with_name(p.stem + f".onceki_{int(time.time())}" + p.suffix))

    if durum_yolu.is_file() and not args.yeniden_basla:
        durum = json.loads(durum_yolu.read_text(encoding="utf-8"))
        log.info("Mevcut ölçüm devam ediyor · bitiş: %s", durum["planlanan_bitis_utc"])
    else:
        bas = datetime.now(timezone.utc)
        durum = {
            "planlanan_baslangic_utc": bas.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "planlanan_bitis_utc": (bas + timedelta(hours=float(s_cfg["toplam_sure_saat"]))
                                    ).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "oturumlar": [],
        }
        log.info("Yeni ölçüm · bitiş: %s", durum["planlanan_bitis_utc"])

    bitis_utc = datetime.strptime(durum["planlanan_bitis_utc"], "%Y-%m-%dT%H:%M:%SZ"
                                  ).replace(tzinfo=timezone.utc)
    if datetime.now(timezone.utc) >= bitis_utc:
        log.info("Planlanan bitiş geçmiş; ölçüm tamamlanmış sayılıyor.")
        return 0

    sonda_kaydi = kayit.JsonlKaydedici(sonda_yolu)
    olay_kaydi = kayit.JsonlKaydedici(olay_yolu, oturum_id=sonda_kaydi.oturum_id)

    def olay_yaz(o: dict) -> None:
        olay_kaydi.yaz(o)
        log.info("OLAY · %s · %s", o.get("olay"),
                 json.dumps({k: v for k, v in o.items()
                             if k not in ("olay", "oturum_id")}, ensure_ascii=False)[:300])

    durum.setdefault("oturumlar", []).append({
        "oturum_id": sonda_kaydi.oturum_id,
        "baslangic_utc": provenance.simdi_utc(),
        "onceki_sonda_satiri": sonda_kaydi.onceki_satir_sayisi,
    })
    provenance.atomik_yaz(durum_yolu,
                          json.dumps(durum, ensure_ascii=False, indent=2).encode("utf-8"))
    olay_yaz({"zaman_utc": provenance.simdi_utc(), "olay": "oturum_basladi",
              "oturum_id": sonda_kaydi.oturum_id,
              "onceki_sonda_satiri": sonda_kaydi.onceki_satir_sayisi})

    for hedef_dosya, aciklama in (
        (sonda_yolu, "Solana public RPC 6 saatlik arşiv ölçümü — ham sonda kayıtları"),
        (olay_yolu, "Solana public RPC 6 saatlik arşiv ölçümü — olaylar (429, hata)"),
    ):
        provenance.kunye_yaz(hedef_dosya, provenance.kunye(
            script=SCRIPT_ADI, aciklama=aciklama,
            parametreler={
                "hedef_uc": s_cfg["hedef_uc"],
                "referans_uc": s_cfg["referans_uc"],
                "sonda_araligi_saniye": s_cfg["sonda_araligi_saniye"],
                "planlanan_baslangic_utc": durum["planlanan_baslangic_utc"],
                "planlanan_bitis_utc": durum["planlanan_bitis_utc"],
                "kapsam_notu": "ARŞİV KAYDI — kapatılan bir yolun belgelenmesi. "
                               "Üzerine bir şey inşa edilmeyecek.",
                "tam_config": cfg.ham,
            },
        ))

    oturum = sonda.oturum_olustur()
    oturum.headers["Content-Type"] = "application/json"
    hiz = sonda.HizSiniriYoneticisi(cfg["hiz_siniri"], olay_yaz)
    zaman_asimi = float(s_cfg["zaman_asimi_saniye"])
    aralik = float(s_cfg["sonda_araligi_saniye"])

    t0 = time.monotonic()
    katman = sonda.Katman("solana", aralik, t0)

    rtt_hedef: list[float] = []
    slot_gecikmeleri: list[float] = []
    kod_sayimi: dict[str, int] = {}
    tur = 0

    log.info("=" * 78)
    log.info("SOLANA ARŞİV ÖLÇÜMÜ BAŞLADI")
    log.info("Hedef uç    : %s", s_cfg["hedef_uc"])
    log.info("Referans uç : %s", s_cfg["referans_uc"])
    log.info("Aralık: %.0f sn · bitiş: %s", aralik, durum["planlanan_bitis_utc"])
    log.info("=" * 78)

    try:
        while datetime.now(timezone.utc) < bitis_utc:
            simdi_m = time.monotonic()
            if not katman.hazir_mi(simdi_m):
                time.sleep(min(katman.sonraki_ne_zaman() - time.monotonic(), 2.0))
                continue

            tur += 1
            kayit_satiri: dict[str, Any] = {
                "zaman_utc": provenance.simdi_utc(), "tur": tur,
            }

            # --- Hedef uç ---
            if hiz.askida_mi("hedef", simdi_m):
                kayit_satiri["hedef"] = {"atlandi": True,
                                         "sebep": "hiz_siniri_geri_cekilmesi"}
            else:
                h = slot_sorgula(oturum, s_cfg["hedef_uc"], zaman_asimi)
                kayit_satiri["hedef"] = h
                kod = str(h.get("http_kodu"))
                kod_sayimi[kod] = kod_sayimi.get(kod, 0) + 1
                hiz.sonucu_isle("hedef", h.get("http_kodu"), simdi_m,
                                ek={"uc": s_cfg["hedef_uc"],
                                    "hiz_siniri_basliklari": h.get("hiz_siniri_basliklari")})
                if h["basarili"] and isinstance(h.get("slot"), int):
                    rtt_hedef.append(h["rtt_ms"])

            # --- Referans uç ---
            if hiz.askida_mi("referans", simdi_m):
                kayit_satiri["referans"] = {"atlandi": True,
                                            "sebep": "hiz_siniri_geri_cekilmesi"}
            else:
                r = slot_sorgula(oturum, s_cfg["referans_uc"], zaman_asimi)
                kayit_satiri["referans"] = r
                hiz.sonucu_isle("referans", r.get("http_kodu"), simdi_m,
                                ek={"uc": s_cfg["referans_uc"]})

            # --- Slot farkı ---
            h = kayit_satiri.get("hedef", {})
            r = kayit_satiri.get("referans", {})
            if isinstance(h.get("slot"), int) and isinstance(r.get("slot"), int):
                # İki uç sırayla sorgulanır; aradaki zaman farkı slot farkına
                # karışır. Ham fark da, zaman farkı da kaydedilir ki sonradan
                # düzeltilebilsin. Solana slot süresi ~400 ms'dir.
                zaman_farki_ms = (r["olcum_epoch"] - h["olcum_epoch"]) * 1000
                ham_fark = r["slot"] - h["slot"]
                kayit_satiri["slot_farki"] = {
                    "ham_slot_farki": ham_fark,
                    "olcumler_arasi_ms": round(zaman_farki_ms, 1),
                    "not": "Ham fark, iki ucun sırayla sorgulanmasından kaynaklanan "
                           "zaman kaymasını içerir. Yorumlarken olcumler_arasi_ms "
                           "dikkate alınmalıdır.",
                }
                slot_gecikmeleri.append(float(ham_fark))

            sonda_kaydi.yaz(kayit_satiri)

            if tur % 60 == 0:
                kalan = (bitis_utc - datetime.now(timezone.utc)).total_seconds() / 3600
                log.info("İlerleme · tur=%d rtt_örnek=%d p50=%.1fms p95=%.1fms "
                         "kodlar=%s kalan=%.2f saat",
                         tur, len(rtt_hedef), yuzdelik(rtt_hedef, 50) or -1,
                         yuzdelik(rtt_hedef, 95) or -1, kod_sayimi, kalan)

    except KeyboardInterrupt:
        log.warning("Kullanıcı tarafından durduruldu.")
        olay_yaz({"zaman_utc": provenance.simdi_utc(), "olay": "oturum_kesildi"})
    finally:
        yuzdelikler = [float(p) for p in s_cfg["yuzdelikler"]]
        ozet = {
            "tur_sayisi": tur,
            "rtt_ornek_sayisi": len(rtt_hedef),
            "rtt_yuzdelikleri_ms": {f"p{p:g}": yuzdelik(rtt_hedef, p) for p in yuzdelikler},
            "slot_farki_ornek_sayisi": len(slot_gecikmeleri),
            "slot_farki_yuzdelikleri": {f"p{p:g}": yuzdelik(slot_gecikmeleri, p)
                                        for p in yuzdelikler},
            "http_kodu_dagilimi": kod_sayimi,
            "429_orani_yuzde": round(
                100.0 * kod_sayimi.get("429", 0) / max(1, sum(kod_sayimi.values())), 3),
            "hiz_siniri_ozeti": hiz.ozet(),
        }
        olay_yaz({"zaman_utc": provenance.simdi_utc(), "olay": "oturum_bitti",
                  "bu_oturumda_yazilan": sonda_kaydi.yazilan_satir,
                  "toplam_satir": sonda_kaydi.onceki_satir_sayisi + sonda_kaydi.yazilan_satir,
                  "olcum_tamamlandi": datetime.now(timezone.utc) >= bitis_utc,
                  **ozet})
        durum["son_oturum_ozeti"] = ozet
        durum["tamamlandi"] = datetime.now(timezone.utc) >= bitis_utc
        provenance.atomik_yaz(durum_yolu,
                              json.dumps(durum, ensure_ascii=False, indent=2).encode("utf-8"))
        sonda_kaydi.kapat()
        olay_kaydi.kapat()
        oturum.close()
        log.info("Oturum bitti · %d satır yazıldı · özet: %s",
                 sonda_kaydi.yazilan_satir, json.dumps(ozet, ensure_ascii=False)[:400])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
