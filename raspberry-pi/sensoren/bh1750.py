# BH1750: Helligkeit über I2C (Adresse 0x23)
# Teil der Sphagnum-Box: läuft auf dem Raspberry Pi 5 (Stand beim Abbau am 25.11.2026)
import i2c_bus

_sensor = None

def lesen():
    """Gibt die Helligkeit in Lux zurück."""
    global _sensor
    if _sensor is None:
        import adafruit_bh1750
        _sensor = adafruit_bh1750.BH1750(i2c_bus.holen())
    return _sensor.lux