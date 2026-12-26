#!/bin/bash
# Richtet Hermes für die Code-Werkstatt im Docker des Ubuntu (WSL) ein. Der Name muss zu IMAGE in hermes_werkstatt.py passen.
set -e
docker pull -q python:3.12-slim
docker pull -q nousresearch/hermes-agent:v1.1.1
D=$(mktemp -d); cp "$(dirname "$0")/Dockerfile" "$D/"; docker build -q -t watson-hermes:1.1.1 "$D"; rm -r "$D"
# "isolated": auch der Laptop selbst ist aus diesem Netz nicht erreichbar
docker network inspect werkstatt-innen >/dev/null 2>&1 || docker network create --internal -o com.docker.network.bridge.gateway_mode_ipv4=isolated werkstatt-innen
echo HERMES_OK
