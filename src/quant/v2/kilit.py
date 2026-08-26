"""V2 — Kolektörler için tek-örnek kilidi.

Neden gerekli
-------------
Kolektörler slotu şöyle tekilleştiriyordu:

    1. `state.json` oku  ->  slot yazılmış mı?
    2. hayırsa kanıt satırını YAZ
    3. `state.json`'a slotu işle

Bu bir **kontrol-et/kullan yarışıdır** (TOCTOU): iki süreç 1. adımı 2. adımdan
önce yaparsa ikisi de "yazılmamış" görür ve aynı slot için iki satır yazılır.
Fiilen yaşandı — zamanlanmış görev `:53`'te koşarken DR arıza kampanyası aynı
kolektörü elle çalıştırdı ve zincirde `duplicate id` oluştu.

Windows görev ayarındaki `MultipleInstances: IgnoreNew` yalnızca **görevin
kendisinin** ikinci kez başlamasını engeller; elle ya da başka bir scriptten
gelen koşuya karşı koruma sağlamaz.

Kullanım
--------
    from quant.v2.kilit import tek_ornek

    with tek_ornek("c7plain") as aldim:
        if not aldim:
            print("baska bir ornek calisiyor; atlandi")
            return 0
        ...

Kilit dosyası PID ve zaman damgası taşır. Süreç kilidi bırakmadan ölürse
(TK-1 uyarınca bu makinede olağan) `ttl_saniye` sonra bayat sayılır ve
devralınır; böylece ölü bir kilit kolektörü kalıcı olarak durduramaz.
"""

from __future__ import annotations

import contextlib
import json
import os
import time
from datetime import datetime, timezone

KILIT_DIZIN = os.path.join(r"C:\quant", "measurements", "kilit")


def _yol(ad: str) -> str:
    return os.path.join(KILIT_DIZIN, f"{ad}.lock")


def _bayat_mi(yol: str, ttl_saniye: float) -> bool:
    try:
        return (time.time() - os.path.getmtime(yol)) > ttl_saniye
    except OSError:
        return True


@contextlib.contextmanager
def tek_ornek(ad: str, ttl_saniye: float = 1800.0):
    """Aynı adla ikinci bir örneğin çalışmasını engeller.

    `True` verirse kilit alınmıştır; `False` verirse başka bir örnek koşuyor
    ve çağıran HİÇBİR ŞEY YAZMADAN çıkmalıdır.
    """
    os.makedirs(KILIT_DIZIN, exist_ok=True)
    yol = _yol(ad)
    fd = None
    for _deneme in range(2):
        try:
            fd = os.open(yol, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            break
        except FileExistsError:
            if _bayat_mi(yol, ttl_saniye):
                # Sahibi ölmüş: kilidi devral. Silme başarısız olursa
                # (başkası aynı anda devraldı) ikinci denemede yine
                # FileExistsError alınır ve temiz şekilde vazgeçilir.
                with contextlib.suppress(OSError):
                    os.remove(yol)
                continue
            fd = None
            break
    if fd is None:
        yield False
        return
    try:
        os.write(fd, json.dumps({
            "pid": os.getpid(),
            "utc": datetime.now(timezone.utc).isoformat(),
        }).encode("utf-8"))
        os.close(fd)
        fd = None
        yield True
    finally:
        if fd is not None:
            with contextlib.suppress(OSError):
                os.close(fd)
        with contextlib.suppress(OSError):
            os.remove(yol)
