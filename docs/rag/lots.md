# Public parking lot knowledge

Parking lot names, addresses, opening hours, capacity, tariffs, tariff notes, status, and source observation times are ingested from the Tel Aviv GIS provider. The database is the retrieval source after ingestion.

Tariff fields may contain operator prose rather than a comparable numeric hourly rate. Preserve that wording and do not infer a price from arbitrary numbers in the text.

Availability meanings are normalized as follows:

- `AVAILABLE` means the provider reported available parking.
- `LIMITED` means the provider reported limited parking.
- `FULL` means the provider reported full capacity.
- `CLOSED` means the provider reported the lot closed.
- `UNKNOWN` means the provider supplied no occupancy meaning or supplied an operational status such as active.

Forecasts are learned from real occupancy snapshots grouped by lot, local weekday, and local hour. A forecast is identified as a forecast and never presented as a live reading.
