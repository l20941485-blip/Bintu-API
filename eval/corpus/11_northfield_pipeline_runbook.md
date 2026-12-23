# Northfield Data Pipeline Runbook

The Northfield data pipeline ingests telemetry from 1,200 sensor nodes. Each
node sends a JSON payload every five minutes with a unique device id, a
timestamp, and a reading. The pipeline uses Kafka for transport and a scheduled
job to aggregate readings into a warehouse.

Failure modes include duplicate messages, out-of-order timestamps, and missing
fields. The runbook defines a dead-letter topic for unparseable payloads and a
replay tool that reads from the topic archive.

On-call rotation is weekly. The primary contact for the pipeline is the site
reliability engineer, with escalation to the data platform lead. The current
version of the schema is v3.

## Operating procedures

Before deploying a change, run the schema compatibility check against the
current version. If a consumer cannot handle a new field, deploy the consumer
first. Alerts fire when the dead-letter queue exceeds 50 messages for five
minutes.
