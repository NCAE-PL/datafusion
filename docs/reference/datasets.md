# Datasets

All dataset settings below are included by `configs/config.yml`; global TERC injection and `!include` are explained in [Configuration](configuration.md). Commands and processing order are in [Runner commands](runners.md). Imports require a migrated database, appropriate input files and network access where applicable. Check the actual configuration and service availability before running them. For why each stage processes data the way it does, see [Design rationale](design-rationale.md).

## BDOT

[BDOT10k](https://www.geoportal.gov.pl/pl/dane/baza-danych-obiektow-topograficznech-bdot10k/) provides the building layer imported by `bdot`. Configure `configs/data_sources/bdot.yml`: `layer_name`, `tmp_table_name` and `geom_col_name` identify the source layer and temporary import. The default layer is `OT_BUBD_A`; the URL can be overridden, otherwise it is derived from the first four TERC digits. The downloaded ZIP must contain exactly one matching layer. OGR loads it into a temporary table, then the reader appends mapped building records and import metadata to the database. GDAL/OGR and network access are required.

## Borders

Administrative boundaries from the [state register of boundaries (PRG)](https://www.geoportal.gov.pl/pl/dane/panstwowy-rejestr-granic-prg/) are imported by `borders`. Configure `configs/data_sources/borders.yml`: the WFS service URL, `layer_name` (checked-in default `A05_Granice_jednostek_ewidencyjnych`), `tmp_table_name`, WFS version and timeout. Imported boundaries are stored in PostgreSQL for later processing. The configured WFS service must be reachable.

## CEEB

[CEEB](https://www.gunb.gov.pl/podmenu/1713) device and class files describe heating equipment and classes. In `configs/data_sources/ceeb.yml`, set `ceeb_devices_file_path` and `ceeb_class_file_path` to the supplied files. CSV, XLSX and XLS are accepted; the reader also validates expected columns and normalizes some values. `ceeb` replaces the corresponding database tables on each load, so preserve existing data when needed. The GUI accepts these paths as in-memory overrides; see the [GUI workflow](../user-guide/gui.md).

## KIUT

KIUT utility-network information is imported from configured WMS imagery; see also the national [utility network dataset (GESUT)](https://www.geoportal.gov.pl/pl/dane/uzbrojenie-terenu-gesut/). `configs/data_sources/kiut.yml` selects layers, a TERC XML path, WMS settings, polygonization method and image slicing. The supplied configuration selects gas and district-heating layers. Map images are analyzed and converted into database map and tile records; results depend on service availability, layer selection and polygonization settings. Review the configured WMS URL, image size and thresholds for the area being processed.

## PRG addresses

`prg` imports address points using the `address` configuration in `configs/data_sources/address.yml`. The supplied configuration uses the Krajowa Integracja Numeracji Adresowej WFS endpoint and an address-point layer. Set the service URL, layer, temporary table and geometry-column names to match the service; WFS version, timeout, SRID and page size are also configurable. The TERYT prefix defaults to the first two digits of TERC. Imported address points are stored in PostgreSQL for later processing. The configured service must be reachable.

## PVGIS

PVGIS provides solar time-series data. Configure `configs/data_sources/pvgis.yml` with latitude, longitude, `peakpower`, `loss` and, as appropriate, the year range and other PV system parameters. `pvgis` requests the configured PVGIS API and replaces the database PVGIS table with hourly results. `pvgis_merger` is a separate step that combines solar and address data; its report uses the configured `output_path`. A successful run requires access to the remote API and valid service parameters.

PVGIS and PVGIS merger are standalone workflows: the full pipeline (`run`) does not include them. See [Runner commands](runners.md) for ordering. Remote imports and private datasets were not exercised for these guides.
