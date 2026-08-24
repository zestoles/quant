"""QUANT V2 — Çalıştırma & durum sertleştirme (V2-A) paketi.

Bu paket, Faz 6 canlı döngüsünü ağ/yordam çökmesine karşı korumak için
deterministik, ağsız-test-edilebilir bileşenler içerir:

  * emir_gunlugu   — dayanıklı, sona-eklemeli emir günlüğü + müşteri emir kimliği
  * mutabakat      — yerel durum ↔ borsa gerçeği uzlaştırması (A1/A3)
  * taze           — bayat veri → fail-closed kapısı (A5)
  * kalp_atisi      — faz 6 için canlılık/nabız izleme (A6)
  * durum_deposu   — atomik durum + günlük entegrasyonu

Tüm modüller ağa GİTMEZ; yalnızca kendilerine verilen nesnelerle çalışır.
Böylece çökme-penceresi (A2) ve kısmi dolum (A3) testleri ağsız koşulabilir.
"""

from __future__ import annotations

from . import (
    durum_deposu,
    emir_gunlugu,
    kalp_atisi,
    mutabakat,
    taze,
)

__all__ = [
    "durum_deposu",
    "emir_gunlugu",
    "kalp_atisi",
    "mutabakat",
    "taze",
]
