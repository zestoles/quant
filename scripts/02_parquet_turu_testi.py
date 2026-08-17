"""Parquet gidiş-dönüş testi — Python 3.14 / pyarrow uyumluluk KAPISI.

Python 3.14, pandas 3.x ve pyarrow 25 kombinasyonu bu projede doğrulanmadı.
Veri indirmeye başlamadan önce parquet'in taşıyacağı şeyleri BİT SEVİYESİNDE
koruduğunu kanıtlamamız gerekiyor. Bozuk bir dönüşüm, aylar sonra fark edilecek
sessiz bir veri hatasına dönüşür.

Test edilenler:
  1. Yuvarlama HATASI YOK — her float geri okunduğunda bit-bit aynı
  2. Veri tipleri korunuyor (int64, float64, datetime64[ns, UTC], string)
  3. Zaman damgaları: saat dilimi ve nanosaniye hassasiyeti korunuyor
  4. NaN'lar NaN olarak geri geliyor, 0'a veya null'a dönüşmüyor
  5. Satır sırası korunuyor
  6. Künye şema metadatasına gömülüyor ve geri okunabiliyor
  7. Sıkıştırma kodekleri çalışıyor (snappy, zstd)
  8. Aynı veriyi iki kez yazmak bayt-bayt aynı dosya üretiyor mu
     (kabul kriteri #1 için: yeniden üretilebilirlik)

Başarısız olursa: DUR. Format kendi başına değiştirilmez.

Çalıştırma:
    .venv\\Scripts\\python.exe scripts\\02_parquet_turu_testi.py
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from quant import config as konfig
from quant import logging_setup, provenance

SCRIPT_ADI = "02_parquet_turu_testi"


def temsili_cerceve() -> pd.DataFrame:
    """Gerçek OHLCV verisinin taşıdığı zor durumları içeren küçük bir çerçeve.

    Kolay değerlerle test etmek anlamsız; buraya bilerek zor değerler konuyor.
    """
    n = 500
    # Arşivlerin verdiği biçim: epoch milisaniye, int64
    baslangic_ms = 1_502_942_400_000  # 2017-08-17T04:00:00Z — Binance BTC/USDT başı civarı
    acilis_ms = baslangic_ms + np.arange(n, dtype=np.int64) * 60_000

    rng = np.random.default_rng(20260817)
    kapanis = 4261.48 + rng.normal(0, 50, n)

    # Bilerek zor float değerleri — yuvarlama hatası varsa burada yakalanır
    kapanis[0] = 0.1 + 0.2                    # klasik ikili gösterim tuzağı
    kapanis[1] = 1e-8                         # satoshi mertebesi
    kapanis[2] = 99_999_999.123456789         # büyük + uzun ondalık
    kapanis[3] = np.nextafter(4261.48, 1e9)   # bir ULP komşusu
    kapanis[4] = float(np.finfo(np.float64).tiny)   # en küçük normal sayı
    kapanis[5] = float(5e-324)                # subnormal
    kapanis[6] = 0.0
    kapanis[7] = -0.0                         # işaretli sıfır: bit farkı var
    kapanis[8] = np.nan                       # veri boşluğu

    hacim = np.abs(rng.normal(12.5, 4, n))
    hacim[10:13] = 0.0                        # sıfır hacimli mumlar gerçektir

    # DİKKAT: pandas 3.x, unit="ms" ile üretilen sütunu datetime64[ns]'e
    # YÜKSELTMEZ; datetime64[ms, UTC] olarak bırakır. Bu projede hiçbir yerde
    # "zaman damgası nanosaniyedir" varsayımı yapılmamalı — birim daima
    # dtype'tan okunmalı.
    #
    # Ayrıca nanosaniye hassasiyetinin de hayatta kaldığını ayrıca sınamak için
    # bilerek ns çözünürlüklü, milisaniyeye bölünmeyen bir sütun ekleniyor.
    ns_degerler = acilis_ms.astype("int64") * 1_000_000 + np.arange(n, dtype=np.int64) * 7 + 1
    return pd.DataFrame({
        "acilis_zamani_ms": acilis_ms,
        "acilis_zamani_utc": pd.to_datetime(acilis_ms, unit="ms", utc=True),
        "ns_hassas_zaman": pd.to_datetime(ns_degerler, unit="ns", utc=True),
        "acilis": kapanis - 1.5,
        "yuksek": kapanis + 2.25,
        "dusuk": kapanis - 3.75,
        "kapanis": kapanis,
        "hacim": hacim,
        "islem_sayisi": rng.integers(0, 5000, n).astype("int64"),
        "borsa": pd.Series(["binance"] * n, dtype="string"),
        "sembol": pd.Series(["BTC/USDT"] * n, dtype="string"),
    })


def bit_bit_ayni(a: pd.Series, b: pd.Series) -> bool:
    """İki float serisini BİT seviyesinde karşılaştırır.

    `==` kullanılmaz: NaN != NaN'dır ve -0.0 == 0.0'dır. Biz her ikisini de
    farklı görmek istiyoruz, çünkü veri bütünlüğünü test ediyoruz.
    """
    return a.to_numpy().view(np.uint8).tobytes() == b.to_numpy().view(np.uint8).tobytes()


def main() -> int:
    cfg = konfig.yukle()
    log = logging_setup.kur(cfg, SCRIPT_ADI)

    calisma = cfg.yol("olcumler") / "parquet_turu_testi"
    calisma.mkdir(parents=True, exist_ok=True)

    df = temsili_cerceve()
    log.info("Test çerçevesi: %d satır, %d sütun", len(df), len(df.columns))
    log.info("Sürümler: pandas=%s pyarrow=%s numpy=%s",
             pd.__version__, pa.__version__, np.__version__)

    sonuclar: list[dict] = []

    def kaydet(ad: str, gecti: bool, detay: str) -> None:
        sonuclar.append({"kontrol": ad, "gecti": bool(gecti), "detay": detay})
        log.info("%-38s %s", ad, "GEÇTİ" if gecti else "*** KALDI ***")

    # -- Künye: şema metadatasına gömülecek -------------------------------
    gomulu_kunye = provenance.kunye(
        script=SCRIPT_ADI,
        aciklama="Parquet gidiş-dönüş testi çerçevesi",
        parametreler={"satir_sayisi": len(df), "tam_config": cfg.ham},
    )

    kodekler = ["snappy", "zstd"]
    yazilan: dict[str, Path] = {}

    for kodek in kodekler:
        tablo = pa.Table.from_pandas(df, preserve_index=False)
        mevcut_meta = dict(tablo.schema.metadata or {})
        mevcut_meta[b"quant_kunye"] = json.dumps(
            gomulu_kunye, ensure_ascii=False
        ).encode("utf-8")
        tablo = tablo.replace_schema_metadata(mevcut_meta)

        yol = calisma / f"turu_testi_{kodek}.parquet"
        pq.write_table(tablo, yol, compression=kodek)
        yazilan[kodek] = yol
        log.info("Yazıldı: %s (%s, %.1f KB)", yol.name, kodek, yol.stat().st_size / 1024)

    # Aşağıdaki kontroller zstd dosyası üzerinden yapılır; kodek karşılaştırması ayrı.
    geri = pd.read_parquet(yazilan["zstd"])

    # -- 1. Şekil ve sıra --------------------------------------------------
    kaydet(
        "sekil_ve_satir_sirasi",
        geri.shape == df.shape
        and list(geri.columns) == list(df.columns)
        and geri["acilis_zamani_ms"].equals(df["acilis_zamani_ms"]),
        f"şekil {df.shape} -> {geri.shape}; sütun sırası ve zaman sırası korunuyor",
    )

    # -- 2. Veri tipleri ---------------------------------------------------
    tip_farklari = {
        s: (str(df[s].dtype), str(geri[s].dtype))
        for s in df.columns if str(df[s].dtype) != str(geri[s].dtype)
    }
    kaydet(
        "veri_tipleri_korunuyor",
        not tip_farklari,
        "tüm tipler aynı" if not tip_farklari else f"FARKLAR: {tip_farklari}",
    )

    # -- 3. Float'lar bit-bit aynı ----------------------------------------
    float_sutunlar = ["acilis", "yuksek", "dusuk", "kapanis", "hacim"]
    bozulan = [s for s in float_sutunlar if not bit_bit_ayni(df[s], geri[s])]
    kaydet(
        "floatlar_bit_bit_ayni",
        not bozulan,
        f"{len(float_sutunlar)} float sütunun tamamı bit seviyesinde aynı"
        if not bozulan else f"BOZULAN SÜTUNLAR: {bozulan}",
    )

    # -- 4. Zor değerler tek tek ------------------------------------------
    zor = {
        "0.1+0.2": 0, "1e-8": 1, "buyuk_uzun_ondalik": 2, "bir_ulp_komsusu": 3,
        "en_kucuk_normal": 4, "subnormal": 5, "sifir": 6, "eksi_sifir": 7, "nan": 8,
    }
    zor_sonuc = {}
    for ad, i in zor.items():
        o, y = df["kapanis"].iloc[i], geri["kapanis"].iloc[i]
        # Bit karşılaştırması: NaN ve -0.0 doğru şekilde ayırt edilir
        ayni = np.float64(o).tobytes() == np.float64(y).tobytes()
        zor_sonuc[ad] = {"orijinal": repr(o), "geri_okunan": repr(y), "ayni": bool(ayni)}
    zor_bozuk = [a for a, v in zor_sonuc.items() if not v["ayni"]]
    kaydet(
        "zor_float_degerleri",
        not zor_bozuk,
        f"{len(zor)} zor değerin tamamı korunuyor (subnormal, -0.0, NaN, 1 ULP dâhil)"
        if not zor_bozuk else f"BOZULAN: {zor_bozuk}",
    )

    # -- 5. NaN ve sıfır hacim --------------------------------------------
    nan_korundu = bool(pd.isna(geri["kapanis"].iloc[8])) and geri["kapanis"].isna().sum() == 1
    sifir_hacim_korundu = bool((geri["hacim"].iloc[10:13] == 0.0).all())
    kaydet(
        "nan_ve_sifir_hacim",
        nan_korundu and sifir_hacim_korundu,
        f"NaN sayısı orijinal={int(df['kapanis'].isna().sum())} "
        f"geri={int(geri['kapanis'].isna().sum())}; sıfır hacimli 3 mum korundu="
        f"{sifir_hacim_korundu}",
    )

    # -- 6. Zaman damgaları: saat dilimi ve hassasiyet ---------------------
    # Birim VARSAYILMAZ, dtype'tan okunur. pandas 3.x kaynak çözünürlüğünü korur.
    def _birim(s: pd.Series) -> str:
        return s.dtype.unit  # "s" | "ms" | "us" | "ns"

    BIRIM_CARPANI = {"s": 1_000, "ms": 1, "us": 1 / 1_000, "ns": 1 / 1_000_000}

    zaman_sutunlari = ["acilis_zamani_utc", "ns_hassas_zaman"]
    zaman_ayrinti = {}
    for s in zaman_sutunlari:
        zaman_ayrinti[s] = {
            "dtype_orijinal": str(df[s].dtype),
            "dtype_geri": str(geri[s].dtype),
            "dtype_ayni": str(df[s].dtype) == str(geri[s].dtype),
            "ham_degerler_ayni": bool(
                (df[s].astype("int64").to_numpy() == geri[s].astype("int64").to_numpy()).all()
            ),
            "saat_dilimi": str(getattr(geri[s].dtype, "tz", None)),
        }

    # ms sütunu ile UTC sütunu hâlâ tutarlı mı — birim dtype'tan alınarak
    birim = _birim(geri["acilis_zamani_utc"])
    ham = geri["acilis_zamani_utc"].astype("int64")
    ms_karsiligi = (ham * BIRIM_CARPANI[birim]).astype("int64")
    tutarli = bool((ms_karsiligi == geri["acilis_zamani_ms"]).all())

    # ns sütunundaki 1 ns'lik kaydırma hayatta kaldı mı (yuvarlanmadı mı)
    ns_kalinti_korundu = bool(
        (geri["ns_hassas_zaman"].astype("int64") % 1_000_000 != 0).all()
    )

    hepsi_ok = (
        all(v["dtype_ayni"] and v["ham_degerler_ayni"] for v in zaman_ayrinti.values())
        and tutarli
        and ns_kalinti_korundu
        and all(v["saat_dilimi"] == "UTC" for v in zaman_ayrinti.values())
    )
    kaydet(
        "zaman_damgasi_utc_ve_hassasiyet",
        hepsi_ok,
        f"ms sütunu dtype={zaman_ayrinti['acilis_zamani_utc']['dtype_geri']}, "
        f"ns sütunu dtype={zaman_ayrinti['ns_hassas_zaman']['dtype_geri']}; "
        f"ham değerler aynı=True; saat dilimi UTC korunuyor; "
        f"ms/UTC tutarlılığı={tutarli}; ns kalıntısı yuvarlanmadı={ns_kalinti_korundu}",
    )

    # -- 7. Künye şema metadatasında ---------------------------------------
    okunan_sema = pq.read_schema(yazilan["zstd"])
    ham_meta = (okunan_sema.metadata or {}).get(b"quant_kunye")
    kunye_geri = json.loads(ham_meta.decode("utf-8")) if ham_meta else None
    kunye_ok = (
        kunye_geri is not None
        and kunye_geri.get("script") == SCRIPT_ADI
        and "tam_config" in kunye_geri.get("parametreler", {})
        and kunye_geri["parametreler"]["tam_config"] == cfg.ham
    )
    kaydet(
        "kunye_sema_metadatasinda",
        bool(kunye_ok),
        f"metadata anahtarları={sorted(k.decode() for k in (okunan_sema.metadata or {}))}; "
        f"gömülü config kopyası birebir eşleşiyor="
        f"{kunye_geri is not None and kunye_geri.get('parametreler', {}).get('tam_config') == cfg.ham}",
    )

    # -- 8. Kodekler arası tutarlılık --------------------------------------
    kodek_df = {k: pd.read_parquet(v) for k, v in yazilan.items()}
    kodek_ayni = all(
        bit_bit_ayni(kodek_df["snappy"][s], kodek_df["zstd"][s]) for s in float_sutunlar
    )
    kaydet(
        "kodekler_arasi_tutarlilik",
        kodek_ayni,
        "snappy ve zstd aynı float bitlerini döndürüyor; boyutlar: "
        + ", ".join(f"{k}={v.stat().st_size / 1024:.1f}KB" for k, v in yazilan.items()),
    )

    # -- 9. Determinizm: iki kez yazmak aynı baytları veriyor mu ----------
    # Künye zaman damgası içerdiği için determinizm testinde METADATASIZ yazılır.
    det_yollar = []
    for i in (1, 2):
        t = pa.Table.from_pandas(df, preserve_index=False).replace_schema_metadata({})
        y = calisma / f"determinizm_{i}.parquet"
        pq.write_table(t, y, compression="zstd")
        det_yollar.append(y)
    h1, h2 = (provenance.sha256_dosya(y) for y in det_yollar)
    kaydet(
        "yazma_determinizmi",
        h1 == h2,
        f"metadatasız iki yazma sha256: {h1[:16]}... / {h2[:16]}... "
        + ("aynı" if h1 == h2 else "FARKLI — dosya hash'i yerine içerik hash'i kullanılmalı"),
    )

    # -- Sonuç -------------------------------------------------------------
    gecen = sum(1 for s in sonuclar if s["gecti"])
    ozet = {
        "calistirildi_utc": provenance.simdi_utc(),
        "surumler": {
            "python": provenance.ortam_bilgisi()["python"],
            "pandas": pd.__version__,
            "pyarrow": pa.__version__,
            "numpy": np.__version__,
        },
        "toplam_kontrol": len(sonuclar),
        "gecen": gecen,
        "kalan": len(sonuclar) - gecen,
        "sonuclar": sonuclar,
        "zor_deger_ayrintisi": zor_sonuc,
        "zaman_sutunu_ayrintisi": zaman_ayrinti,
        "dosya_boyutlari_bayt": {k: v.stat().st_size for k, v in yazilan.items()},
    }
    sonuc_dosyasi = cfg.yol("olcumler") / "02_parquet_turu_testi_sonuc.json"
    provenance.atomik_yaz(
        sonuc_dosyasi, json.dumps(ozet, ensure_ascii=False, indent=2).encode("utf-8")
    )
    provenance.kunye_yaz(
        sonuc_dosyasi,
        provenance.kunye(
            script=SCRIPT_ADI,
            aciklama="Parquet gidiş-dönüş uyumluluk testi sonuçları",
            parametreler={"satir_sayisi": len(df), "kodekler": kodekler,
                          "tam_config": cfg.ham},
            cikti=sonuc_dosyasi,
        ),
    )

    log.info("=" * 72)
    log.info("SONUÇ: %d/%d kontrol geçti", gecen, len(sonuclar))
    log.info("Ham sonuç: %s", sonuc_dosyasi)
    if gecen != len(sonuclar):
        log.error("PARQUET KAPISI AÇILMADI — veri indirmeye BAŞLAMA.")
    return 0 if gecen == len(sonuclar) else 1


if __name__ == "__main__":
    raise SystemExit(main())
