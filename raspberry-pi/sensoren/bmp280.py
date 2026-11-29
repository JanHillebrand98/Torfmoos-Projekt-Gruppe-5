# BMP280: Luftdruck und Temperatur über I2C (Adresse 0x76)
# Teil der Sphagnum-Box: läuft auf dem Raspberry Pi 5 (Stand beim Abbau am 25.11.2026)
import i2c_bus

_sensor = None

def lesen():
    """Gibt (Temperatur in °C, Luftdruck in hPa) zurück."""
    global _sensor
    if _sensor is None:
        import adafruit_bmp280
        for adresse in (0x76, 0x77):
            try:
                _sensor = adafruit_bmp280.Adafruit_BMP280_I2C(i2c_bus.holen(), address=adresse)
                break
            except Exception:
                pass
        else:
            raise RuntimeError("nicht auf 0x76 oder 0x77 gefunden")
    return _sensor.temperature, _sensor.pressure