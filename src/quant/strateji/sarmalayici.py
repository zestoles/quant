"""NautilusTrader sarmalayıcısı — saf strateji mantığının ince kabuğu.

Mantık burada DEĞİL, `aileler/` altındaki saf fonksiyonlarda yaşar
(`tanim.py` modül dokümanı). Bu dosya yalnızca iki şeyi yapar:

  1. Barları teker teker biriktirir (canlı/backtest akışı böyle gelir),
  2. Her barda saf fonksiyonun kararını sorar ve hedef pozisyonu bildirir.

---------------------------------------------------------------------------
ZAMANLAMA — bir bar kayması buraya sızmasın
---------------------------------------------------------------------------
`on_bar(bar_t)`, **t barı kapandığında** tetiklenir. O anda kurulacak
pozisyon `t+1` barı boyunca tutulacaktır, yani `pozisyon[t+1] = durum[t]`.

Bu yüzden sarmalayıcı `Strateji.durum()` kullanır, `Strateji.pozisyon()`
değil. `pozisyon` kullanılsaydı önek `t`'de bittiği için elde edilen değer
`durum[t-1]` olurdu — **bir bar geç**. Sonuç yine makul görünürdü ve
hiçbir yerde hata vermezdi; eşdeğerlik testi tam bu kaymayı arar.

---------------------------------------------------------------------------
KAPSAM SINIRI — dürüstlük kaydı
---------------------------------------------------------------------------
Faz 2'de sınanan, sarmalayıcının **karar mantığıdır**: aynı barlarda saf
fonksiyonla aynı hedef pozisyonu üretmesi ve aynı parametre kabul/ret
davranışını göstermesi. Emir gönderme, dolum, kısmi dolum ve borsa
mutabakatı YOLU BU FAZDA SINANMAZ — o Faz 5/6'nın işidir.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from quant.strateji.tanim import BarSerisi, Strateji


class SarmalayiciCekirdek:
    """Framework'ten bağımsız artımlı çekirdek.

    Ayrı tutulmasının sebebi test edilebilirlik: eşdeğerlik testi, bir
    NautilusTrader motoru ayağa kaldırmadan artımlı yolu vektörel yolla
    karşılaştırabilsin. NautilusTrader `Strategy`'si bu çekirdeği kullanır,
    kendi kopyasını tutmaz — iki yolun ayrışması böylece yapısal olarak
    engellenir.
    """

    def __init__(self, strateji: Strateji, parametreler: dict[str, Any],
                 sembol: str, zaman_dilimi: str):
        # Parametre doğrulaması saf fonksiyonunkiyle AYNI kapıdan geçer;
        # sarmalayıcı kendi gevşek kopyasını tutmaz (eşdeğerliğin 2. ekseni).
        strateji.uzay.dogrula(parametreler)
        self.strateji = strateji
        self.parametreler = dict(parametreler)
        self.sembol = sembol
        self.zaman_dilimi = zaman_dilimi
        self._zaman: list[int] = []
        self._acilis: list[float] = []
        self._yuksek: list[float] = []
        self._dusuk: list[float] = []
        self._kapanis: list[float] = []
        self._hacim: list[float] = []
        self.hedef_pozisyon: float = 0.0

    def __len__(self) -> int:
        return len(self._kapanis)

    def _seri(self) -> BarSerisi:
        return BarSerisi(
            sembol=self.sembol, zaman_dilimi=self.zaman_dilimi,
            zaman_ms=np.asarray(self._zaman, dtype="int64"),
            acilis=np.asarray(self._acilis, dtype="float64"),
            yuksek=np.asarray(self._yuksek, dtype="float64"),
            dusuk=np.asarray(self._dusuk, dtype="float64"),
            kapanis=np.asarray(self._kapanis, dtype="float64"),
            hacim=np.asarray(self._hacim, dtype="float64"),
        )

    def bar_ekle(self, zaman_ms: int, acilis: float, yuksek: float,
                 dusuk: float, kapanis: float, hacim: float) -> float:
        """Kapanan barı işler ve BİR SONRAKİ bar için hedef pozisyonu döndürür."""
        self._zaman.append(int(zaman_ms))
        self._acilis.append(float(acilis))
        self._yuksek.append(float(yuksek))
        self._dusuk.append(float(dusuk))
        self._kapanis.append(float(kapanis))
        self._hacim.append(float(hacim))

        # durum[t]: t barının kapanışında verilen karar (kaydırılmamış).
        durum = self.strateji.durum(self._seri(), self.parametreler)
        self.hedef_pozisyon = float(durum[-1])
        return self.hedef_pozisyon


def _nautilus_strateji_sinifi():
    """NautilusTrader `Strategy` alt sınıfını GEÇ üretir.

    Geç üretim bilinçlidir: `tanim.py` ve `aileler/` framework'süz kalmalı
    ve K6 testleri NautilusTrader kurulu olmadan da koşabilmelidir. Import
    modül düzeyinde yapılsaydı bu bağımsızlık kaybolurdu.
    """
    from nautilus_trader.config import StrategyConfig
    from nautilus_trader.model.data import BarType
    from nautilus_trader.trading.strategy import Strategy

    class TrendTakibiConfig(StrategyConfig, frozen=True):
        bar_tipi: str
        varyant: str
        parametreler: dict

    class TrendTakibiStrateji(Strategy):
        """Saf mantığı NautilusTrader akışına bağlayan kabuk.

        Emir gönderme Faz 5'te eklenecektir; burada yalnızca hedef pozisyon
        hesaplanır ve loglanır (bkz. modül dokümanı, kapsam sınırı).
        """

        def __init__(self, config: TrendTakibiConfig) -> None:
            super().__init__(config)
            from quant.strateji.aileler import trend_takibi as tt

            self._cekirdek = SarmalayiciCekirdek(
                strateji=tt.varyant(config.varyant),
                parametreler=dict(config.parametreler),
                sembol=str(BarType.from_str(config.bar_tipi).instrument_id.symbol),
                zaman_dilimi="1h" if "HOUR" in config.bar_tipi else "1d",
            )
            self._bar_tipi = BarType.from_str(config.bar_tipi)

        def on_start(self) -> None:
            self.subscribe_bars(self._bar_tipi)

        def on_bar(self, bar) -> None:
            hedef = self._cekirdek.bar_ekle(
                zaman_ms=bar.ts_event // 1_000_000,
                acilis=float(bar.open), yuksek=float(bar.high),
                dusuk=float(bar.low), kapanis=float(bar.close),
                hacim=float(bar.volume),
            )
            self.log.debug(f"hedef pozisyon: {hedef}")

    return TrendTakibiConfig, TrendTakibiStrateji


def nautilus_siniflari():
    """(Config, Strategy) çiftini döndürür. NautilusTrader gerektirir."""
    return _nautilus_strateji_sinifi()
