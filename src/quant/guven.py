"""Veri güven haritası.

Her (kaynak, piyasa, sembol, zaman dilimi) kombinasyonuna **tek bir güven
etiketi** verir. Faz 3'te doğrudan kullanılacak: düşük güvenli dönemde çıkan
bir backtest sonucuna, yüksek güvenli dönemdekiyle aynı ağırlık verilemez.

Etiketler:

  **yuksek** — checksum kaynak tarafından sunulmuş ve doğrulanmış, biçim
               tüm dosyalarda tutarlı, geri doldurma yok, kapsam kapısı geçmiş,
               boşluk oranı eşiğin altında.

  **orta**   — checksum yok VEYA biçim değişikliği tespit edilip düzeltilmiş.
               Veri kullanılabilir ama tek başına kanıt sayılmaz; başka bir
               kaynakla desteklenmesi gerekir.

  **dusuk**  — geri doldurulmuş bölge içeriyor, kapsam kapısı kalmış, ölçek
               süreksizliği var veya boşluk oranı yüksek.

Etiket **en kötü** bileşene göre verilir: bir kombinasyon hem checksum'sız hem
geri doldurulmuşsa `dusuk` olur.
"""

from __future__ import annotations

from typing import Any

# Boşluk oranı eşikleri (eksik mum / beklenen mum)
BOSLUK_ORTA_ESIK = 0.005      # %0,5
BOSLUK_DUSUK_ESIK = 0.02      # %2

ETIKET_SIRASI = {"yuksek": 0, "orta": 1, "dusuk": 2}


def _kotu_olan(a: str, b: str) -> str:
    return a if ETIKET_SIRASI[a] >= ETIKET_SIRASI[b] else b


def kombinasyon_guveni(donusum: dict[str, Any],
                       kalite: dict[str, Any] | None = None) -> dict[str, Any]:
    """Tek bir kombinasyonun dönüşüm çıktısından güven etiketi üretir.

    `donusum`, `11_parquet_donustur.py`'nin kombinasyon sonucudur.
    """
    if donusum.get("durum") != "tamam":
        return {"etiket": "dusuk", "gerekceler": ["dönüşüm tamamlanmadı"],
                "durum": donusum.get("durum")}

    etiket = "yuksek"
    gerekceler: list[str] = []
    ayrinti: dict[str, Any] = {}

    # --- checksum ---
    if not donusum.get("kaynak_checksum_dogrulandi"):
        etiket = _kotu_olan(etiket, "orta")
        gerekceler.append(
            "Kaynak checksum sunmuyor veya tüm dosyalar doğrulanamadı — "
            "bütünlük yalnızca çapraz karşılaştırmayla denetlenebilir.")
    ayrinti["checksum_dogrulandi"] = bool(
        donusum.get("kaynak_checksum_dogrulandi"))

    # --- biçim değişikliği ---
    bd = donusum.get("bicim_degisiklikleri") or {}
    birimler = bd.get("tespit_edilen_birimler") or {}
    uyusmayan = int(bd.get("yapilandirmayla_uyusmayan_dosya") or 0)
    if len(birimler) > 1 or uyusmayan:
        etiket = _kotu_olan(etiket, "orta")
        gerekceler.append(
            f"Kaynak içinde biçim değişmiş (tespit edilen birimler: "
            f"{birimler}, yapılandırmayla uyuşmayan dosya: {uyusmayan}). "
            "Tespit edilip düzeltildi, ama kaynak biçimini duyurmadan "
            "değiştiriyor.")
    ayrinti["bicim_birimleri"] = birimler
    ayrinti["bicim_uyusmayan_dosya"] = uyusmayan

    # --- geri doldurma ---
    gd = donusum.get("geri_doldurma") or {}
    if gd.get("tespit_edildi"):
        etiket = _kotu_olan(etiket, "dusuk")
        gerekceler.append(
            f"{gd['sinir_utc'][:10]} öncesi {gd['geri_doldurulmus_satir']} "
            f"satır geri doldurulmuş (farklı üretim hattı). "
            "`geri_doldurulmus` sütunuyla işaretli.")
    ayrinti["geri_doldurma_siniri"] = gd.get("sinir_utc")
    ayrinti["geri_doldurulmus_satir"] = gd.get("geri_doldurulmus_satir", 0)

    # --- kapsam kapısı ---
    kk = donusum.get("kapsam_kapisi") or {}
    if not kk.get("gecti", True):
        etiket = _kotu_olan(etiket, "dusuk")
        gerekceler.append(f"Kapsam kapısı kaldı: {kk.get('sebep')}")

    # --- ölçek süreksizliği ---
    ok = donusum.get("olcek_kapisi") or {}
    if not ok.get("gecti", True):
        etiket = _kotu_olan(etiket, "dusuk")
        n1 = ok.get("sicrama_sayisi", 0)
        n2 = ok.get("hassasiyet_sicrama_sayisi", 0)
        gerekceler.append(
            f"Ölçek süreksizliği: {n1} büyüklük sıçraması, "
            f"{n2} ondalık hassasiyet sıçraması.")

    # --- boşluk oranı ---
    sd = donusum.get("sira_dogrulamasi") or {}
    eksik = int(sd.get("eksik_mum_tahmini") or 0)
    satir = int(sd.get("satir") or 1)
    oran = eksik / max(1, satir + eksik)
    ayrinti["eksik_mum"] = eksik
    ayrinti["bosluk_orani"] = round(oran, 6)
    if oran >= BOSLUK_DUSUK_ESIK:
        etiket = _kotu_olan(etiket, "dusuk")
        gerekceler.append(f"Boşluk oranı yüksek: %{oran * 100:.2f} "
                          f"({eksik} eksik mum).")
    elif oran >= BOSLUK_ORTA_ESIK:
        etiket = _kotu_olan(etiket, "orta")
        gerekceler.append(f"Boşluk oranı orta: %{oran * 100:.2f} "
                          f"({eksik} eksik mum).")

    # --- tekrarlanan zaman damgası ---
    tekrar = int(sd.get("tekrar_eden_satir") or 0)
    ayrinti["tekrar_eden_satir"] = tekrar
    if tekrar:
        etiket = _kotu_olan(etiket, "orta")
        gerekceler.append(f"{tekrar} satırda zaman damgası tekrarlanıyor "
                          "(silinmedi, işaretlendi).")

    # --- sıra ---
    if not sd.get("artan", True):
        etiket = _kotu_olan(etiket, "dusuk")
        gerekceler.append("Kronolojik sıra bozuk.")

    # --- kalite denetimi bulguları ---
    if kalite:
        ms = kalite.get("mantiksiz_deger_sayimi") or {}
        nan_hacim = int(ms.get("hacim_nan") or 0)
        nan_fiyat = int(ms.get("fiyat_nan") or 0)
        bozuk = sum(int(v) for k, v in ms.items()
                    if k not in ("hacim_nan", "fiyat_nan"))
        ayrinti["hacim_nan"] = nan_hacim
        ayrinti["fiyat_nan"] = nan_fiyat
        ayrinti["mantiksiz_deger"] = bozuk
        satir = max(1, int(kalite.get("satir") or 1))
        if nan_fiyat or bozuk:
            etiket = _kotu_olan(etiket, "dusuk")
            gerekceler.append(
                f"Mantıksız/eksik FİYAT değeri: {nan_fiyat + bozuk} satır.")
        if nan_hacim:
            oran = nan_hacim / satir
            etiket = _kotu_olan(etiket, "dusuk" if oran > 0.05 else "orta")
            gerekceler.append(
                f"{nan_hacim} satırda hacim EKSİK (%{oran * 100:.1f}) — "
                "kaynak o dönemde hacim sütunu yayınlamamış.")
        donmus = int(kalite.get("donmus_fiyat_blok") or 0)
        if donmus:
            etiket = _kotu_olan(etiket, "orta")
            gerekceler.append(f"{donmus} donmuş fiyat bloğu.")

    if not gerekceler:
        gerekceler.append("Checksum doğrulandı, biçim tutarlı, süreksizlik yok, "
                          "boşluk eşiğin altında, mantıksız/eksik değer yok.")

    return {
        "etiket": etiket,
        "gerekceler": gerekceler,
        "ayrinti": ayrinti,
        "ilk_utc": sd.get("ilk_utc"),
        "son_utc": sd.get("son_utc"),
        "satir": satir,
    }


def harita(donusum_ozeti: dict[str, Any],
           kalite_ozeti: dict[str, Any] | None = None) -> dict[str, Any]:
    """Tüm kombinasyonlar için güven haritası."""
    kombinasyonlar = donusum_ozeti.get("kombinasyonlar", {})
    kalite_k = (kalite_ozeti or {}).get("kombinasyonlar", {})
    sonuc = {ad: kombinasyon_guveni(v, kalite_k.get(ad))
             for ad, v in kombinasyonlar.items()
             if v.get("durum") in ("tamam", "hata", "veri_yok")}
    sayim: dict[str, int] = {}
    for v in sonuc.values():
        sayim[v["etiket"]] = sayim.get(v["etiket"], 0) + 1
    return {"kombinasyonlar": sonuc, "etiket_sayimi": sayim}
