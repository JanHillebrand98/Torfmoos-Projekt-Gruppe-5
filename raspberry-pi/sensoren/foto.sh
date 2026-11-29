#!/bin/bash
# Macht ein Foto der Mooskoepfchen mit festen Einstellungen, damit alle Fotos vergleichbar sind
# Teil der Sphagnum-Box: läuft auf dem Raspberry Pi 5 (Stand beim Abbau am 25.11.2026)
mkdir -p /home/admin/fotos
rpicam-still -n \
  --width 2592 --height 1944 \
  --awb incandescent \
  --rotation 180 \
  -o /home/admin/fotos/$(date +%F_%H-%M).jpg
