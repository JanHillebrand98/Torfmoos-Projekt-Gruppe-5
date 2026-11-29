# Gemeinsamer I2C-Bus für BMP280 und BH1750 (Pin 3 SDA, Pin 5 SCL)
# Teil der Sphagnum-Box: läuft auf dem Raspberry Pi 5 (Stand beim Abbau am 25.11.2026)
_bus = None

def holen():
    """Öffnet den I2C-Bus beim ersten Aufruf und gibt ihn zurück."""
    global _bus
    if _bus is None:
        import board
        _bus = board.I2C()
    return _bus