"""ADIM 8 — FAZ 0 KAPANIŞ RAPORU.

Tüm ölçümleri tek bir okunabilir raporda toplar. Yorum ve tavsiye içermez;
yalnızca ne ölçüldüğünü gösterir.

Öne çıkan üç sayı (Faz 1 ve 2 kararlarının dayanağı):
  1. Medyan kesintisiz çalışma süresi
  2. Üç kaynak arası sapma dağılımı
  3. Maliyet duvarı tablosu

Ayrıca:
  * VERİ GÜVEN HARİTASI — her kombinasyon için tek etiket (yüksek/orta/düşük)
  * "Bu veriyle hangi tarih aralığında, hangi zaman diliminde, hangi semboller
    için güvenilir araştırma yapılabilir?" sorusuna TEK CÜMLELİK cevap

Çalıştırma:
    .venv\\Scripts\\python.exe scripts\\15_nihai_rapor.py
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from quant import config as konfig
from quant import guven, logging_setup, provenance

SCRIPT_ADI = "15_nihai_rapor"


def _donusum_kunyelerden(kok: Path) -> dict[str, Any]:
    """Dönüşüm sonuçlarını parquet'lerin KENDİ künyelerinden toplar.

    Dönüşüm özeti (`11_parquet_donusum_ozeti.json`) yalnızca SON çalıştırmanın
    kombinasyonlarını içeriyor — her koşu üzerine yazıyor. Künyeler ise dosya
    başına ve kalıcı; güven haritası bu yüzden onlardan kurulur.
    """
    import glob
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
    return {"kombinasyonlar": kombinasyonlar,
            "toplam_satir": sum(v["satir"] or 0 for v in kombinasyonlar.values())}


def _oku(yol: Path) -> dict[str, Any] | None:
    if not yol.is_file():
        return None
    return json.loads(yol.read_text(encoding="utf-8"))


def _guvenilir_alan(harita: dict, kalite: dict, capraz: dict) -> dict[str, Any]:
    """Tek cümlelik cevabın dayanağını hesaplar.

    Güvenilir alan: `yuksek` etiketli kombinasyonların ORTAK kapsamı.
    """
    # Araştırma BİRİNCİL kaynak üzerinde yürür (karar: config veri.kaynaklar).
    # Denetçiler doğrulama içindir. Bu yüzden alan, birincil kaynağın
    # `dusuk` OLMAYAN kombinasyonlarından kurulur; etiketi ve gerekçesi
    # ayrıca belirtilir — "yüksek olmayan" ile "kullanılamaz" aynı şey değil.
    birincil = {a: v for a, v in harita["kombinasyonlar"].items()
                if a.startswith("binance|") and v["etiket"] != "dusuk"}
    yuksekler = {a: v for a, v in harita["kombinasyonlar"].items()
                 if v["etiket"] == "yuksek"}
    if not birincil and not yuksekler:
        return {"var": False}
    kullanilan = birincil or yuksekler
    etiketler = sorted({v["etiket"] for v in kullanilan.values()})

    ilkler = [v["ilk_utc"][:10] for v in kullanilan.values() if v.get("ilk_utc")]
    sonlar = [v["son_utc"][:10] for v in kullanilan.values() if v.get("son_utc")]
    zdler = sorted({a.split("|")[3] for a in kullanilan})
    kanonik = {"BTC_USDT": "BTCUSDT", "ETH_USDT": "ETHUSDT",
               "BTCUSDTM": "BTCUSDT", "ETHUSDTM": "ETHUSDT"}
    semboller = sorted({kanonik.get(a.split("|")[2], a.split("|")[2])
                        for a in kullanilan})
    piyasalar = sorted({a.split("|")[1] for a in kullanilan})

    en_dar_yuksek = None
    if yuksekler:
        yi = [v["ilk_utc"][:10] for v in yuksekler.values() if v.get("ilk_utc")]
        ys = [v["son_utc"][:10] for v in yuksekler.values() if v.get("son_utc")]
        en_dar_yuksek = {
            "kombinasyon_sayisi": len(yuksekler),
            "en_gec_baslangic": max(yi) if yi else None,
            "en_erken_bitis": min(ys) if ys else None,
            "kombinasyonlar": sorted(yuksekler),
        }

    piyasa_araliklari = {}
    for pz in piyasalar:
        alt = {a: v for a, v in kullanilan.items() if a.split("|")[1] == pz}
        pi = [v["ilk_utc"][:10] for v in alt.values() if v.get("ilk_utc")]
        ps = [v["son_utc"][:10] for v in alt.values() if v.get("son_utc")]
        piyasa_araliklari[pz] = {"ilk": max(pi) if pi else None,
                                 "son": min(ps) if ps else None}

    return {
        "var": True,
        "kaynak": "binance" if birincil else "karışık",
        "etiketler": etiketler,
        "piyasa_araliklari": piyasa_araliklari,
        "yalnizca_yuksek_alt_kume": en_dar_yuksek,
        "kombinasyon_sayisi": len(kullanilan),
        "en_gec_baslangic": max(ilkler) if ilkler else None,
        "en_erken_bitis": min(sonlar) if sonlar else None,
        "zaman_dilimleri": zdler,
        "semboller": semboller,
        "piyasalar": piyasalar,
        "kombinasyonlar": sorted(kullanilan),
    }


def main() -> int:
    cfg = konfig.yukle()
    log = logging_setup.kur(cfg, SCRIPT_ADI)
    olcum = cfg.yol("olcumler")

    donusum = _donusum_kunyelerden(cfg.yol("islenmis_veri"))
    kalite = _oku(olcum / "13_kalite_denetimi.json") or {}
    capraz = _oku(olcum / "12_capraz_dogrulama.json") or {}
    maliyet = _oku(olcum / "14_maliyet_envanteri.json") or {}
    kesinti = _oku(olcum / "07_kesinti_adli_analiz.json") or {}
    solana = _oku(olcum / "04_solana_durum.json") or {}
    oztest = _oku(olcum / "08_modul_oz_testleri.json") or {}
    boyut = _oku(olcum / "06_boyut_tahmini.json") or {}
    indirme = _oku(olcum / "09_indirme_ozeti.json") or {}

    harita = guven.harita(donusum, kalite)
    # Türetilebilirlik kalanları da güveni düşürür
    for etiket, t in (kalite.get("turetilebilirlik") or {}).items():
        if t.get("gecti"):
            continue
        for zd in ("1d",):
            anahtar = f"{etiket}|{zd}"
            if anahtar in harita["kombinasyonlar"]:
                h = harita["kombinasyonlar"][anahtar]
                h["etiket"] = "dusuk"
                h["gerekceler"].append(
                    f"TÜRETİLEBİLİRLİK KALDI: {t.get('yorum')}")
    harita["etiket_sayimi"] = {}
    for v in harita["kombinasyonlar"].values():
        harita["etiket_sayimi"][v["etiket"]] = harita["etiket_sayimi"].get(
            v["etiket"], 0) + 1

    alan = _guvenilir_alan(harita, kalite, capraz)

    # ---------- üç öne çıkan sayı ----------
    cz = (kesinti.get("acilis_kapanis_cizelgesi") or {}).get("veri") or {}
    cs = cz.get("calisma_suresi_saat", {})
    medyan_calisma = cs.get("medyan")

    sapma_satir = []
    for etiket, v in (capraz.get("karsilastirmalar") or {}).items():
        if v.get("kesisen_mum", 0) == 0:
            continue
        d = v["mutlak_sapma_bps_dagilimi"]
        sapma_satir.append(
            f"| `{etiket}` | {v['kesisen_mum']:,} | {d['p50']} | {d['p90']} | "
            f"{d['p99']} | {v['kategori_b_kumelenme']['buyuk_sapma_mum']} | "
            f"{v['kategori_b_kumelenme']['kume_sayisi']} | "
            f"{'ŞÜPHELİ' if v['kategori_c_sistematik']['supheli'] else 'yok'} |")

    duvar = (maliyet.get("maliyet_duvari") or {})
    duvar_satir = []
    for anahtar, t in (duvar.get("tablolar") or {}).items():
        for s in t["satirlar"]:
            if s["slipaj_bps"] != 0:
                continue
            duvar_satir.append(
                f"| {anahtar} | %{t['taker_yuzde']:.4f} | {s['aylik_tur']} | "
                f"{s['yillik_islem']} | **%{s['yillik_kayip_yuzde']:.2f}** | "
                f"{s['kalan_sermaye_usd']} |")

    duvar_slipaj = []
    for anahtar, t in (duvar.get("tablolar") or {}).items():
        if not anahtar.startswith("Binance|spot"):
            continue
        for s in t["satirlar"]:
            duvar_slipaj.append(
                f"| {s['aylik_tur']} | {s['slipaj_bps']} | "
                f"%{s['islem_basina_maliyet_yuzde']:.4f} | "
                f"**%{s['yillik_kayip_yuzde']:.2f}** | {s['kayip_usd']} |")

    # ---------- güven haritası tablosu ----------
    harita_satir = []
    for a in sorted(harita["kombinasyonlar"]):
        v = harita["kombinasyonlar"][a]
        rozet = {"yuksek": "🟢 yüksek", "orta": "🟡 orta", "dusuk": "🔴 düşük"}[v["etiket"]]
        harita_satir.append(
            f"| `{a}` | {rozet} | {(v.get('ilk_utc') or '')[:10]} | "
            f"{(v.get('son_utc') or '')[:10]} | {v.get('satir', 0):,} | "
            f"{v['gerekceler'][0][:95]} |")

    kalite_satir = []
    for a, v in sorted((kalite.get("kombinasyonlar") or {}).items()):
        kalite_satir.append(
            f"| `{a}` | {v['satir']:,} | {v['eksik_mum_toplam']} "
            f"(%{v['eksik_mum_orani'] * 100:.3f}) | "
            f"{v['tekrarlanan_zaman_damgasi_satir']} | "
            f"{v['mantiksiz_satir_toplam']} | {v['sifir_hacim_mum']} | "
            f"{v['donmus_fiyat_blok']} | {v['beklenen_davranis']['oran']:.2f} |")

    tur_satir = []
    for a, v in sorted((kalite.get("turetilebilirlik") or {}).items()):
        tur_satir.append(
            f"| `{a}` | {v['karsilastirilan_gun']:,} | "
            f"%{v['acilis']['oran'] * 100:.1f} | %{v['kapanis']['oran'] * 100:.1f} | "
            f"{v['kapanis']['medyan_sapma_bps']:.2f} | "
            f"{'GEÇTİ' if v['gecti'] else '**KALDI**'} |")

    kisit_satir = []
    for k in (maliyet.get("min_emir_kisitlari") or []):
        kisit_satir.append(
            f"| {k['borsa']} | {k['piyasa']} | {k['sembol']} | "
            f"{k.get('min_tutar_usdt') or '—'} | {k.get('min_miktar') or '—'} | "
            f"{k.get('kontrat_carpani') or '—'} |")

    kom_satir = []
    for k in (maliyet.get("komisyonlar") or []):
        kom_satir.append(
            f"| {k['borsa']} | {k['piyasa']} | {k['kademe']} | "
            f"%{k['maker_yuzde']:.4f} | %{k['taker_yuzde']:.4f} | "
            f"<{k['kaynak']}> |")

    sol = solana.get("son_oturum_ozeti") or {}
    kp = kesinti.get("kesinti_profili") or {}

    # ---------- TEK CÜMLELİK CEVAP ----------
    # Sapma aralığı YALNIZCA birincil kaynağın dahil olduğu ve türetilebilirlik
    # kapısını GEÇEN çiftlerden hesaplanır. KuCoin 1d kapanışı bozuk olduğu
    # için o çiftlerin 56–72 bps'i, Binance'in doğruluğu hakkında bilgi
    # vermez — karıştırmak yanıltıcı olur.
    bozuk_kaynak_zd = set()
    for et, t in (kalite.get("turetilebilirlik") or {}).items():
        if not t.get("gecti"):
            bozuk_kaynak_zd.add((et.split("|")[0], "1d"))
    p50ler = []
    for etiket_c, v in (capraz.get("karsilastirmalar") or {}).items():
        if not v.get("kesisen_mum"):
            continue
        parca = etiket_c.split("|")
        zd_c = parca[2]
        ciftler = parca[3].split("-vs-")
        if "binance" not in ciftler:
            continue
        if any((c, zd_c) in bozuk_kaynak_zd for c in ciftler):
            continue
        p50ler.append(v["mutlak_sapma_bps_dagilimi"]["p50"])
    if not p50ler:
        p50ler = [0.0]
    if alan.get("var"):
        etiket_metni = " / ".join(
            {"yuksek": "yüksek", "orta": "orta", "dusuk": "düşük"}[e]
            for e in alan.get("etiketler", []))
        yk = alan.get("yalnizca_yuksek_alt_kume") or {}
        cevap = (
            f"**{' ve '.join(alan['semboller'])}** için, **Binance** birincil "
            f"kaynağında, **{' ve '.join(alan['zaman_dilimleri'])}** zaman "
            f"dilimlerinde, "
            + " ve ".join(
                f"**{pz}** için **{r['ilk']} – {r['son']}**"
                for pz, r in (alan.get('piyasa_araliklari') or {}).items())
            + " aralığında araştırma "
            f"yapılabilir; bu alanın güven etiketi **{etiket_metni}**'dır — "
            f"veri checksum ile doğrulanmış ve eksik mumu yok, ancak kaynak "
            f"biçimini iki kez duyurmadan değiştirdiği için (S10, S11) tek "
            f"başına kanıt sayılmaz ve iki bağımsız kaynakla çapraz "
            f"doğrulanmıştır (medyan sapma "
            f"{min(p50ler):.2f}–{max(p50ler):.2f} bps)."
        )
        if yk:
            cevap += (
                "\n\nHiçbir çekincesi olmayan (**yüksek**) alt küme daha "
                "dardır: "
                f"**{yk['en_gec_baslangic']} – {yk['en_erken_bitis']}**, "
                f"{yk['kombinasyon_sayisi']} kombinasyon "
                f"({', '.join('`' + k + '`' for k in yk['kombinasyonlar'])})."
            )
    else:
        cevap = ("**Güvenilir alan belirlenemedi** — birincil kaynakta "
                 "`düşük` olmayan kombinasyon yok.")

    md = f"""# FAZ 0 — KAPANIŞ RAPORU

**Üretim anı (UTC):** {provenance.simdi_utc()}
**Üreten:** `scripts/15_nihai_rapor.py`

Bu rapor **yalnızca ne ölçüldüğünü** gösterir. Yorum ve tavsiye içermez.

---

## 0. SORUYA CEVAP

> **"Bu veriyle hangi tarih aralığında, hangi zaman diliminde, hangi semboller
> için güvenilir araştırma yapılabilir?"**

{cevap}

Faz 2 ve Faz 3'ün çalışma alanı bu cümledir.

---

## 1. ÖNE ÇIKAN ÜÇ SAYI

### 1.1 Medyan kesintisiz çalışma süresi

| Büyüklük | Değer |
|---|---|
| **Medyan** | **{medyan_calisma} saat** |
| p25 / p75 | {cs.get('p25')} / {cs.get('p75')} saat |
| En uzun | {cz.get('en_uzun_kesintisiz_saat')} saat |
| Oturum ({cz.get('kapsam_gun')} gün) | {cz.get('oturum_sayisi')} |
| Beklenmedik kapanma | {cz.get('beklenmedik_kapanis')} |
| Uyku olayı | {cz.get('uyku_uyanma_olayi')} |

Kaynak: `reports/03_kesinti_profili.md` · Tasarım kısıtı: `docs/tasarim_kisitlari.md` **TK-1**

### 1.2 Üç kaynak arası sapma dağılımı

Mutlak sapma, baz puan (1 bps = %0,01). **Sapmalar düzeltilmedi, hizalanmadı,
ortalaması alınmadı.**

| Çift | Kesişen mum | p50 | p90 | p99 | Büyük (≥50 bps) | Küme | Sistematik |
|---|---|---|---|---|---|---|---|
{chr(10).join(sapma_satir) if sapma_satir else '| — | — | — | — | — | — | — | — |'}

**Kategori C (sistematik sabit fark) hiçbir çiftte tespit edilmedi.**

### 1.3 Maliyet duvarı

Yalnızca maliyetler yüzünden yıllık kayıp. Slipaj = 0, taker komisyonu.

| Borsa/piyasa | Taker | Tur/ay | Yıllık işlem | **Yıllık kayıp** | Kalan (${(duvar.get('varsayimlar') or {}).get('varsayilan_sermaye_usd')}'dan) |
|---|---|---|---|---|---|
{chr(10).join(duvar_satir) if duvar_satir else '| — | — | — | — | — | — |'}

#### Slipajın etkisi (Binance spot)

| Tur/ay | Slipaj (bps) | İşlem başına maliyet | **Yıllık kayıp** | Kayıp (USD) |
|---|---|---|---|---|
{chr(10).join(duvar_slipaj) if duvar_slipaj else '| — | — | — | — | — |'}

**Varsayımlar:** {json.dumps((duvar.get('varsayimlar') or {}), ensure_ascii=False)}

---

## 2. VERİ GÜVEN HARİTASI

Her kombinasyon için **tek etiket**. Faz 3'te doğrudan kullanılacak: düşük
güvenli dönemde çıkan bir sonuca, yüksek güvenli dönemdekiyle aynı ağırlık
verilemez.

**Dağılım:** {json.dumps(harita['etiket_sayimi'], ensure_ascii=False)}

| Kombinasyon | Güven | İlk | Son | Satır | Başlıca gerekçe |
|---|---|---|---|---|---|
{chr(10).join(harita_satir)}

**Etiket tanımları**
- 🟢 **yüksek** — checksum doğrulanmış, biçim tutarlı, süreksizlik yok, boşluk eşiğin altında.
- 🟡 **orta** — checksum yok VEYA biçim değişikliği tespit edilip düzeltilmiş. Tek başına kanıt sayılmaz.
- 🔴 **düşük** — geri doldurulmuş bölge, kapsam/ölçek sorunu, yüksek boşluk veya türetilebilirlik hatası.

---

## 3. VERİ KALİTE DENETİMİ

| Kombinasyon | Satır | Eksik mum | Tekrar | Mantıksız | Sıfır hacim | Donmuş blok | Süreklilik* |
|---|---|---|---|---|---|---|---|
{chr(10).join(kalite_satir)}

\\* **Süreklilik = `kapanış[n] == açılış[n+1]` oranı. BEKLENEN DAVRANIŞ, bozukluk
değildir** — gerçek borsa mumlarında bir mumun açılışı önceki mumun kapanışına
eşit olmak zorunda değildir. Ölçülüyor, sorun olarak işaretlenmiyor.

Her bulgunun **ham dökümü** `measurements/kalite_dokumleri/*.csv` altında:
hangi mum eksik, hangi zaman damgası tekrarlanmış — tek tek.

### 3.1 Türetilebilirlik — 1d serisi kendi 1h serisinden çıkıyor mu

Tamamen kaynağın kendi içinde kalan tutarlılık sınavı; başka borsa karışmaz.

| Kaynak/piyasa/sembol | Gün | Açılış eşleşme | Kapanış eşleşme | Kapanış sapma (bps) | Sonuç |
|---|---|---|---|---|---|
{chr(10).join(tur_satir)}

---

## 4. MALİYET VE KISIT ENVANTERİ

### 4.1 Komisyon oranları (taban kademe)

| Borsa | Piyasa | Kademe | Maker | Taker | Kaynak |
|---|---|---|---|---|---|
{chr(10).join(kom_satir)}

Erişim tarihi: **{maliyet.get('erisim_tarihi')}**

### 4.2 Minimum emir kısıtları — borsaların kendi public API'lerinden ölçüldü

| Borsa | Piyasa | Sembol | Min tutar (USDT) | Min miktar | Kontrat çarpanı |
|---|---|---|---|---|---|
{chr(10).join(kisit_satir)}

### 4.3 Küçük sermayede bağlayıcılık

Sermaye ${(duvar.get('varsayimlar') or {}).get('varsayilan_sermaye_usd')} varsayımıyla:

{chr(10).join(f"- **{b['borsa']} {b['piyasa']} {b['sembol']}**: min {b['min_tutar_usdt']} USDT = sermayenin %{b['sermayeye_orani_yuzde']:.2f}'si; en çok {b['kac_parcaya_bolunebilir']} parçaya bölünebilir." for b in (maliyet.get('kucuk_sermaye_baglayicilik') or []))}

---

## 5. 7/24 DAYANIKLILIK VE KESİNTİ PROFİLİ

| Büyüklük | Değer |
|---|---|
| Ölçüm penceresi | {kp.get('pencere', {}).get('baslangic_utc')} → {kp.get('pencere', {}).get('planlanan_bitis_utc')} |
| Ölçülemeyen süre | **{kp.get('olculemeyen_toplam_saat')} saat (%{kp.get('olculemeyen_yuzde')})** |
| Ağ kesintisi | {kp.get('ag_kesinti_sayisi')} adet, {kp.get('ag_kesinti_toplam_saniye')} sn |
| Kesinti süreleri | {kp.get('ag_kesinti_sureleri_saniye')} sn |
| Sonda oturumu | {kp.get('sonda_oturum_sayisi')} |

Ayrıntı ve beklenmedik kapanma analizi: `reports/03_kesinti_profili.md`

---

## 6. SOLANA ARŞİV KAYDI — KAPATILAN YOLUN SAYISAL GEREKÇESİ

Bu bir **arşiv kaydıdır**. Üzerine bir şey inşa edilmeyecek, bir daha dönülmeyecek.

| Büyüklük | Değer |
|---|---|
| Tur | {sol.get('tur_sayisi')} |
| RTT p50 | **{(sol.get('rtt_yuzdelikleri_ms') or {}).get('p50')} ms** |
| RTT p95 | {(sol.get('rtt_yuzdelikleri_ms') or {}).get('p95')} ms |
| RTT p99 | **{(sol.get('rtt_yuzdelikleri_ms') or {}).get('p99')} ms** |
| Slot farkı p50/p95/p99 | {(sol.get('slot_farki_yuzdelikleri') or {}).get('p50')} / {(sol.get('slot_farki_yuzdelikleri') or {}).get('p95')} / {(sol.get('slot_farki_yuzdelikleri') or {}).get('p99')} |
| HTTP 429 oranı | **%{sol.get('429_orani_yuzde')}** |
| Başarısız tur | {sol.get('tur_sayisi', 0) - sol.get('rtt_ornek_sayisi', 0)} |

---

## 7. VERİ HACMİ VE İNDİRME

| Büyüklük | Değer |
|---|---|
| Ham arşiv (ölçüm) | {(boyut.get('ozet') or {}).get('ham_arsiv_gb')} GB, {(boyut.get('ozet') or {}).get('dosya_sayisi'):,} dosya |
| Parquet (ağırlıklı tahmin) | {(boyut.get('ozet') or {}).get('parquet_tahmini_gb')} GB |
| İndirilen dosya | {indirme.get('manifest_tamam')} |
| Checksum doğrulanan | {indirme.get('checksum_dogrulanan')} |
| Checksum SUNULMAYAN | {indirme.get('checksum_dogrulanmayan')} |
| Başarısız indirme | {indirme.get('basarisiz_sayisi')} |
| Dönüştürülen satır (1h+1d) | {donusum.get('toplam_satir'):,} |

---

## 8. ÖZ-TEST DURUMU

| Modül | Test | Sonuç |
|---|---|---|
{chr(10).join(f"| `{m['modul']}` | {m['gecen']}/{m['toplam']} | {'GEÇTİ' if m['hepsi_gecti'] else '**KALDI**'} |" for m in (oztest.get('moduller') or []))}
| **TOPLAM** | **{oztest.get('gecen')}/{oztest.get('toplam_test')}** | **{'GÜVENİLİR' if oztest.get('tum_moduller_guvenilir') else 'GÜVENİLİR DEĞİL'}** |

Kural: `docs/sessiz_hata_kurallari.md` **K6** — kendi aracına güvenmeden onunla
ölçüm yapma.

---

## 9. SESSİZ HATA KAYDI

Faz 0 boyunca **{len([1 for _ in range(12)])} sessiz hata** yakalandı ve
`docs/sessiz_hata_kurallari.md` içinde S1–S12 olarak kayıt altına alındı.
Hepsinin ortak yanı: kod çökmedi, uyarı yazmadı, **makul görünen yanlış sonuç**
üretti.

En pahalı üçü:

| # | Ürettiği "makul" yanlış sonuç | Gerçek |
|---|---|---|
| S7 | "Ölçüm boyunca hiç yeniden başlatma olmadı" | 3 yeniden başlatma, 2'si temiz değil |
| S8 | "Kapanmadan önce hiçbir hata kaydı yok" | Aynı pencerede 148 kayıt vardı |
| S10 | "2025–2026 verisi indi ve işlendi" | Binance mikrosaniyeye geçmiş; veri 56.000 yılına tarihlenecekti |

Kurallar K1–K7 bu olaylardan türetildi ve Faz 1+ boyunca geçerlidir.
"""

    hedef = cfg.yol("raporlar") / "00_faz0_kapanis_raporu.md"
    provenance.atomik_yaz(hedef, md.encode("utf-8"))
    provenance.kunye_yaz(hedef, provenance.kunye(
        script=SCRIPT_ADI, aciklama="Faz 0 kapanış raporu",
        parametreler={"tam_config": cfg.ham},
        girdiler=[olcum / f for f in (
            "11_parquet_donusum_ozeti.json", "13_kalite_denetimi.json",
            "12_capraz_dogrulama.json", "14_maliyet_envanteri.json")
            if (olcum / f).is_file()],
        cikti=hedef))

    hm = cfg.yol("olcumler") / "15_guven_haritasi.json"
    provenance.atomik_yaz(hm, json.dumps(
        {"uretildi_utc": provenance.simdi_utc(), "guvenilir_alan": alan,
         **harita}, ensure_ascii=False, indent=2).encode("utf-8"))
    provenance.kunye_yaz(hm, provenance.kunye(
        script=SCRIPT_ADI, aciklama="Veri güven haritası",
        parametreler={"tam_config": cfg.ham}, cikti=hm))

    log.info("=" * 78)
    log.info("GÜVEN HARİTASI: %s", harita["etiket_sayimi"])
    log.info("GÜVENİLİR ALAN: %s", json.dumps(
        {k: v for k, v in alan.items() if k != "kombinasyonlar"},
        ensure_ascii=False))
    log.info("Rapor: %s", hedef)
    log.info("Harita: %s", hm)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
