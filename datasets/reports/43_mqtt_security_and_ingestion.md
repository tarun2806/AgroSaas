# Report 43 — MQTT Security & Ingestion

Date: 2026-12-17 · Status: COMPLETE (device-auth model implemented)

## Topic & payload contract

- Subscribe filter: `agro/sensors/#`; device_id parsed from topic tail
  (`agro/sensors/<device_id>`). Anything else → rejected.
- Payload: JSON ≤ **16 KB**, object with `token`, optional `message_id`,
  `timestamp` (ISO-8601), and any of six measurements.

## Authentication & authorization

- **Device identity = topic `device_id`** → looked up in `sensors` table.
- **Token** = per-device secret returned once at registration; verified with
  `check_password_hash` against stored pbkdf2 hash. Bad/missing → rejected.
- **Farm association comes from the Sensor row, never the payload** — the
  previous "trust client-supplied farm_id" hole is closed; a payload
  `farm_id` field is ignored entirely.
- Sensor must be `status='active'`; on every accepted reading
  `last_seen_at` is updated (drives online/offline in the API/UI).

## Validation & integrity

- All six measurement fields numeric + range-checked (same RANGES as REST).
- `timestamp`: must be ISO-8601, not >5 min in future, not >30 days old;
  naive-UTC normalized. Missing → server `timestamp` used.
- **Dedupe:** `message_id` UNIQUE column; IntegrityError →
  `{"status":"duplicate"}` (verified — caught a real stale-ID collision
  during testing).
- ≥1 valid measurement required; non-object/invalid JSON/oversize → rejected.
- Anomaly thresholds (moisture <15 / >85) log warnings, unchanged behaviour.
- All rejections logged with reason; persistence errors logged + rollback.

## Honest residual risks

- **Broker transport is plaintext** (`MQTT_BROKER` default localhost:1883,
  no TLS, no broker ACLs). Acceptable only on a trusted LAN. For remote
  devices: terminate TLS at the broker + per-device ACLs, or front MQTT with
  an authenticated gateway. Documented, not silently assumed safe.
- Token compare happens after device lookup — unknown device_ids are logged;
  rate-limiting broker-side is the broker's job (recommend Mosquitto
  `max_queued_messages`/ACLs for production).
- `handle_message` requires an app context (provided by `on_message`);
  unit-tested directly under `app.test_client`'s app.
