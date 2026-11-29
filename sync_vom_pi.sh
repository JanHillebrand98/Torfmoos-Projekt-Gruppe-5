#!/bin/bash
# Holt Skripte, Einstellungen, Fotos und die nächtlich exportierten Messdaten vom Raspberry Pi ins Repo
# Aufruf aus dem Repo-Ordner: ./sync_vom_pi.sh  (oder: PI=admin@<IP-Adresse> ./sync_vom_pi.sh)
# Adresse des Pi: im LAN admin.local, an der DHBW z. B. admin@<IP-Adresse>
PI="${PI:-admin@admin.local}"
mkdir -p raspberry-pi/sensoren raspberry-pi/config daten/roh/fotos

echo "1/3 Skripte und Einstellungen holen ..."
scp "$PI:~/sensoren/*.py" "$PI:~/sensoren/*.sh" raspberry-pi/sensoren/
scp "$PI:/etc/systemd/system/sensoren.service" "$PI:/etc/systemd/system/steuerung.service" "$PI:/etc/systemd/system/bewaesserung.service" "$PI:/etc/prometheus/prometheus.yml" raspberry-pi/config/
ssh "$PI" "crontab -l 2>/dev/null" > raspberry-pi/config/crontab.txt
ssh "$PI" "~/sensoren/venv/bin/pip freeze --local" > raspberry-pi/requirements.txt

echo "2/3 Fotos und Messdaten holen ..."
rsync -a "$PI:~/fotos/" daten/roh/fotos/
rsync -a "$PI:~/daten/roh/" daten/roh/

echo "3/3 Fertig. Jetzt mit 'git status' prüfen und selbst hochladen."
