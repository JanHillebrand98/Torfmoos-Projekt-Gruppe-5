#!/usr/bin/env python3
# Regelt Vernebler (Luftfeuchte), Lüfter (CO2 und Temperatur) und Licht (Uhrzeit) der Sphagnum-Box
# Teil der Sphagnum-Box: läuft auf dem Raspberry Pi 5 (Stand beim Abbau am 25.11.2026)
import time
import urllib.request
from datetime import datetime

from gpiozero import OutputDevice
from prometheus_client import Gauge, start_http_server

FEUCHTE_AN = 80    # unter diesem Wert Vernebler an (%)
FEUCHTE_AUS = 85   # ab diesem Wert Vernebler aus (%)
NEBEL_MAX = 30     # Sekunden hoechstens am Stueck
NEBEL_PAUSE = 60   # Sekunden Pause danach, damit sich der Nebel verteilt

CO2_AN = 400       # unter diesem Wert Lüfter an (ppm), frische Luft rein
CO2_AUS = 450      # ab diesem Wert ist genug frische Luft da (ppm)
TEMP_AN = 25       # über diesem Wert Lüfter an (°C), Box kühlen
TEMP_AUS = 24      # ab hier abwärts ist es wieder kühl genug (°C)
LUEFTER_MAX = 600  # Sekunden hoechstens am Stueck
LUEFTER_PAUSE = 600  # Sekunden Pause danach

LICHT_VON = 7      # Uhr
LICHT_BIS = 19     # Uhr
INTERVALL = 5      # Sekunden zwischen zwei Pruefungen

vernebler = OutputDevice(17, active_high=True, initial_value=False)  # Pin 11
luefter = OutputDevice(18, active_high=True, initial_value=False)    # Pin 12
licht = OutputDevice(23, active_high=True, initial_value=False)      # Pin 16, Relais IN1

vernebler_an = Gauge("box_vernebler_an", "1 = Vernebler laeuft")
luefter_an = Gauge("box_luefter_an", "1 = Luefter laeuft")
licht_an = Gauge("box_licht_an", "1 = Licht an")

def lese_messwerte():
    """Holt alle Werte vom Sensor-Exporter als Woerterbuch. Bei Fehlern ein leeres Woerterbuch."""
    try:
        with urllib.request.urlopen("http://localhost:8000/metrics", timeout=5) as antwort:
            zeilen = antwort.read().decode().splitlines()
    except OSError:
        return {}
    return dict(zeile.rsplit(" ", 1) for zeile in zeilen if zeile and not zeile.startswith("#"))

def wert(werte, name, sensor):
    """Gibt den Messwert zurueck oder None, wenn der Sensor gerade keine gueltigen Werte liefert."""
    if float(werte.get(f'raum_sensor_ok{{sensor="{sensor}"}}', 0)) != 1 or name not in werte:
        return None
    return float(werte[name])

def luefter_regeln(co2, temperatur, zustand):
    """Lüfter an bei zu wenig CO2 oder zu hoher Temperatur, aus wenn beides wieder passt."""
    jetzt = time.time()
    zu_wenig_co2 = co2 is not None and co2 < CO2_AN
    zu_warm = temperatur is not None and temperatur > TEMP_AN
    alles_gut = (co2 is None or co2 >= CO2_AUS) and (temperatur is None or temperatur <= TEMP_AUS)
    if luefter.value:
        if alles_gut or jetzt - zustand["seit"] >= LUEFTER_MAX:
            luefter.off()
            zustand["pause_bis"] = jetzt + LUEFTER_PAUSE
            print(f"Luefter AUS (CO2 {co2}, Temperatur {temperatur})", flush=True)
    elif (zu_wenig_co2 or zu_warm) and jetzt >= zustand["pause_bis"]:
        luefter.on()
        zustand["seit"] = jetzt
        print(f"Luefter AN (CO2 {co2}, Temperatur {temperatur})", flush=True)

def regeln(geraet, messwert, an_unter, aus_ab, max_dauer, pause, zustand, name):
    """Zweipunktregelung mit Hoechstdauer und Pause. zustand haelt Startzeit und Pausenende."""
    jetzt = time.time()
    if geraet.value:
        if messwert is None or messwert >= aus_ab or jetzt - zustand["seit"] >= max_dauer:
            geraet.off()
            zustand["pause_bis"] = jetzt + pause
            print(f"{name} AUS ({messwert})", flush=True)
    elif messwert is not None and messwert < an_unter and jetzt >= zustand["pause_bis"]:
        geraet.on()
        zustand["seit"] = jetzt
        print(f"{name} AN ({messwert})", flush=True)

if __name__ == "__main__":
    start_http_server(8001)
    print("Steuerung laeuft (Messwerte auf Port 8001)", flush=True)
    nebel = {"seit": 0, "pause_bis": 0}
    luft = {"seit": 0, "pause_bis": 0}
    while True:
        soll_licht = LICHT_VON <= datetime.now().hour < LICHT_BIS
        if soll_licht != licht.value:
            licht.value = soll_licht
            print("Licht", "AN" if soll_licht else "AUS", flush=True)

        werte = lese_messwerte()
        feuchte = wert(werte, "raum_luftfeuchte_prozent", "dht22")
        co2 = wert(werte, "raum_co2_ppm", "co2")
        temperatur = wert(werte, 'raum_temperatur_celsius{sensor="dht22"}', "dht22")
        regeln(vernebler, feuchte, FEUCHTE_AN, FEUCHTE_AUS, NEBEL_MAX, NEBEL_PAUSE, nebel, "Vernebler")
        luefter_regeln(co2, temperatur, luft)

        vernebler_an.set(vernebler.value)
        luefter_an.set(luefter.value)
        licht_an.set(licht.value)
        time.sleep(INTERVALL)
