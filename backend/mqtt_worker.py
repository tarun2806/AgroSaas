"""Optional standalone MQTT ingestion worker.

Run separately from the web app so that web workers never start duplicate
listeners:

    cd backend && python mqtt_worker.py

Requires MQTT_ENABLED=1 (or just run this script — it sets the flag itself),
MQTT_BROKER/MQTT_PORT env vars, and DATABASE_URL. Core app functionality does
not depend on this process; if the broker is unreachable the worker retries
with backoff and the web app is unaffected.
"""
import os
import sys

os.environ.setdefault('MQTT_ENABLED', '1')

from app import create_app
from app.services.mqtt_service import start_mqtt_listener

app = create_app()
start_mqtt_listener(app)

if __name__ == '__main__':
    # block forever; paho loop runs in a background thread
    try:
        while True:
            import time
            time.sleep(3600)
    except KeyboardInterrupt:
        sys.exit(0)
