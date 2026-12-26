#!/bin/bash
# Richtet n8n im Docker des Ubuntu (WSL) ein (25.12.2026). Vorhandene Daten bleiben unberührt.
# Aufruf: bash einrichten-docker.sh <Ordner mit Abläufen (*.json)>
set -e
V=2.48.7   # muss zu N8N_VERSION in n8n_hub.py passen
B=/opt/watson-n8n; D=$B/daten/.n8n
docker pull -q n8nio/n8n:$V
docker pull -q n8nio/runners:$V
NEU=0; [ -f $D/database.sqlite ] || NEU=1
mkdir -p $D
[ -s $B/runner_token ] || (umask 077; head -c 32 /dev/urandom | od -An -tx1 | tr -d ' \n' > $B/runner_token)
chown -R 1000:1000 $D; chmod 700 $B $D
if [ $NEU = 1 ] && [ -n "$1" ]; then
  mkdir -p $D/ein; cp "$1"/*.json $D/ein/; chown -R 1000:1000 $D/ein
  K="docker run --rm --network none -v $D:/home/node/.n8n n8nio/n8n:$V"
  $K import:workflow --separate --input=/home/node/.n8n/ein
  $K publish:workflow --id=WatsonTest0000001
  rm -rf $D/ein
fi
touch $B/docker
echo N8N_OK
