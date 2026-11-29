# DHT22: Temperatur und Luftfeuchte über den Kernel-Treiber (GPIO4, Pin 7)
# Teil der Sphagnum-Box: läuft auf dem Raspberry Pi 5 (Stand beim Abbau am 25.11.2026)
import glob
import time

def lesen():
    """Gibt (Temperatur in °C, Luftfeuchte in %) zurück."""
    pfad = glob.glob("/sys/bus/iio/devices/iio:device*")[0]
    for _ in range(5):
        try:
            with open(pfad + "/in_temp_input") as f:
                temperatur = int(f.read()) / 1000
            with open(pfad + "/in_humidityrelative_input") as f:
                feuchte = int(f.read()) / 1000
            return temperatur, feuchte
        except OSError:
            time.sleep(2)
    raise RuntimeError("keine gültige Messung")