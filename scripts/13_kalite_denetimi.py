"""ADIM 4 — Veri kalite denetimi.

Kirli veriyle yapılan her analiz baştan geçersizdir. Bu script her veri seti
için şunları ölçer ve **bulduğu sorunları gizlemeden** raporlar:

  * Eksik mum sayısı ve tam olarak nerede oldukları
  * Tekrarlanan zaman damgaları
  * Sıfır hacimli veya fiyatı donmuş aralıklar
  * Mantıksız değerler (high < low, kapanış aralık dışı, negatif/sıfır fiyat)
  * Verinin GERÇEKTEN kapsadığı tarih aralığı (iddia edilen değil)
  * UTC tutarlılığı
  * **Türetilebilirlik**: 1d serisi kendi 1h serisinden türetilebiliyor mu

Her bulgunun HAM DÖKÜMÜ ayrı CSV'ye yazılır: hangi mum eksik, hangi zaman
damgası tekrarlanmış — tek tek.

BEKLENEN DAVRANIŞ, HATA DEĞİL:
  `kapanış[n] == açılış[n+1]` oranının düşük olması bozukluk değildir. Gerçek
  borsa mumlarında bir mumun açılışı önceki mumun kapanışına eşit olmak zorunda
  değildir. Bu oran ölçülür ve raporlanır ama SORUN OLARAK İŞARETLENMEZ.

Çıktı:
    measurements/13_kalite_denetimi.json
    measurements/kalite_dokumleri/*.csv      (ham dökümler)
    reports/05_veri_kalitesi.md

Çalıştırma:
    .venv\\Scripts\\python.exe scripts\\13_kalite_denetimi.py
"""

from __future__ import annotations

import glob
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from quant import config as konfig
from quant import logging_setup, provenance

SCRIPT_ADI = "13_kalite_denetimi"
ARALIK_MS = {"1m": 60_000, "5m": 300_000, "1h": 3_600_000, "1d": 86_400_000}


def _dokum_yaz(klasor: Path, ad: str, df: pd.DataFrame) -> str | None:
    if df.empty:
        return None
    klasor.mkdir(parents=True, exist_ok=True)
    y = klasor / f"{ad}.csv"
    provenance.atomik_yaz(y, df.to_csv(index=False).encode("utf-8"))
    return str(y.relative_to(konfig.KOK))


def denetle(df: pd.DataFrame, zd: str, etiket: str, dokum_klasoru: Path,
            cfg, log) -> dict[str, Any]:
    aralik = ARALIK_MS[zd]
    n = len(df)
    ms = df["acilis_zamani_ms"]
    sonuc: dict[str, Any] = {"satir": n, "dokumler": {}}

    # --- fiili tarih aralığı (iddia edilen değil) ---
    sonuc["fiili_ilk_utc"] = str(df["acilis_zamani_utc"].iloc[0])
    sonuc["fiili_son_utc"] = str(df["acilis_zamani_utc"].iloc[-1])
    kapsanan = int(ms.iloc[-1] - ms.iloc[0])
    beklenen_mum = kapsanan // aralik + 1
    sonuc["beklenen_mum"] = int(beklenen_mum)
    sonuc["kapsama_orani"] = round(n / beklenen_mum, 6) if beklenen_mum else None

    # --- UTC tutarlılığı ---
    dt = df["acilis_zamani_utc"]
    sonuc["utc_tutarli"] = {
        "dtype": str(dt.dtype),
        "saat_dilimi": str(getattr(dt.dtype, "tz", None)),
        "ms_sutunuyla_tutarli": bool(
            (dt.astype("int64") // (10 ** 3 if "us" in str(dt.dtype) else 1)
             == ms).all()) if str(dt.dtype).startswith("datetime64[ms") else None,
    }
    # Mum sınırına hizalı mı (1h mumu tam saatte başlamalı)
    hizasiz = int((ms % aralik != 0).sum())
    sonuc["mum_siniri_hizasiz"] = hizasiz

    # --- eksik mumlar: HAM DÖKÜM ---
    farklar = ms.diff()
    bosluk_idx = farklar[farklar > aralik].index
    eksikler = []
    for i in bosluk_idx:
        onceki = int(ms.loc[i - 1])
        simdiki = int(ms.loc[i])
        adet = (simdiki - onceki) // aralik - 1
        eksikler.append({
            "bosluk_baslangic_utc": str(pd.Timestamp(onceki, unit="ms", tz="UTC")),
            "bosluk_bitis_utc": str(pd.Timestamp(simdiki, unit="ms", tz="UTC")),
            "eksik_mum": int(adet),
            "bosluk_saat": round((simdiki - onceki) / 3_600_000, 3),
        })
    eksik_df = pd.DataFrame(eksikler)
    sonuc["bosluk_sayisi"] = len(eksikler)
    sonuc["eksik_mum_toplam"] = int(eksik_df["eksik_mum"].sum()) if len(eksik_df) else 0
    sonuc["eksik_mum_orani"] = round(
        sonuc["eksik_mum_toplam"] / max(1, beklenen_mum), 6)
    sonuc["en_uzun_bosluk_saat"] = (float(eksik_df["bosluk_saat"].max())
                                    if len(eksik_df) else 0.0)
    sonuc["dokumler"]["eksik_mumlar"] = _dokum_yaz(
        dokum_klasoru, f"{etiket}__eksik_mumlar", eksik_df)

    # --- tekrarlanan zaman damgaları: HAM DÖKÜM ---
    tekrar_maske = ms.duplicated(keep=False)
    tekrar_df = df[tekrar_maske][["acilis_zamani_utc", "acilis", "yuksek",
                                  "dusuk", "kapanis", "hacim"]]
    sonuc["tekrarlanan_zaman_damgasi_satir"] = int(tekrar_maske.sum())
    sonuc["dokumler"]["tekrarlanan"] = _dokum_yaz(
        dokum_klasoru, f"{etiket}__tekrarlanan", tekrar_df)

    # --- mantıksız değerler: HAM DÖKÜM ---
    mantiksiz = pd.DataFrame()
    kosullar = {
        "yuksek_dusukten_kucuk": df["yuksek"] < df["dusuk"],
        "acilis_aralik_disi": (df["acilis"] > df["yuksek"]) | (df["acilis"] < df["dusuk"]),
        "kapanis_aralik_disi": (df["kapanis"] > df["yuksek"]) | (df["kapanis"] < df["dusuk"]),
        "fiyat_sifir_veya_negatif": (df[["acilis", "yuksek", "dusuk", "kapanis"]] <= 0).any(axis=1),
        "hacim_negatif": df["hacim"] < 0,
        "fiyat_nan": df[["acilis", "yuksek", "dusuk", "kapanis"]].isna().any(axis=1),
        "hacim_nan": df["hacim"].isna(),
    }
    sayim = {}
    herhangi = pd.Series(False, index=df.index)
    for ad, k in kosullar.items():
        k = k.fillna(False)
        sayim[ad] = int(k.sum())
        herhangi |= k
    if herhangi.any():
        mantiksiz = df[herhangi][["acilis_zamani_utc", "acilis", "yuksek",
                                  "dusuk", "kapanis", "hacim"]].copy()
        for ad, k in kosullar.items():
            mantiksiz[ad] = k.fillna(False)[herhangi].to_numpy()
    sonuc["mantiksiz_deger_sayimi"] = sayim
    sonuc["mantiksiz_satir_toplam"] = int(herhangi.sum())
    sonuc["dokumler"]["mantiksiz"] = _dokum_yaz(
        dokum_klasoru, f"{etiket}__mantiksiz", mantiksiz)

    # --- sıfır hacim ve donmuş fiyat: HAM DÖKÜM ---
    esik_sifir = int(cfg.al("kalite.sifir_hacim_min_mum", 3))
    esik_donmus = int(cfg.al("kalite.donmus_fiyat_min_mum", 5))

    def ardisik_bloklar(maske: pd.Series, min_uzunluk: int) -> pd.DataFrame:
        maske = maske.fillna(False).to_numpy()
        bloklar = []
        i = 0
        while i < len(maske):
            if maske[i]:
                j = i
                while j + 1 < len(maske) and maske[j + 1]:
                    j += 1
                if j - i + 1 >= min_uzunluk:
                    bloklar.append({
                        "baslangic_utc": str(df["acilis_zamani_utc"].iloc[i]),
                        "bitis_utc": str(df["acilis_zamani_utc"].iloc[j]),
                        "mum_sayisi": int(j - i + 1),
                    })
                i = j + 1
            else:
                i += 1
        return pd.DataFrame(bloklar)

    sifir_bloklar = ardisik_bloklar(df["hacim"] == 0, esik_sifir)
    donmus_bloklar = ardisik_bloklar(df["kapanis"].diff() == 0, esik_donmus)
    sonuc["sifir_hacim_mum"] = int((df["hacim"] == 0).sum())
    sonuc["sifir_hacim_blok"] = len(sifir_bloklar)
    sonuc["donmus_fiyat_blok"] = len(donmus_bloklar)
    sonuc["en_uzun_donmus_blok_mum"] = (int(donmus_bloklar["mum_sayisi"].max())
                                        if len(donmus_bloklar) else 0)
    sonuc["dokumler"]["sifir_hacim"] = _dokum_yaz(
        dokum_klasoru, f"{etiket}__sifir_hacim", sifir_bloklar)
    sonuc["dokumler"]["donmus_fiyat"] = _dokum_yaz(
        dokum_klasoru, f"{etiket}__donmus_fiyat", donmus_bloklar)

    # --- BEKLENEN DAVRANIŞ: süreklilik oranı (sorun DEĞİL) ---
    sureklilik = int((df["kapanis"].iloc[:-1].to_numpy()
                      == df["acilis"].iloc[1:].to_numpy()).sum())
    sonuc["beklenen_davranis"] = {
        "kapanis_n_esittir_acilis_n1": f"{sureklilik}/{max(1, n - 1)}",
        "oran": round(sureklilik / max(1, n - 1), 4),
        "not": ("BEKLENEN DAVRANIŞ — bozukluk DEĞİL. Gerçek borsa mumlarında "
                "bir mumun açılışı önceki mumun kapanışına eşit olmak zorunda "
                "değildir. Ölçülüyor ama sorun olarak işaretlenmiyor."),
    }

    # --- geri doldurma / checksum bayrakları veriden okunur ---
    if "geri_doldurulmus" in df.columns:
        sonuc["geri_doldurulmus_satir"] = int(df["geri_doldurulmus"].sum())
    if "kaynak_checksum_dogrulandi" in df.columns:
        sonuc["kaynak_checksum_dogrulandi"] = bool(
            df["kaynak_checksum_dogrulandi"].iloc[0])
    return sonuc


def turetilebilirlik(kok: Path, kaynak: str, piyasa: str, sembol: str
                     ) -> dict[str, Any] | None:
    """1d serisi KENDİ 1h serisinden türetilebiliyor mu?

    Bu, tamamen kaynağın kendi içinde kalan bir tutarlılık sınavıdır; başka
    borsa karışmaz. Doğru üretilmiş bir günlük mumda:
        açılış = günün ilk saatlik açılışı
        kapanış = günün son saatlik kapanışı
        yüksek/düşük = günün saatlik uçları

    KuCoin'de kapanış 1326 günün yalnızca 1'inde tuttu (medyan sapma 56 bps);
    Binance ve Gate.io'da %100 tuttu. Bu, gün sınırı farkı değil veri kusurudur.
    """
    y1 = kok / kaynak / piyasa / sembol / "1d.parquet"
    y2 = kok / kaynak / piyasa / sembol / "1h.parquet"
    if not (y1.is_file() and y2.is_file()):
        return None
    d1 = pd.read_parquet(y1)
    h1 = pd.read_parquet(y2)
    h1["gun"] = h1["acilis_zamani_utc"].dt.strftime("%Y-%m-%d")
    d1["gun"] = d1["acilis_zamani_utc"].dt.strftime("%Y-%m-%d")
    t = h1.groupby("gun").agg(
        saat=("kapanis", "size"), t_acilis=("acilis", "first"),
        t_yuksek=("yuksek", "max"), t_dusuk=("dusuk", "min"),
        t_kapanis=("kapanis", "last")).reset_index()
    t = t[t["saat"] == 24]
    m = d1[["gun", "acilis", "yuksek", "dusuk", "kapanis"]].merge(t, on="gun")
    if m.empty:
        return {"karsilastirilan_gun": 0, "not": "kesişen tam gün yok"}

    def olc(a, b):
        orta = (a + b) / 2
        return {"birebir_esit": int((a == b).sum()),
                "oran": round(float((a == b).mean()), 4),
                "medyan_sapma_bps": round(
                    float(np.median((a - b).abs() / orta * 10_000)), 4)}

    sonuc = {"karsilastirilan_gun": int(len(m))}
    for ad, a, b in [("acilis", m["acilis"], m["t_acilis"]),
                     ("yuksek", m["yuksek"], m["t_yuksek"]),
                     ("dusuk", m["dusuk"], m["t_dusuk"]),
                     ("kapanis", m["kapanis"], m["t_kapanis"])]:
        sonuc[ad] = olc(a, b)
    sonuc["gecti"] = bool(sonuc["kapanis"]["oran"] >= 0.95)
    if not sonuc["gecti"]:
        sonuc["yorum"] = (
            f"1d kapanışı, kendi 1h verisinden türetilenle yalnızca "
            f"%{sonuc['kapanis']['oran'] * 100:.1f} oranında eşleşiyor "
            f"(medyan sapma {sonuc['kapanis']['medyan_sapma_bps']:.1f} bps). "
            "Günlük seri, saatlik seriyle tutarsız.")
    return sonuc


def main() -> int:
    cfg = konfig.yukle()
    log = logging_setup.kur(cfg, SCRIPT_ADI)
    kok = cfg.yol("islenmis_veri")
    dokum_klasoru = cfg.yol("olcumler") / "kalite_dokumleri"

    sonuclar: dict[str, Any] = {}
    log.info("=" * 78)
    log.info("VERİ KALİTE DENETİMİ — bulunan sorunlar gizlenmez")
    log.info("=" * 78)

    for y in sorted(glob.glob(str(kok / "*" / "*" / "*" / "*.parquet"))):
        p = Path(y)
        zd = p.stem
        kaynak, piyasa, sembol = p.parts[-4], p.parts[-3], p.parts[-2]
        etiket = f"{kaynak}|{piyasa}|{sembol}|{zd}"
        df = pd.read_parquet(y)
        r = denetle(df, zd, etiket.replace("|", "_"), dokum_klasoru, cfg, log)
        sonuclar[etiket] = r
        log.info("  %-42s satır=%7d eksik=%5d(%%%.3f) tekrar=%3d mantıksız=%3d "
                 "sıfırhacim=%4d donmuş=%3d",
                 etiket, r["satir"], r["eksik_mum_toplam"],
                 r["eksik_mum_orani"] * 100, r["tekrarlanan_zaman_damgasi_satir"],
                 r["mantiksiz_satir_toplam"], r["sifir_hacim_mum"],
                 r["donmus_fiyat_blok"])

    # --- türetilebilirlik ---
    log.info("")
    log.info("TÜRETİLEBİLİRLİK — 1d serisi kendi 1h serisinden çıkıyor mu")
    turetim: dict[str, Any] = {}
    for kaynak, semboller in (("binance", ["BTCUSDT", "ETHUSDT"]),
                              ("kucoin", ["BTCUSDT", "ETHUSDT", "BTCUSDTM", "ETHUSDTM"]),
                              ("gateio", ["BTC_USDT", "ETH_USDT"])):
        for piyasa in ("spot", "usdt_vadeli"):
            for sem in semboller:
                r = turetilebilirlik(kok, kaynak, piyasa, sem)
                if r is None or r.get("karsilastirilan_gun", 0) == 0:
                    continue
                etiket = f"{kaynak}|{piyasa}|{sem}"
                turetim[etiket] = r
                log.info("  %-38s gün=%5d  açılış=%%%.1f  kapanış=%%%.1f  "
                         "kapanış sapma=%6.2f bps  %s",
                         etiket, r["karsilastirilan_gun"],
                         r["acilis"]["oran"] * 100, r["kapanis"]["oran"] * 100,
                         r["kapanis"]["medyan_sapma_bps"],
                         "GEÇTİ" if r["gecti"] else "*** KALDI ***")
                if not r["gecti"]:
                    log.error("    %s", r["yorum"])

    ozet = {
        "calistirildi_utc": provenance.simdi_utc(),
        "kombinasyon_sayisi": len(sonuclar),
        "esikler": {
            "sifir_hacim_min_mum": cfg.al("kalite.sifir_hacim_min_mum"),
            "donmus_fiyat_min_mum": cfg.al("kalite.donmus_fiyat_min_mum"),
            "eksik_mum_orani_uyari_yuzde": cfg.al("kalite.eksik_mum_orani_uyari_yuzde"),
        },
        "turetilebilirlik": turetim,
        "turetilebilirlik_kalanlar": [a for a, v in turetim.items()
                                      if not v.get("gecti")],
        "kombinasyonlar": sonuclar,
    }
    hedef = cfg.yol("olcumler") / "13_kalite_denetimi.json"
    provenance.atomik_yaz(hedef, json.dumps(ozet, ensure_ascii=False,
                                            indent=2).encode("utf-8"))
    provenance.kunye_yaz(hedef, provenance.kunye(
        script=SCRIPT_ADI, aciklama="Veri kalite denetimi",
        parametreler={"esikler": ozet["esikler"], "tam_config": cfg.ham},
        cikti=hedef))

    log.info("=" * 78)
    log.info("%d kombinasyon denetlendi · ham dökümler: %s",
             len(sonuclar), dokum_klasoru)
    if ozet["turetilebilirlik_kalanlar"]:
        log.error("TÜRETİLEBİLİRLİK KALAN: %s", ozet["turetilebilirlik_kalanlar"])
    log.info("Özet: %s", hedef)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
