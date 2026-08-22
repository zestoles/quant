"""quant-faz0 — altyapı, veri ve ölçüm katmanı.

Bu pakette trading mantığı YOKTUR ve olmayacaktır.
Sinyal, strateji, gösterge, emir, portföy yönetimi bu projenin Faz 0 kapsamı dışındadır.
"""

from __future__ import annotations

import sys

__version__ = "0.1.0"


def _konsolu_utf8_sabitle() -> None:
    """stdout/stderr'i UTF-8'e sabitler (S13).

    Windows konsolu, kullanıcının yerel ayarına bağlı bir kod sayfası kullanır
    (bu makinede cp1254). Platform varsayılanına güvenilmez (K5) — ve bu K5
    yalnızca alt süreç/dosya okumayı değil, konsola YAZMAYI da kapsar:
    cp1254'ün kodlayamadığı bir karakter (`→` gibi) `print()` ile
    `UnicodeEncodeError` ile çöker, `logging` modülü üzerinden ise
    `Handler.handleError()` tarafından SESSİZCE yutulur — script 0 çıkış
    koduyla biter, o log satırı konsolda hiç görünmez. Her iki yol da tek
    kaynağa (bu paketin import'u) bağlı olduğu için düzeltme buraya konur;
    her script otomatik miras alır.
    """
    for akis_adi in ("stdout", "stderr"):
        akis = getattr(sys, akis_adi, None)
        reconfigure = getattr(akis, "reconfigure", None)
        if reconfigure is None:
            continue
        try:
            reconfigure(encoding="utf-8", errors="backslashreplace")
        except (ValueError, OSError) as e:
            # Sabitleme başarısız oldu — burada da sessizce geçilmez.
            gercek = getattr(sys, f"__{akis_adi}__", None)
            if gercek is not None:
                gercek.write(f"UYARI: {akis_adi} UTF-8'e sabitlenemedi: {e}\n")


_konsolu_utf8_sabitle()
