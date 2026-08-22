"""ADIM 3 — Ham arşivleri kanonik parquet'e çevirir.

Her (kaynak, piyasa, sembol, zaman dilimi) kombinasyonu tek bir parquet
dosyasına birleştirilir. Birleştirme sırasında:

  * Satırlar kronolojik sıraya sokulur ve bu **fiilen doğrulanır**
    (KuCoin ters kronolojik veriyor; sıra hatası tüm analizi bozar).
  * Tekrarlanan zaman damgaları tespit edilir — silinmez, RAPORLANIR.
  * Kaynağın checksum durumu veriye **taşınır**: `kaynak_checksum_dogrulandi`
    sütunu, parquet şema metadatası ve `.meta.json` künyesi.

ÖNCELİK: 1h ve 1d önce dönüştürülür.

TK-1: her kombinasyon ayrı bir dosyaya atomik yazılır ve tamamlananlar
yeniden işlenmez; süreç her an ölebilir.

Çalıştırma:
    .venv\\Scripts\\python.exe scripts\\11_parquet_donustur.py --zaman-dilimi 1h 1d
    .venv\\Scripts\\python.exe scripts\\11_parquet_donustur.py --yeniden   # baştan
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path
from typing import Any

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from quant import config as konfig
from quant import logging_setup, okuyucu, provenance, saglik

SCRIPT_ADI = "11_parquet_donustur"

# Zaman dilimi -> beklenen mum aralığı (milisaniye). Sıra ve boşluk
# doğrulamasında kullanılır.
ARALIK_MS = {"1m": 60_000, "5m": 300_000, "1h": 3_600_000, "1d": 86_400_000}


def _kombinasyonlar(manifest: dict, zd_suzgeci: list[str] | None,
                    kaynak_suzgeci: list[str] | None) -> dict[tuple, list[dict]]:
    """Manifestteki 'tamam' kayıtları kombinasyona göre gruplar."""
    gruplar: dict[tuple, list[dict]] = defaultdict(list)
    for anahtar, k in manifest["kayitlar"].items():
        if k.get("durum") != "tamam":
            continue
        e = k.get("etiketler") or {}
        if not e:
            continue
        if zd_suzgeci and e.get("zaman_dilimi") not in zd_suzgeci:
            continue
        if kaynak_suzgeci and e.get("kaynak") not in kaynak_suzgeci:
            continue
        g = (e["kaynak"], e["piyasa"], e["sembol"], e["zaman_dilimi"])
        gruplar[g].append({"anahtar": anahtar, **k})
    return gruplar


def _sira_dogrula(df: pd.DataFrame, zd: str, log) -> dict[str, Any]:
    """Birleştirme sonrası kronolojik sırayı FİİLEN doğrular.

    KuCoin günlük dosyaları ters kronolojik satırlar içeriyor ve on binlerce
    küçük dosya birleştiriliyor. Sıranın doğru olduğu VARSAYILMAZ.
    """
    ms = df["acilis_zamani_ms"]
    artan = bool(ms.is_monotonic_increasing)
    kesin_artan = bool(ms.is_unique and artan)

    farklar = ms.diff().dropna()
    beklenen = ARALIK_MS.get(zd)
    geri_adim = int((farklar < 0).sum())
    sifir_adim = int((farklar == 0).sum())

    sonuc = {
        "satir": int(len(df)),
        "artan": artan,
        "kesin_artan": kesin_artan,
        "geri_adim_sayisi": geri_adim,
        "tekrarlanan_zaman_damgasi": sifir_adim,
        "ilk_utc": str(df["acilis_zamani_utc"].iloc[0]) if len(df) else None,
        "son_utc": str(df["acilis_zamani_utc"].iloc[-1]) if len(df) else None,
    }
    if beklenen:
        tam_aralik = int((farklar == beklenen).sum())
        sonuc["beklenen_aralik_ms"] = beklenen
        sonuc["tam_araliktaki_gecis"] = tam_aralik
        sonuc["tam_aralik_orani"] = (round(tam_aralik / len(farklar), 6)
                                     if len(farklar) else None)
        # Boşluklar: beklenenden büyük atlamalar
        bosluk = farklar[farklar > beklenen]
        sonuc["bosluk_sayisi"] = int(len(bosluk))
        sonuc["eksik_mum_tahmini"] = int(((bosluk / beklenen) - 1).sum()) if len(bosluk) else 0
    return sonuc


def donustur(grup_anahtari: tuple, kayitlar: list[dict], cfg, kaynaklar: dict,
             hedef_kok: Path, log) -> dict[str, Any]:
    kaynak, piyasa, sembol, zd = grup_anahtari
    k_cfg = okuyucu.piyasa_bicimi(kaynaklar[kaynak], piyasa)

    parcalar: list[pd.DataFrame] = []
    okunamayan: list[dict] = []
    bicim_raporlari: list[dict] = []
    checksum_dogrulanan = 0
    ham_yollar: list[str] = []

    # Dosyaları DÖNEM'e göre sırala: birleştirme sırası deterministik olsun.
    kayitlar = sorted(kayitlar, key=lambda k: k["etiketler"]["donem"])

    for k in kayitlar:
        yol = Path(k["dosya"])
        # manifest yalnızca dosya adını tutuyor; tam yolu iş listesinden türet
        e = k["etiketler"]
        if kaynak == "binance":
            alt = (hedef_kok.parent / "raw" / "binance" / piyasa / sembol / zd
                   / e["birim"] / k["dosya"])
        elif kaynak == "kucoin":
            alt = hedef_kok.parent / "raw" / "kucoin" / piyasa / sembol / zd / k["dosya"]
        else:
            alt = hedef_kok.parent / "raw" / "gateio" / piyasa / sembol / zd / k["dosya"]
        if not alt.is_file():
            okunamayan.append({"dosya": k["dosya"], "sebep": "diskte yok"})
            continue
        try:
            rapor: dict[str, Any] = {}
            df = okuyucu.oku(alt, k_cfg, e, rapor=rapor)
            bicim_raporlari.append({"dosya": k["dosya"], **rapor})
            parcalar.append(df)
            ham_yollar.append(str(alt.relative_to(konfig.KOK)))
            if (k.get("dogrulama") or {}).get("dogrulandi"):
                checksum_dogrulanan += 1
        except okuyucu.BicimHatasi as ex:
            # K1: okunamayan dosya sessizce atlanmaz, kayda geçer.
            okunamayan.append({"dosya": k["dosya"], "sebep": str(ex)[:200]})

    if not parcalar:
        return {"durum": "veri_yok", "okunamayan": okunamayan,
                "girdi_dosya": len(kayitlar)}

    df = pd.concat(parcalar, ignore_index=True)
    # Birleştirmeden SONRA kronolojik sıraya sok — parça sırası yetmez.
    df = df.sort_values("acilis_zamani_ms", kind="mergesort").reset_index(drop=True)

    sira = _sira_dogrula(df, zd, log)

    # Tekrarlanan zaman damgaları: silinmez, sayılır ve rapora girer.
    tekrar = df["acilis_zamani_ms"].duplicated(keep=False)
    sira["tekrar_eden_satir"] = int(tekrar.sum())

    # --- OTOMATİK SAĞLIK KAPILARI (K7) ---
    donemler = [k["etiketler"]["donem"] for k in kayitlar
                if k["dosya"] not in {o["dosya"] for o in okunamayan}]
    birimler_liste = [k["etiketler"].get("birim", "aylik") for k in kayitlar]
    kapsam = saglik.kapsam_kapisi(df, zd, donemler, birimler_liste,
                                  okunamayan=len(okunamayan),
                                  toplam_dosya=len(kayitlar))
    olcek = saglik.olcek_kapisi(df)
    geri = saglik.geri_doldurma_tespit(df, zd)
    if not kapsam["gecti"]:
        log.error("  %s|%s|%s|%s KAPSAM KAPISI KALDI: %s",
                  kaynak, piyasa, sembol, zd, kapsam["sebep"])
    if not olcek["gecti"]:
        for hs in olcek.get("hassasiyet_sicramalari", [])[:3]:
            log.error("  %s|%s|%s|%s ONDALIK HASSASİYET SIÇRAMASI: %s sütunu "
                      "%s -> %s ortalama hane %.2f -> %.2f",
                      kaynak, piyasa, sembol, zd, hs["sutun"],
                      hs["onceki_ay"], hs["ay"], hs["onceki_ortalama_hane"],
                      hs["ortalama_hane"])
        for sc in olcek["sicramalar"][:3]:
            log.error("  %s|%s|%s|%s ÖLÇEK SIÇRAMASI: %s sütunu %s -> %s "
                      "medyan %.6g -> %.6g (x%.4g)",
                      kaynak, piyasa, sembol, zd, sc["sutun"],
                      sc["onceki_ay"], sc["ay"], sc["onceki_medyan"],
                      sc["medyan"], sc["oran"])

    # --- biçim değişiklikleri: kaynak içinde birim/başlık DEĞİŞMİŞ olabilir ---
    from collections import Counter
    birimler = Counter(r.get("tespit_edilen_birim") for r in bicim_raporlari)
    baslikli = sum(1 for r in bicim_raporlari if r.get("baslik_var"))
    uyusmayan = [r for r in bicim_raporlari
                 if not r.get("uyusuyor") or not r.get("baslik_yapilandirmayla_uyusuyor")]
    bicim_ozeti = {
        "tespit_edilen_birimler": dict(birimler),
        "baslikli_dosya": baslikli,
        "baslıksiz_dosya": len(bicim_raporlari) - baslikli,
        "yapilandirmayla_uyusmayan_dosya": len(uyusmayan),
        "uyusmayan_ornekleri": uyusmayan[:10],
    }
    if len(birimler) > 1 or uyusmayan:
        log.warning("  %s|%s|%s|%s BİÇİM DEĞİŞİKLİĞİ: birimler=%s, "
                    "başlıklı=%d/%d, uyuşmayan=%d",
                    kaynak, piyasa, sembol, zd, dict(birimler), baslikli,
                    len(bicim_raporlari), len(uyusmayan))

    # --- checksum durumunu VERİYE taşı (kullanıcı talebi) ---
    tumu_dogrulandi = checksum_dogrulanan == len(parcalar)
    df["kaynak_checksum_dogrulandi"] = tumu_dogrulandi

    # --- GERİ DOLDURMA bayrağı VERİYE taşınır ---
    # Veri SİLİNMEZ; sınırdan önceki satırlar işaretlenir ki araştırmada ayrı
    # ele alınabilsin. Bu dönem farklı bir üretim hattından gelmiştir.
    df["geri_doldurulmus"] = False
    if geri["tespit_edildi"]:
        df.loc[df.index[:geri["geri_doldurulmus_satir"]], "geri_doldurulmus"] = True
        log.warning("  %s|%s|%s|%s GERİ DOLDURMA: %s öncesi %d satır "
                    "işaretlendi (%s)", kaynak, piyasa, sembol, zd,
                    geri["sinir_utc"][:10], geri["geri_doldurulmus_satir"],
                    [i["isaret"] for i in geri["isaretler"]])

    hedef = hedef_kok / kaynak / piyasa / sembol / f"{zd}.parquet"
    hedef.parent.mkdir(parents=True, exist_ok=True)

    kunye = provenance.kunye(
        script=SCRIPT_ADI,
        aciklama=f"Kanonik mum verisi — {kaynak}/{piyasa}/{sembol}/{zd}",
        parametreler={
            "kaynak": kaynak, "piyasa": piyasa, "sembol": sembol,
            "zaman_dilimi": zd,
            "girdi_dosya_sayisi": len(parcalar),
            "okunamayan_dosya_sayisi": len(okunamayan),
            "checksum_dogrulanan_dosya": checksum_dogrulanan,
            "checksum_dogrulanmayan_dosya": len(parcalar) - checksum_dogrulanan,
            "kaynak_checksum_sunuyor": bool(k_cfg["checksum"].get("var")),
            "sutun_sirasi_kaynakta": k_cfg["sutunlar"],
            "zaman_birimi_kaynakta": k_cfg["zaman_birimi"],
            "ters_kronolojik_kaynak": bool(k_cfg.get("ters_kronolojik")),
            "tam_config": cfg.ham,
        },
        ek={"sira_dogrulamasi": sira, "okunamayan": okunamayan[:50],
            "bicim_degisiklikleri": bicim_ozeti,
            "kapsam_kapisi": kapsam, "olcek_kapisi": olcek,
            "geri_doldurma": geri},
    )

    tablo = pa.Table.from_pandas(df, preserve_index=False)
    meta = dict(tablo.schema.metadata or {})
    meta[b"quant_kunye"] = json.dumps(kunye, ensure_ascii=False).encode("utf-8")
    # Checksum durumu şema metadatasında da AYRICA dursun: künye kaybolsa bile
    # verinin doğrulanmamış bir kaynaktan geldiği okunabilsin.
    meta[b"quant_checksum_dogrulandi"] = str(tumu_dogrulandi).encode("utf-8")
    meta[b"quant_geri_doldurma_siniri_utc"] = str(
        geri.get("sinir_utc") or "").encode("utf-8")
    meta[b"quant_kaynak"] = kaynak.encode("utf-8")
    tablo = tablo.replace_schema_metadata(meta)

    gecici = hedef.with_suffix(".parquet.tmp")
    pq.write_table(tablo, gecici, compression="zstd")
    gecici.replace(hedef)     # TK-1: atomik

    provenance.kunye_yaz(hedef, provenance.kunye(
        script=SCRIPT_ADI,
        aciklama=f"Kanonik mum verisi — {kaynak}/{piyasa}/{sembol}/{zd}",
        parametreler=kunye["parametreler"],
        cikti=hedef,
        ek={"sira_dogrulamasi": sira, "okunamayan": okunamayan[:50],
            "kaynak_checksum_dogrulandi": tumu_dogrulandi,
            "bicim_degisiklikleri": bicim_ozeti,
            "kapsam_kapisi": kapsam, "olcek_kapisi": olcek,
            "geri_doldurma": geri}))

    log.info("  %-8s %-12s %-8s %-3s : %7d satır  %s..%s  "
             "checksum=%s  boşluk=%s",
             kaynak, piyasa, sembol, zd, len(df),
             sira["ilk_utc"][:10] if sira["ilk_utc"] else "-",
             sira["son_utc"][:10] if sira["son_utc"] else "-",
             "EVET" if tumu_dogrulandi else "HAYIR",
             sira.get("bosluk_sayisi"))

    return {
        "durum": "tamam",
        "dosya": str(hedef.relative_to(konfig.KOK)),
        "satir": len(df),
        "girdi_dosya": len(parcalar),
        "okunamayan": okunamayan,
        "checksum_dogrulanan_dosya": checksum_dogrulanan,
        "kaynak_checksum_dogrulandi": tumu_dogrulandi,
        "sira_dogrulamasi": sira,
        "bicim_degisiklikleri": bicim_ozeti,
        "kapsam_kapisi": kapsam,
        "olcek_kapisi": olcek,
        "geri_doldurma": geri,
        "boyut_bayt": hedef.stat().st_size,
    }


def _ham_yolu(kaynak: str, piyasa: str, sembol: str, zd: str,
              k: dict, hedef_kok: Path) -> Path:
    """Manifestteki kaydın tam ham dosya yolunu türetir (donustur ile aynı kural)."""
    e = k["etiketler"]
    if kaynak == "binance":
        return (hedef_kok.parent / "raw" / "binance" / piyasa / sembol / zd
                / e["birim"] / k["dosya"])
    if kaynak == "kucoin":
        return hedef_kok.parent / "raw" / "kucoin" / piyasa / sembol / zd / k["dosya"]
    return hedef_kok.parent / "raw" / "gateio" / piyasa / sembol / zd / k["dosya"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--zaman-dilimi", nargs="*", default=None)
    ap.add_argument("--kaynak", nargs="*", default=None)
    ap.add_argument("--yeniden", action="store_true",
                    help="tamamlanmış parquet dosyalarını da yeniden üret")
    args = ap.parse_args()

    cfg = konfig.yukle()
    log = logging_setup.kur(cfg, SCRIPT_ADI)
    kaynaklar = {k["id"]: k for k in cfg.al("veri.kaynaklar")}

    manifest_yolu = cfg.yol("ham_veri") / "manifest.json"
    manifest = json.loads(manifest_yolu.read_text(encoding="utf-8"))
    hedef_kok = cfg.yol("islenmis_veri")

    gruplar = _kombinasyonlar(manifest, args.zaman_dilimi, args.kaynak)
    log.info("=" * 78)
    log.info("PARQUET DÖNÜŞÜMÜ · %d kombinasyon", len(gruplar))
    log.info("Zaman dilimi süzgeci: %s · kaynak süzgeci: %s",
             args.zaman_dilimi or "hepsi", args.kaynak or "hepsi")
    log.info("=" * 78)

    sonuclar: dict[str, Any] = {}
    for g in sorted(gruplar):
        kaynak, piyasa, sembol, zd = g
        hedef = hedef_kok / kaynak / piyasa / sembol / f"{zd}.parquet"
        etiket = "|".join(g)
        if hedef.is_file() and not args.yeniden:
            # ARTIMLI TAZELİK DENETİMİ (2026-08-22): parquet var ama
            # kombinasyonun ham dosyalarından biri ondan SONRA değiştiyse
            # yeniden üret. Eskiden koşulsuz atlanıyordu — günlük tamamlama
            # dosyaları iniyor ama parquet sonsuza dek eski kalıyordu ve
            # bunu hiçbir şey söylemiyordu (sessiz bayatlık, K1 sınıfı).
            pq_zaman = hedef.stat().st_mtime
            bayat = any(
                (y := _ham_yolu(kaynak, piyasa, sembol, zd, k, hedef_kok)).is_file()
                and y.stat().st_mtime > pq_zaman
                for k in gruplar[g])
            if not bayat:
                log.info("  %-46s güncel, atlanıyor", etiket)
                sonuclar[etiket] = {"durum": "atlandi"}
                continue
            log.info("  %-46s ham veri değişti — yeniden üretiliyor", etiket)
        try:
            sonuclar[etiket] = donustur(g, gruplar[g], cfg, kaynaklar,
                                        hedef_kok, log)
        except Exception as e:
            log.exception("  %s dönüştürülürken hata", etiket)
            sonuclar[etiket] = {"durum": "hata",
                                "hata": f"{type(e).__name__}: {e}"}

    tamam = [v for v in sonuclar.values() if v.get("durum") == "tamam"]
    hatali = {a: v for a, v in sonuclar.items()
              if v.get("durum") not in ("tamam", "atlandi")}
    sirasiz = {a: v["sira_dogrulamasi"] for a, v in sonuclar.items()
               if v.get("durum") == "tamam"
               and not v["sira_dogrulamasi"]["artan"]}
    dogrulanmayan = [a for a, v in sonuclar.items()
                     if v.get("durum") == "tamam"
                     and not v.get("kaynak_checksum_dogrulandi")]
    kapsam_kalan = {a: v["kapsam_kapisi"] for a, v in sonuclar.items()
                    if v.get("durum") == "tamam"
                    and not v["kapsam_kapisi"]["gecti"]}
    olcek_kalan = {a: {"buyukluk": v["olcek_kapisi"]["sicramalar"],
                       "hassasiyet": v["olcek_kapisi"].get("hassasiyet_sicramalari", [])}
                   for a, v in sonuclar.items()
                   if v.get("durum") == "tamam" and not v["olcek_kapisi"]["gecti"]}

    ozet = {
        "calistirildi_utc": provenance.simdi_utc(),
        "kombinasyon_sayisi": len(gruplar),
        "donusturulen": len(tamam),
        "toplam_satir": sum(v["satir"] for v in tamam),
        "toplam_bayt": sum(v["boyut_bayt"] for v in tamam),
        "sirasiz_kombinasyonlar": sirasiz,
        "kapsam_kapisi_kalanlar": kapsam_kalan,
        "olcek_kapisi_kalanlar": olcek_kalan,
        "checksum_dogrulanmayan_kombinasyonlar": dogrulanmayan,
        "geri_doldurulmus_kombinasyonlar": {
            a: v["geri_doldurma"] for a, v in sonuclar.items()
            if v.get("durum") == "tamam" and v["geri_doldurma"]["tespit_edildi"]},
        "hatali": hatali,
        "kombinasyonlar": sonuclar,
    }
    hedef = cfg.yol("olcumler") / "11_parquet_donusum_ozeti.json"
    provenance.atomik_yaz(hedef, json.dumps(ozet, ensure_ascii=False,
                                            indent=2).encode("utf-8"))
    provenance.kunye_yaz(hedef, provenance.kunye(
        script=SCRIPT_ADI, aciklama="Parquet dönüşüm özeti",
        parametreler={"zaman_dilimi": args.zaman_dilimi,
                      "kaynak": args.kaynak, "tam_config": cfg.ham},
        cikti=hedef))

    log.info("=" * 78)
    log.info("Dönüştürülen: %d kombinasyon · %s satır · %.1f MB",
             len(tamam), f"{ozet['toplam_satir']:,}",
             ozet["toplam_bayt"] / 1024 / 1024)
    if dogrulanmayan:
        log.warning("CHECKSUM DOĞRULANMAYAN kaynaktan gelen %d kombinasyon: %s",
                    len(dogrulanmayan), dogrulanmayan[:4])
    if sirasiz:
        log.error("SIRASIZ %d kombinasyon: %s", len(sirasiz), list(sirasiz)[:4])
    if kapsam_kalan:
        log.error("KAPSAM KAPISI KALAN %d kombinasyon: %s",
                  len(kapsam_kalan), list(kapsam_kalan)[:4])
    if olcek_kalan:
        log.error("ÖLÇEK SIÇRAMASI olan %d kombinasyon: %s",
                  len(olcek_kalan), list(olcek_kalan)[:4])
    if hatali:
        log.error("HATALI %d kombinasyon: %s", len(hatali), list(hatali)[:4])
    log.info("Özet: %s", hedef)
    return 0 if not (hatali or sirasiz or kapsam_kalan) else 1


if __name__ == "__main__":
    raise SystemExit(main())
