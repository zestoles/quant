"""AŞAMA A (rapor adımı) — Geniş sembol evreni: güven haritası + likidite.

`docs/PROJE_KURALLARI.md` §3.7. Bu script veri İNDİRMEZ/DÖNÜŞTÜRMEZ —
sırasıyla önce şunlar koşulmuş olmalı:
    scripts/09_veri_indir.py --kaynak binance --zaman-dilimi 1h 1d
    scripts/11_parquet_donustur.py --zaman-dilimi 1h 1d --kaynak binance
    scripts/12_capraz_dogrulama.py
    scripts/13_kalite_denetimi.py

Bu script yalnızca TOPLAR: güven haritasını (`guven.py`, Faz 0'daki AYNI
mantık) ve likidite etiketlerini (yeni — düşük hacimli semboller SİLİNMEZ,
ayrı etiketlenir) `reports/13_genis_evren_veri.md`'ye yazar.

Çıktı:
    reports/13_genis_evren_veri.md
    measurements/30_genis_evren_guven_haritasi.json
"""

from __future__ import annotations

import glob
import json
from pathlib import Path
from typing import Any

import numpy as np
import pyarrow.parquet as pq

from quant import config as konfig
from quant import guven, logging_setup, provenance
from quant.arastirma import veri_erisimi as ve

SCRIPT_ADI = "30_genis_evren_veri"

# Likidite eşiği: ortalama günlük USD hacmi (son 90 gün, 1d kapanış×hacim).
# Gerekçe: bu proje küçük sermayeyle çalışıyor (docs/PROJE_KURALLARI.md §1);
# marjinal likidite BAĞLAYICI olabilir ama SİLME gerekçesi değil (K1) —
# yalnızca etiketlenir.
LIKIDITE_ESIK_USD = 1_000_000.0


def _donusum_kunyelerden(kok: Path) -> dict[str, Any]:
    """`15_nihai_rapor.py`'deki AYNI mantık — künyeler kalıcı, run-summary değil."""
    kombinasyonlar: dict[str, Any] = {}
    for y in sorted(glob.glob(str(kok / "*" / "*" / "*" / "*.parquet"))):
        meta_yolu = Path(y + ".meta.json")
        if not meta_yolu.is_file():
            continue
        m = json.loads(meta_yolu.read_text(encoding="utf-8"))
        ek = m.get("ek") or {}
        par = m.get("parametreler") or {}
        pp = Path(y)
        etiket = "|".join([pp.parts[-4], pp.parts[-3], pp.parts[-2], pp.stem])
        kombinasyonlar[etiket] = {
            "durum": "tamam",
            "satir": (ek.get("sira_dogrulamasi") or {}).get("satir"),
            "kaynak_checksum_dogrulandi": ek.get("kaynak_checksum_dogrulandi"),
            "bicim_degisiklikleri": ek.get("bicim_degisiklikleri"),
            "geri_doldurma": ek.get("geri_doldurma") or {},
            "kapsam_kapisi": ek.get("kapsam_kapisi") or {},
            "olcek_kapisi": ek.get("olcek_kapisi") or {},
            "sira_dogrulamasi": ek.get("sira_dogrulamasi") or {},
            "girdi_dosya": par.get("girdi_dosya_sayisi"),
        }
    return {"kombinasyonlar": kombinasyonlar}


def _likidite(yol: Path) -> dict[str, Any] | None:
    if not yol.is_file():
        return None
    t = pq.read_table(yol, columns=["kapanis", "hacim"])
    kapanis = t.column("kapanis").to_numpy()
    hacim = t.column("hacim").to_numpy()
    if kapanis.size == 0:
        return None
    n = min(90, kapanis.size)
    usd_hacim = kapanis[-n:] * hacim[-n:]
    ort = float(np.mean(usd_hacim))
    return {"ort_gunluk_usd_hacim_90g": ort, "bar_sayisi": int(kapanis.size),
            "yeterli_likidite": bool(ort >= LIKIDITE_ESIK_USD)}


def main() -> int:
    cfg = konfig.yukle()
    log = logging_setup.kur(cfg, SCRIPT_ADI)
    log.info("=" * 78)
    log.info("GENİŞ SEMBOL EVRENİ — GÜVEN HARİTASI + LİKİDİTE")
    log.info("=" * 78)

    olcum = cfg.yol("olcumler")
    kalite = json.loads((olcum / "13_kalite_denetimi.json").read_text(encoding="utf-8"))
    capraz_yolu = olcum / "12_capraz_dogrulama.json"
    capraz = json.loads(capraz_yolu.read_text(encoding="utf-8")) if capraz_yolu.is_file() else {}

    donusum = _donusum_kunyelerden(cfg.yol("islenmis_veri"))
    harita = guven.harita(donusum, kalite)

    semboller = sorted(set(ve.GENIS_EVREN_CALISMA_ALANI["semboller"]))
    islenmis = cfg.yol("islenmis_veri")
    likidite_satirlari = []
    guven_satirlari = []
    for sem in semboller:
        for zd in ("1d", "1h"):
            yol = islenmis / "binance" / "spot" / sem / f"{zd}.parquet"
            anahtar = f"binance|spot|{sem}|{zd}"
            g = harita["kombinasyonlar"].get(anahtar)
            lik = _likidite(yol) if zd == "1d" else None
            if zd == "1d" and lik:
                likidite_satirlari.append((sem, lik))
            guven_satirlari.append((sem, zd, g, yol.is_file()))

    sayim = harita.get("etiket_sayimi", {})
    log.info("Güven etiket sayımı: %s", sayim)
    dusuk_likidite = [s for s, l in likidite_satirlari if not l["yeterli_likidite"]]
    log.info("Düşük likidite (1d ort. USD hacim < %.0f): %d sembol: %s",
             LIKIDITE_ESIK_USD, len(dusuk_likidite), dusuk_likidite)

    # --- Rapor ---
    S = ["# GENİŞ SEMBOL EVRENİ — VERİ RAPORU", "",
         f"**Üretim anı (UTC):** {provenance.simdi_utc()}",
         f"**Üreten:** `scripts/{SCRIPT_ADI}.py`", "",
         "## 0. İndirme durumu — dürüstlük kaydı (manifest 'başarısız' sayısı)", "",
         "`data/raw/manifest.json` toplamda 197 'başarısız' kayıt gösteriyor. "
         "Bu sayı ÇIPLAK yazılırsa yanıltıcı olur (K1) — gerçek durum:", "",
         "- **18'i GERÇEK, kalıcı bir boşluk:** `FTTUSDT` (spot, 1h), "
         "2022-12..2023-03 arası 4 ay. Muhtemelen FTX'in Kasım 2022 "
         "çöküşüyle bağlantılı bir borsa/veri kesintisi — arşivde o "
         "aylar hiç yok, gelecekte de gelmeyecek.",
         "- **179'u KALINTI:** iş listesi üretimindeki iki hatanın "
         "(sembol başına gerçek listelenme/delist tarihlerinin başta "
         "doğru uygulanmaması — bkz. `docs/DURUM.md` §7i, §7j) "
         "düzeltilmeden ÖNCEKİ deneme(ler)inden kalan manifest "
         "kayıtları (FTM 72 · XRP 58 · BNB 39 · SOL 10). Güncel iş "
         "listesi bunları bir daha ÜRETMİYOR — yeniden denenmeyecekler "
         "ve gerçek bir veri eksikliğini TEMSİL ETMİYORLAR, yalnızca "
         "geçmiş bir hatanın bookkeeping izi. Manifest temizlenmedi "
         "(zararsız, silmek riskli/gereksiz) ama bu ayrım burada "
         "kayda geçti.", "",
         "## 1. Sembol seçim yöntemi — dürüstlük kaydı", "",
         "**Gerçek point-in-time (her dönemde o dönemde var olan piyasa değeri "
         "sıralaması) reconstruction YAPILAMADI** — ücretsiz bir kaynaktan "
         "(CoinGecko public API denendi) pratik sürede tarihsel top-N sıralaması "
         "elde edilemedi (yalnızca tek-coin geçmiş verisi sunuyor, tarihsel "
         "sıralanmış anlık görüntü sunmuyor; ücretli kademe gerektiriyor).", "",
         "**Kullanılan yöntem (yedek plan, önceden onaylı):**", "",
         "1. Bugünün en yüksek hacimli ~35 Binance USDT spot çifti (istikrarlı "
         "paralar, kaldıraçlı token, tokenize hisse ürünleri HARİÇ tutuldu).",
         "2. Buna ek olarak, artık Binance'te işlem GÖRMEYEN ama arşivde verisi "
         "hâlâ bulunan 8 tarihsel önemli sembol eklendi (FTM, EOS, XMR — "
         "delist edildi; BUSD, FTT, LUNA, SRM, UST — çöküş/regülasyon "
         "sonrası kayboldu). Bu, hayatta kalma yanlılığını AZALTIR ama TAM "
         "ORTADAN KALDIRMAZ: bugünün top-35'i, GEÇMİŞTE önemli olup "
         "sonradan küçülen ama delist EDİLMEMİŞ (hâlâ işlem gören) coinleri "
         "kapsamıyor olabilir — bu yönde kalan yanlılık yukarı yönlüdür "
         "(sonuç olduğundan iyi görünebilir).", "",
         f"**Toplam evren: {len(semboller)} sembol.**", "", "---", "",
         "## 2. Güven haritası (Faz 0'daki AYNI mantık — `guven.py`)", "",
         f"Etiket sayımı: {sayim}", "",
         "| Sembol | Zaman dilimi | Dosya var mı | Güven | Gerekçe (kısa) |",
         "|---|---|---|---|---|"]
    for sem, zd, g, dosya_var in guven_satirlari:
        if g is None:
            S.append(f"| {sem} | {zd} | {'evet' if dosya_var else '**HAYIR**'} | — | — |")
        else:
            gerekce_kisa = (g["gerekceler"][0] if g["gerekceler"] else "")[:80]
            S.append(f"| {sem} | {zd} | evet | **{g['etiket']}** | {gerekce_kisa} |")

    S += ["", "**Düşük güven etiketlerinin bilinen nedenleri (dürüstlük kaydı,",
         "otomatik gerekçe metninin ötesinde açıklama):**", "",
         "- **BUSD/EOS/FTM/UST/XMR** (1h+1d, 10 kombinasyon): 'kapsam kapısı "
         "kaldı' — veri, en son indirilen aydan birkaç gün (6-19 gün) ÖNCE "
         "bitiyor. Bu, S10 sınıfı bir kaynak-biçim sorunu DEĞİL — bu beş "
         "sembol Binance'ten DELİST edildi (`fiili_bitis_sembol`, "
         "`config.yaml`) ve delisting ayın ortasında/herhangi bir günde "
         "olur, ay sonunda değil. Kapı bunu otomatik ayırt edemiyor (Faz "
         "0'ın 'hâlâ aktif sembol beklenenden erken bitti' senaryosu için "
         "tasarlandı), bu yüzden etiket düşük kalıyor — ama sebep bekleniyor "
         "ve zararsız.",
         "- **FTTUSDT|1h** (ölçek sıçraması, hacim 113×, Ekim→Kasım 2022): "
         "muhtemelen GERÇEK bir piyasa olayı — FTX'in Kasım 2022 çöküşü "
         "sırasında FTT hacminin patlaması. Birim/kaynak hatasından ayırt "
         "edilemedi, düşük güven olarak kalıyor (temkinli taraf seçildi).",
         "- **IOTAUSDT|1d** (ondalık hassasiyet sıçraması, Mayıs→Haziran "
         "2018): bu GERÇEKTEN S10/S11 sınıfı bir kaynak biçimi şüphesi "
         "olabilir — fiyatın ondalık hane sayısı piyasa hareketiyle "
         "açıklanamaz. Araştırmada kullanılmadan önce ayrıca incelenmeli.",
         "", "---", "", "## 3. Likidite etiketleri (SİLİNMEDİ, yalnızca işaretlendi)", "",
         f"Eşik: ortalama günlük USD hacmi (son 90 gün, 1d) < ${LIKIDITE_ESIK_USD:,.0f}",
         "", "| Sembol | Ort. günlük USD hacim (90g) | Yeterli likidite |",
         "|---|---|---|"]
    for sem, lik in sorted(likidite_satirlari, key=lambda x: x[1]["ort_gunluk_usd_hacim_90g"]):
        S.append(f"| {sem} | ${lik['ort_gunluk_usd_hacim_90g']:,.0f} | "
                 f"{'evet' if lik['yeterli_likidite'] else '**HAYIR**'} |")

    S += ["", "---", "", "## 4. Çapraz doğrulama kapsamı — dürüstlük kaydı", "",
         "Çapraz kaynak doğrulaması (K7, denetçi kaynakla sapma ölçümü) bu turda "
         "**yalnızca BTCUSDT/ETHUSDT için** zaten mevcuttu (Faz 0). Yeni 41 "
         "sembol için AYRI bir denetçi-kaynak karşılaştırması YAPILMADI — "
         "kapsam dar tutuldu (iş paketi: 'küçük ve hedefli'). Bu sembollerin "
         "güven etiketi yalnızca Binance'in KENDİ checksum'ına ve "
         "`13_kalite_denetimi.py`'nin biçim/boşluk/mantıksızlık "
         "kontrollerine dayanıyor — S10/S11 tipi bir 'kaynak biçimini "
         "duyurmadan değiştirdi' riski, çapraz doğrulama olmadan yalnızca "
         "TEK kaynaktan (Binance) görülebilir kalıyor.", ""]

    hedef = cfg.yol("raporlar") / "13_genis_evren_veri.md"
    provenance.atomik_yaz(hedef, "\n".join(S).encode("utf-8"))
    provenance.kunye_yaz(hedef, provenance.kunye(
        script=SCRIPT_ADI, aciklama="Geniş sembol evreni veri raporu",
        parametreler={"tam_config": cfg.ham, "likidite_esik_usd": LIKIDITE_ESIK_USD},
        cikti=hedef))
    log.info("Rapor: %s", hedef)

    hedef_json = cfg.yol("olcumler") / "30_genis_evren_guven_haritasi.json"
    provenance.atomik_yaz(hedef_json, json.dumps({
        "etiket_sayimi": sayim,
        "dusuk_likidite_semboller": dusuk_likidite,
        "likidite": {sem: lik for sem, lik in likidite_satirlari},
    }, ensure_ascii=False, indent=2, default=str).encode("utf-8"))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
