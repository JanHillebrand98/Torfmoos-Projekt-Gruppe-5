# Grove Water Level Sensor (10 cm): Wasserstand über I2C (Adressen 0x77 und 0x78)
# Teil der Sphagnum-Box: läuft auf dem Raspberry Pi 5 (Stand beim Abbau am 25.11.2026)
import statistics
import time

import i2c_bus

ADRESSE_UNTEN = 0x77   # untere 8 Kontaktflächen
ADRESSE_OBEN = 0x78    # obere 12 Kontaktflächen
SCHWELLE = 50         # ab diesem Rohwert gilt eine Fläche als nass
MM_PRO_FLAECHE = 5     # 20 Flächen x 5 mm = 100 mm

def rohwerte(adresse, anzahl):
    """Liest die Rohwerte der Kontaktflächen eines Chips."""
    bus = i2c_bus.holen()
    puffer = bytearray(anzahl)
    while not bus.try_lock():
        pass
    try:
        bus.readfrom_into(adresse, puffer)
    finally:
        bus.unlock()
    return list(puffer)

def einmal_lesen():
    """Eine Einzelmessung: Wasserstand in mm über der Sensorspitze (0 bis 100 mm, in 5-mm-Schritten)."""
    flaechen = rohwerte(ADRESSE_UNTEN, 8) + rohwerte(ADRESSE_OBEN, 12)
    nasse = 0
    trocken = 0
    for nummer, wert in enumerate(flaechen, start=1):
        if wert > SCHWELLE:
            nasse = nummer
            trocken = 0
        else:
            trocken += 1
            if trocken == 2:  # zwei trockene Flaechen hintereinander: Wasser endet hier
                break

    return nasse * MM_PRO_FLAECHE


def lesen(anzahl=5, pause=0.2):
    """Median aus mehreren Einzelmessungen, um Ausreißer durch Tropfen zu glätten."""
    werte = []
    for _ in range(anzahl):
        werte.append(einmal_lesen())
        time.sleep(pause)
    return int(statistics.median(werte))
