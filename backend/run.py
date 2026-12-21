import os
from app import create_app, db
from flask_migrate import Migrate

app = create_app()
migrate = Migrate(app, db)

# IoT ingestion is OPTIONAL and must never start implicitly:
# importing this module happens in every Gunicorn worker and in Flask CLI
# commands (e.g. `flask db upgrade`), so an unconditional listener here would
# spawn duplicate subscribers per worker. Set MQTT_ENABLED=1 to opt in, or run
# the dedicated worker:  python mqtt_worker.py
if os.environ.get('MQTT_ENABLED') == '1':
    from app.services.mqtt_service import start_mqtt_listener
    start_mqtt_listener(app)


if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5001))
    debug = os.environ.get('FLASK_DEBUG') == '1' or os.environ.get('FLASK_ENV') == 'development'
    app.run(debug=debug, port=port)
