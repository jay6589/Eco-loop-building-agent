# Future improvements

## Production readiness

- Implement an `EnergyPlusSimulationGateway` selected by configuration.
- Persist telemetry, agent decisions, actions, and experiment metadata in SQLite.
- Generate daily reports, comparison CSVs, and reproducible experiment manifests.
- Add API authentication, MCP client allow-lists, role-based control authority, and immutable audit storage.

## Optimisation quality

- Ingest weather/carbon forecasts with source provenance.
- Calibrate comfort thresholds by zone, schedule, clothing, and metabolic assumptions.
- Add actuator rate limits, dead bands, rollback, and anomaly detection.
- Calibrate offline before enabling online control.

## Evaluation

- Compare baseline and controlled runs across weather weeks and occupancy scenarios.
- Track kWh, peak demand, carbon, PMV violations, and control stability.
- Record model/prompt versions and IDF/EPW checksums for every experiment.
