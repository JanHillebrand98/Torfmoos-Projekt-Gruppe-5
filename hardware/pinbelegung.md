# Pin-Belegung

Physische Pin-Nummern, Pin 1 links unten.

## Raspberry Pi 5

| Pin | Funktion | Verbunden mit |
|---|---|---|
| 1 | 3,3 V | DHT22 + |
| 2 | 5 V | Lüfter rot |
| 3 | GPIO2 SDA | Breadboard a5 |
| 4 | 5 V | Breadboard a20 |
| 5 | GPIO3 SCL | Breadboard a4 |
| 6 | GND | DHT22 − |
| 7 | GPIO4 | DHT22 Daten |
| 8 | GPIO14 TXD | Breadboard a23 → MH-Z19B Rx |
| 9 | GND | Breadboard a21 → MH-Z19B GND |
| 10 | GPIO15 RXD | Breadboard a22 → MH-Z19B Tx |
| 11 | GPIO17 | Vernebler gelb |
| 12 | GPIO18 | Lüfter blau |
| 14 | GND | Breadboard a3 |
| 16 | GPIO23 | Relais IN2 |
| 17 | 3,3 V | Breadboard a2 |
| 18 | GPIO24 | frei |
| 20 | GND | Relais GND |
| 25 | GND | Vernebler schwarz |
| 39 | GND | Lüfter schwarz |

## Breadboard

| Reihe | Signal | a | c | d | e |
|---|---|---|---|---|---|
| 2 | 3,3 V | Pin 17 | Brücke → 30 | | BMP280 VCC |
| 3 | GND | Pin 14 | Brücke → 31 | | BMP280 GND |
| 4 | SCL | Pin 5 | Brücke → 32 | | BMP280 SCL |
| 5 | SDA | Pin 3 | Brücke → 33 | | BMP280 SDA |
| 20 | 5 V | Pin 4 | Relais VCC | Vernebler rot | MH-Z19B Vin |
| 21 | GND | Pin 9 | | | MH-Z19B GND |
| 22 | | Pin 10 | | | MH-Z19B Tx |
| 23 | | Pin 8 | | | MH-Z19B Rx |
| 30 | 3,3 V | Grove rot | Brücke | | BH1750 VCC |
| 31 | GND | Grove schwarz | Brücke | | BH1750 GND |
| 32 | SCL | Grove gelb | Brücke | | BH1750 SCL |
| 33 | SDA | Grove weiß | Brücke | | BH1750 SDA |

## Relais

| Anschluss | Verbunden mit |
|---|---|
| VCC | Breadboard c20 |
| GND | Pin 20 |
| IN2 | Pin 16 |
| IN1 | frei (Kanal 1 defekt) |
| COM2 | Netzteil +24 V |
| NO2 | LED-Streifen + |

LED-Streifen − direkt an Netzteil −.