# Hermes für die Code-Werkstatt (25.12.2026): offizielle Kiste + pytest, damit er Tests laufen lassen kann
FROM python:3.12-slim AS w
RUN pip install -q --target /t pytest
RUN mkdir /z && cd /t && cp -r py.py pytest _pytest iniconfig pluggy pytest-*.dist-info iniconfig-*.dist-info pluggy-*.dist-info /z/
FROM nousresearch/hermes-agent:v1.1.1
COPY --from=w /z/ /opt/hermes/.venv/lib/python3.14/site-packages/
