"""V2-K — Sistem dokümantasyonu (yapısal özet + rapor taslağı). Deterministik.

V2 modüllerinin ve test sonuçlarının YAPıSAL özetini üretir; nihai
QUANT_V2_SYSTEM_REPORT.md bu yardımcıyı kullanır. Hiçbir dosyaya KENDİSİ
yazmaz (çağıran yazar). Tüm çıktı deterministiktir.
"""

from __future__ import annotations

from typing import Dict, List


MODULLER: List[str] = [
    "emir_gunlugu", "mutabakat", "taze", "kalp_atisi", "durum_deposu",
    "maliyet", "risk", "sinyal", "arkatest", "rejim", "orkestrasyon",
    "izleme", "uyari", "guvenlik",
]

# Her modülün sorumlu olduğu faz (dokümantasyon bağlamı).
MODUL_FAZ: Dict[str, str] = {
    "emir_gunlugu": "V2-A", "mutabakat": "V2-A", "taze": "V2-A",
    "kalp_atisi": "V2-A", "durum_deposu": "V2-A", "maliyet": "V2-B",
    "risk": "V2-C", "sinyal": "V2-D", "arkatest": "V2-E", "rejim": "V2-F",
    "orkestrasyon": "V2-G", "izleme": "V2-H", "uyari": "V2-I",
    "guvenlik": "V2-J", "dokuman": "V2-K",
}


def modul_listesi() -> List[str]:
    return list(MODULLER)


def sistem_ozeti(test_sonuclari: Dict[str, int]) -> Dict:
    """test_sonuclari: {'48_v2e_arkatest': 16, ...} gibi sözlük.

    Döner: modül sayısı, toplam test, geçen test, faz→test eşlemesi.
    """
    toplam = sum(test_sonuclari.values())
    return {
        "modul_sayisi": len(MODULLER),
        "test_dosya_sayisi": len(test_sonuclari),
        "toplam_test": toplam,
        "moduller": MODULLER,
        "fazlar": sorted(set(MODUL_FAZ.values())),
    }


def rapor_taslak(ozet: Dict) -> str:
    satirlar = [
        "# QUANT V2 — Sistem Özeti (otomatik taslak)",
        "",
        f"- V2 modül sayısı: {ozet['modul_sayisi']}",
        f"- Test dosyası: {ozet['test_dosya_sayisi']} · toplam test: {ozet['toplam_test']}",
        f"- Kapsanan fazlar: {', '.join(ozet['fazlar'])}",
        "",
        "## Modüller",
        "",
    ]
    for m in ozet["moduller"]:
        satirlar.append(f"- `{m}` ({MODUL_FAZ.get(m, '?')})")
    satirlar.append("")
    satirlar.append("> NOT: Bu taslak yapısaldır; nihai rapor insan onayıyla "
                    "tamamlanır. MAINNET kilitli kalır (testnet modu).")
    return "\n".join(satirlar)
