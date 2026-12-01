# Registries

JSON registries are stored in `bintu_api/control/data/` and are validated when
loaded through `bintu_api.control.registry`. Tool aliases describe metadata
relationships only. The `ingest` entry records planned URL, document, and batch
capabilities; document and batch ingestion are not implemented here.

Policy role entries currently contain no permission assignments. This registry
defines names and validates assignments if they are added later.
