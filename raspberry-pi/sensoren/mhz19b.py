# MH-Z19B: CO2 über UART (/dev/ttyAMA0, Pin 8 und 10)
# Teil der Sphagnum-Box: läuft auf dem Raspberry Pi 5 (Stand beim Abbau am 25.11.2026)
import serial

BEFEHL_LESEN = bytes([0xFF, 0x01, 0x86, 0, 0, 0, 0, 0, 0x79])

_port = None

def lesen():
    """Gibt die CO2-Konzentration in ppm zurück."""
    global _port
    if _port is None:
        _port = serial.Serial("/dev/ttyAMA0", baudrate=9600, timeout=2)
    _port.reset_input_buffer()
    _port.write(BEFEHL_LESEN)
    antwort = _port.read(9)
    if len(antwort) == 9 and antwort[0] == 0xFF and antwort[1] == 0x86:
        pruefsumme = (0xFF - (sum(antwort[1:8]) % 256) + 1) % 256
        if pruefsumme == antwort[8]:
            return antwort[2] * 256 + antwort[3]
    raise RuntimeError("keine gültige Antwort (TX/RX vertauscht?)")