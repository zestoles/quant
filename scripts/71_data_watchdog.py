"""V2 — Veri tazeleme + WATCHDOG (Campaign-4 Part G).

Ox Alpha olmadan da çalışacak günlük rutin:
  1. Funding arşivlerini güncelle (data.binance.vision aylık zip'ler).
  2. Carry forward-gate durumunu yeniden değerlendir.
  3. Carry SHADOW heartbeat'ini denetle; >26 saat sessizse görevi tetikle.
  4. Panel/dashboard için küçük bir durum anlık görüntüsü yaz.

Kural: bu betik YENİ hipotez araştırması BAŞLATMAZ; yalnızca donmuş,
preregistered soy hatların veri/durum bakımını yapar.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime, timezone

PY = sys.executable
KOK = r"C:\quant"
HEARTBEAT = os.path.join(KOK, "measurements", "shadow", "heartbeat.json")
PANEL = os.path.join(KOK, "measurements", "shadow", "panel_snapshot.json")


def calistir(args):
    r = subprocess.run([PY] + args, capture_output=True, text=True,
                       cwd=KOK)
    return r.returncode, (r.stdout or "").strip().splitlines()[-1:] 


def main() -> int:
    rapor = {"utc": datetime.now(timezone.utc).isoformat()}
    kod, cikti = calistir([r"C:\quant\scripts\68_funding_backfill.py"])
    rapor["backfill"] = {"kod": kod, "son": cikti}

    kod, cikti = calistir([r"C:\quant\scripts\70_carry_gate_eval.py"])
    rapor["gate"] = {"kod": kod, "son": cikti}
    gate_durumu = {}
    try:
        gate_durumu = json.load(open(os.path.join(
            KOK, "measurements", "carry_gate_status.json"), encoding="utf-8"))
        rapor["gate"]["sonuc"] = gate_durumu.get("sonuc")
    except Exception as e:
        # K1: kapinin sonucu raporun EN onemli alani; okunamamasi sessizce
        # gecilemez, yoksa rapor "sorun yok" gibi gorunur.
        rapor["gate"]["sonuc"] = None
        rapor["gate"]["okuma_hatasi"] = f"{type(e).__name__}: {str(e)[:80]}"

    # SHADOW watchdog
    gecikme_saat = None
    try:
        hb = json.load(open(HEARTBEAT, encoding="utf-8"))
        son = datetime.fromisoformat(hb["son_kosultma_utc"])
        gecikme_saat = (datetime.now(timezone.utc) - son).total_seconds() / 3600.0
        if gecikme_saat > 26.0:
            subprocess.run(["schtasks", "/Run", "/TN", "QuantV2-CarryShadow"],
                           capture_output=True, text=True)
            rapor["watchdog"] = f"gorev tetiklendi ({gecikme_saat:.1f}h sessizlik)"
        else:
            rapor["watchdog"] = f"saglikli ({gecikme_saat:.1f}h)"
    except Exception as e:
        rapor["watchdog"] = f"heartbeat okunamadi: {e}"

    satir = 0
    try:
        with open(os.path.join(KOK, "measurements", "shadow",
                               "carry_shadow.jsonl"), encoding="utf-8") as f:
            for _ in f:
                satir += 1
    except Exception:
        pass
    rapor["shadow_kayit"] = satir

    # ---- Campaign-8: birleşik gate değerlendirici + görev denetimi ----------
    kod_g, cikti_g = calistir([r"C:\quant\scripts\87_gate_controller.py"])
    rapor["gate_controller"] = {"kod": kod_g, "son": cikti_g}

    # ---- Watchdog §17: evaluate + reports + rotate + audit ----
    kod_e, cikti_e = calistir([r"C:\quant\scripts\98_alerts.py", "--evaluate"])
    rapor["watchdog_evaluate"] = {"kod": kod_e, "son": cikti_e}

    kod_r, cikti_r = calistir([r"C:\quant\scripts\101_reports.py"])
    rapor["watchdog_101_reports"] = {"kod": kod_r, "son": cikti_r}

    kod_s, cikti_s = calistir([r"C:\quant\scripts\102_capital_sim.py"])
    rapor["watchdog_102_capital"] = {"kod": kod_s, "son": cikti_s}

    kod_b, cikti_b = calistir([r"C:\quant\scripts\105_backup_rotate.py"])
    rapor["watchdog_105_rotate"] = {"kod": kod_b, "son": cikti_b}

    kod_a, cikti_a = calistir([r"C:\quant\scripts\106_evidence_auditor.py"])
    rapor["watchdog_106_audit"] = {"kod": kod_a, "son": cikti_a}

    # Carry getiri izleyicisi: carry'nin beklenen getirisi ÖNCEDEN
    # gözlemlenebilir (trailing funding). "Şu an ödüyor mu" sorusunu her bakım
    # turunda cevaplar. Eşik ARAMAZ; bilinen büyüklüklerden başabaş hesaplar.
    kod_g, cikti_g = calistir(
        [r"C:\quant\scripts\115_carry_getiri_izleyici.py"])
    rapor["watchdog_115_carry_getiri"] = {"kod": kod_g, "son": cikti_g}
    try:
        _cg = json.load(open(os.path.join(KOK, "measurements",
                                          "carry_getiri_durumu.json"),
                             encoding="utf-8"))
        rapor["carry_getiri_karari"] = _cg.get("karar")
        rapor["carry_getiri_neden"] = _cg.get("neden")
    except Exception as e:
        rapor["carry_getiri_karari"] = None
        rapor["carry_getiri_okuma_hatasi"] = f"{type(e).__name__}"

    # stored counts for healthcheck 92
    rapor["alerts_open"] = rapor["watchdog_evaluate"].get("son", "")
    # simplify: count of unresolved alerts from 98 output if available
    # 98 --evaluate measurements/alerts/unresolved.json yazar.
    # Eski kod HERHANGI bir hatada 0 yaziyordu: okunamayan bir alarm dosyasi
    # "acik alarm yok" gibi gorunuyordu (fail-open, K1 ihlali). Artik
    # "dosya hic yok" (mesru sifir) ile "dosya bozuk" ayrilir.
    # 98 --evaluate measurements/alerts/unresolved.json yazar.
    # Iki hata vardi:
    #  (a) HERHANGI bir hatada 0 yaziliyordu -> okunamayan alarm dosyasi
    #      "acik alarm yok" gibi gorunuyordu (fail-open, K1 ihlali).
    #  (b) `au.get("count", 0)` okunuyordu ama dosyada `count` anahtari HIC
    #      YOK; alan {"alerts": [...], "guncelleme_utc": ...}. Yani sayac
    #      yapisal olarak HER ZAMAN 0'di, gercek alarm olsa bile.
    # Ayrica INFO seviyesi durum bildirimleri (ornegin "momentum gate =
    # COLLECTING") gercek sorunlarla ayni torbadaydi; artik ayriliyor.
    _au_yol = os.path.join(KOK, "measurements", "alerts", "unresolved.json")
    if not os.path.exists(_au_yol):
        rapor["alerts_open"] = 0
        rapor["alerts_dikkat"] = 0
    else:
        try:
            au = json.load(open(_au_yol, encoding="utf-8"))
            _liste = au.get("alerts") or []
            rapor["alerts_open"] = len(_liste)
            rapor["alerts_dikkat"] = sum(
                1 for a in _liste
                if str(a.get("severity", "")).upper() != "INFO")
            rapor["alerts_ozet"] = [
                f"{a.get('severity')}:{a.get('key')}" for a in _liste[:10]]
        except Exception as e:
            rapor["alerts_open"] = None
            rapor["alerts_dikkat"] = None
            rapor["alerts_okuma_hatasi"] = f"{type(e).__name__}: {str(e)[:80]}"
    rapor["integrity_pass"] = rapor["watchdog_106_audit"].get("son", "")
    try:
        ei = json.load(open(os.path.join(KOK, "measurements",
                                          "evidence_integrity.json"),
                             encoding="utf-8"))
        rapor["integrity_pass"] = ei.get("pass", False)
    except Exception:
        rapor["integrity_pass"] = False
    bak = json.load(open(os.path.join(KOK, "measurements",
                                       "backup_rotation.json"),
                          encoding="utf-8")) \
        if os.path.exists(os.path.join(KOK, "measurements",
                                         "backup_rotation.json")) else {}
    rapor["backup_utc"] = bak.get("utc", "")

    gorevler = ["QuantV2-CarryShadow", "QuantV2-DataRefresh",
                "QuantV2-ResearchShadow", "QuantV2-C6Shadow",
                "QuantV2-C7Shadow", "QuantV2-CCServer"]
    # CCServer canlı mı? değilse görevi tetikle (tek-örnek, port kilidi var)
    import urllib.request as _ur
    try:
        _ur.urlopen("http://127.0.0.1:8086/api/health", timeout=3)
        cc_alive = True
    except Exception:
        cc_alive = False
        subprocess.run(["schtasks", "/Run", "/TN", "QuantV2-CCServer"],
                       capture_output=True)
    rapor["cc_server_alive"] = cc_alive
    gorev_durum = {}
    for g in gorevler:
        q = subprocess.run(["schtasks", "/Query", "/TN", g],
                           capture_output=True, text=True)
        gorev_durum[g] = {"var": q.returncode == 0}
    rapor["gorevler"] = gorev_durum

    # _oku helper for the rest of main
    def _oku(yol, v=None):
        try:
            return json.load(open(yol, encoding="utf-8"))
        except Exception:
            return v

    # ---- CCServer self-healing (§7) -----------------------------------------
    cc_hb = os.path.join(KOK, "measurements", "shadow",
                         "cc_server_heartbeat.json")
    cc_yas = None
    try:
        with open(cc_hb, encoding="utf-8") as f:
            hb = json.load(f)
        ts = (hb.get("son_kosultma_utc") or hb.get("guncelleme_utc")
              or hb.get("son_utc"))
        if ts:
            cc_yas = round((datetime.now(timezone.utc) -
                            datetime.fromisoformat(ts)).total_seconds() / 3600, 1)
    except Exception:
        cc_yas = None
    cc_sayac = _oku(os.path.join(KOK, "measurements",
                                 "cc_server_crashes.json"),
                    {"count": 0, "son_utc": None})
    if cc_yas is None or cc_yas > 26:
        if cc_sayac.get("count", 0) < 3:
            subprocess.run(["schtasks", "/Run", "/TN", "QuantV2-CCServer"],
                           capture_output=True)
            cc_sayac["count"] = cc_sayac.get("count", 0) + 1
            cc_sayac["son_utc"] = datetime.now(timezone.utc).isoformat()
            json.dump(cc_sayac, open(os.path.join(
                KOK, "measurements", "cc_server_crashes.json"), "w",
                encoding="utf-8"), indent=1)
            rapor["cc_selfheal"] = (f"restart denendi (deneme "
                                    f"{cc_sayac['count']}/3)")
        else:
            rapor["cc_selfheal"] = ("restart-dongusu durduruldu (3+); "
                                    "CRITICAL alert icin 98 kullanilmali")
    else:
        rapor["cc_selfheal"] = f"saglikli ({cc_yas} sa)"

    # heartbeat yaşları
    def _oku(yol, v=None):
        try:
            return json.load(open(yol, encoding="utf-8"))
        except Exception:
            return v

    def yas(yol):
        try:
            hb = json.load(open(yol, encoding="utf-8"))
            ts = (hb.get("son_kosultma_utc") or hb.get("guncelleme_utc")
                  or hb.get("son_utc"))
            return round((datetime.now(timezone.utc) -
                          datetime.fromisoformat(ts)).total_seconds() / 3600, 1)
        except Exception:
            return None
    rapor["heartbeat_yas_saat"] = {
        "carry": yas(os.path.join(KOK, "measurements", "shadow",
                                  "heartbeat.json")),
        "research_shadow": yas(os.path.join(KOK, "measurements",
                                            "research_shadow", "state.json")),
        "c6a": yas(os.path.join(KOK, "measurements", "research_shadow",
                                "c6a", "state.json")),
        "c7plain": yas(os.path.join(KOK, "measurements", "research_shadow",
                                    "c7plain", "state.json")),
    }
    # dashboard yenile (V2 statik + V3 command center)
    kod_d, cikti_d = calistir([r"C:\quant\scripts\91_dashboard.py"])
    rapor["dashboard"] = {"kod": kod_d, "son": cikti_d}
    kod_v3, cikti_v3 = calistir([r"C:\quant\scripts\95_command_center.py"])
    rapor["command_center"] = {"kod": kod_v3, "son": cikti_v3}
    json.dump(rapor, open(os.path.join(KOK, "measurements", "ops_health.json"),
                          "w", encoding="utf-8"), indent=1,
              ensure_ascii=False)
    json.dump(rapor, open(PANEL, "w", encoding="utf-8"), indent=1,
              ensure_ascii=False)

    print(json.dumps(rapor, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
