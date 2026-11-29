#!/usr/bin/env python3
# Bewässerung: ab NACHFUELLEN_AB_MM in 2-s-Stößen nachfüllen, bis ZIEL_MM erreicht ist
# Teil der Sphagnum-Box: läuft auf dem Raspberry Pi 5 (Stand beim Abbau am 25.11.2026)
import time

from gpiozero import OutputDevice

import wasserstand

ZIEL_MM = 55
NACHFUELLEN_AB_MM = 50
STOSS_S = 2          # ca. 53 ml (Pumpe: 26,5 ml/s)
WARTEN_S = 60
MAX_STOESSE = 4     # danach keine Bewässerung mehr bis zum Neustart
MAX_PRO_TAG = 6     # höchstens 6 Stöße (ca. 320 ml) in 24 Stunden

pumpe = OutputDevice(24, active_high=True, initial_value=False)  # Pin 18, Relais 2
gesperrt = False
stoesse = []  # Zeitpunkte der Stöße der letzten 24 Stunden


def messen():
    try:
        return wasserstand.lesen()
    except OSError as e:  # Sensor antwortet kurz nicht
        print(f"Sensorfehler: {e}", flush=True)
        return None


while True:
    w = messen()
    print(f"Wasserstand {w} mm", flush=True)
    if not gesperrt and w is not None and w <= NACHFUELLEN_AB_MM:
        for stoss in range(MAX_STOESSE):
            stoesse = [t for t in stoesse if time.time() - t < 24 * 3600]
            if len(stoesse) >= MAX_PRO_TAG:
                print("Tageslimit erreicht, keine weiteren Stöße", flush=True)
                break
            stoesse.append(time.time())
            print(f"Stoß {stoss + 1}: Pumpe {STOSS_S} s an", flush=True)
            pumpe.on()
            time.sleep(STOSS_S)
            pumpe.off()
            print(f"Warte {WARTEN_S} s ...", flush=True)
            time.sleep(WARTEN_S)
            w = messen()
            print(f"Wasserstand {w} mm", flush=True)
            if w is not None and w >= ZIEL_MM:
                print("Ziel erreicht", flush=True)
                break
        else:
            gesperrt = True
            print("Gesperrt: Ziel nicht erreicht, bitte prüfen", flush=True)
    print("Nächste Prüfung in 1 Stunde", flush=True)
    time.sleep(3600)
