#!/usr/bin/env python3
# Liest alle Sensoren und stellt die Werte für Prometheus bereit (Port 8000)
# Teil der Sphagnum-Box: läuft auf dem Raspberry Pi 5 (Stand beim Abbau am 25.11.2026)
import time

from prometheus_client import Gauge, start_http_server

import bh1750
import bmp280
import dht22
import mhz19b
import wasserstand

INTERVALL = 10                # Sekunden zwischen zwei Messungen
INTERVALL_WASSERSTAND = 600   # Wasserstand alle 10 Minuten

temperatur = Gauge("raum_temperatur_celsius", "Temperatur (DHT22)", ["sensor"])
feuchte = Gauge("raum_luftfeuchte_prozent", "Relative Luftfeuchte (DHT22)")
druck = Gauge("raum_luftdruck_hpa", "Luftdruck (BMP280)")
co2 = Gauge("raum_co2_ppm", "CO2-Konzentration (MH-Z19B)")
licht = Gauge("raum_helligkeit_lux", "Helligkeit (BH1750)")
pegel = Gauge("box_wasserstand_mm", "Wasserstand über der Sensorspitze (Grove)")
sensor_ok = Gauge("raum_sensor_ok", "1 = Sensor liefert Werte, 0 = Fehler", ["sensor"])

def messen(name, sensor):
    """Liest einen Sensor und setzt sensor_ok auf 1 oder 0. Gibt bei Fehlern None zurück."""
    try:
        wert = sensor.lesen()
        sensor_ok.labels(name).set(1)
        return wert
    except Exception as fehler:
        sensor_ok.labels(name).set(0)
        print(f"{name}: {fehler}", flush=True)
        return None

if __name__ == "__main__":
    start_http_server(8000)
    print("Sensor-Exporter läuft auf Port 8000", flush=True)
    naechster_wasserstand = 0
    while True:
        werte = messen("dht22", dht22)
        if werte:
            temperatur.labels("dht22").set(werte[0])
            feuchte.set(werte[1])

        werte = messen("bmp280", bmp280)
        if werte:
            druck.set(werte[1])

        wert = messen("bh1750", bh1750)
        if wert is not None:
            licht.set(wert)

        wert = messen("co2", mhz19b)
        if wert is not None:
            co2.set(wert)

        if time.time() >= naechster_wasserstand:
            wert = messen("wasserstand", wasserstand)
            if wert is not None:
                pegel.set(wert)
            naechster_wasserstand = time.time() + INTERVALL_WASSERSTAND

        time.sleep(INTERVALL)