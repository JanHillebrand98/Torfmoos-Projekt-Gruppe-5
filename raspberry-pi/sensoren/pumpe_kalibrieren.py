#!/usr/bin/env python3
# Kalibriert die Pumpe: pumpt eine feste Zeit, danach die gemessenen ml eingeben -> ml pro Sekunde
# Teil der Sphagnum-Box: läuft auf dem Raspberry Pi 5 (Stand beim Abbau am 25.11.2026)
import sys
import time

from gpiozero import OutputDevice

DAUER = float(sys.argv[1]) if len(sys.argv) > 1 else 30  # Sekunden

pumpe = OutputDevice(24, active_high=True, initial_value=False)  # Pin 18, Relais 2
try:
    input(f"Schlauch in den Messbecher halten, dann Enter drücken (Pumpe läuft {DAUER:.0f} s) ...")
    pumpe.on()
    time.sleep(DAUER)
finally:
    pumpe.off()
ml = float(input("Wie viele ml sind im Messbecher? ").replace(",", "."))
print(f"Ergebnis: {ml / DAUER:.2f} ml pro Sekunde")
