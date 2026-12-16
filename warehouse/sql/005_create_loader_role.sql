CREATE ROLE commerce_loader WITH LOGIN;

GRANT CONNECT ON DATABASE commerce_warehouse
TO commerce_loader;

GRANT USAGE ON SCHEMA bronze, metadata
TO commerce_loader;

GRANT INSERT ON ALL TABLES IN SCHEMA bronze
TO commerce_loader;

GRANT SELECT, INSERT ON metadata.loaded_manifests
TO commerce_loader;