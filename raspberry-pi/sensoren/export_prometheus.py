#!/usr/bin/env python3
# Exportiert die Messwerte eines Tages aus Prometheus als CSV
# Teil der Sphagnum-Box: läuft auf dem Raspberry Pi 5 (Stand beim Abbau am 25.11.2026)
# Vorher Tunnel öffnen: ssh -L 9090:localhost:9090 admin@<Pi-Adresse>
# Aufruf aus dem Repo-Ordner: python3 auswertung/export_prometheus.py 2026-10-29
import csv
import json
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timedelta

PROMETHEUS = "http://localhost:9090"
SCHRITT = 60  # Sekunden zwischen zwei Zeilen
METRIKEN = {
    "temperatur_dht22": 'raum_temperatur_celsius{sensor="dht22"}',
    "luftfeuchte": "raum_luftfeuchte_prozent",
    "luftdruck": "raum_luftdruck_hpa",
    "co2": "raum_co2_ppm",
    "licht": "raum_helligkeit_lux",
    "wasserstand_mm": "box_wasserstand_mm",
    "licht_an": "box_licht_an",
    "vernebler_an": "box_vernebler_an",
    "luefter_an": "box_luefter_an",
}

tag = sys.argv[1] if len(sys.argv) > 1 else datetime.now().strftime("%Y-%m-%d")
start = datetime.strptime(tag, "%Y-%m-%d")
ende = start + timedelta(days=1)

zeilen = {}
for name, abfrage in METRIKEN.items():
    parameter = urllib.parse.urlencode({
        "query": abfrage,
        "start": start.timestamp(),
        "end": ende.timestamp(),
        "step": SCHRITT,
    })
    with urllib.request.urlopen(f"{PROMETHEUS}/api/v1/query_range?{parameter}") as antwort:
        ergebnis = json.load(antwort)["data"]["result"]
    werte = ergebnis[0]["values"] if ergebnis else []
    for zeitpunkt, wert in werte:
        zeilen.setdefault(int(zeitpunkt), {})[name] = wert

datei = f"daten/roh/{tag}_sensoren.csv"
with open(datei, "w", newline="") as f:
    schreiber = csv.writer(f)
    schreiber.writerow(["zeit"] + list(METRIKEN))
    for zeitpunkt in sorted(zeilen):
        zeit = datetime.fromtimestamp(zeitpunkt).isoformat()
        schreiber.writerow([zeit] + [zeilen[zeitpunkt].get(n, "") for n in METRIKEN])

print(f"{len(zeilen)} Zeilen gespeichert in {datei}")
