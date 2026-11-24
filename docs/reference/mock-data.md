# Optional: test with mock data

This walkthrough is **outside the ordinary quick start**. Use it only to exercise the application shape without real CEEB or inventory data. It still needs a running, migrated database, and the steps below were not exercised end-to-end during this documentation pass — treat any failure as unverified rather than as a supported path.

## Mock CEEB files

Example CEEB workbooks used by the test suite are checked in:

```text
tests/resources/data_analyzer/ceeb_devices.xlsx
tests/resources/data_analyzer/ceeb_classes.xlsx
```

Additional sample files live under `mock_data/` (for example `mock_urzadzanie.xlsx` and `mock_klasy.xlsx`). Point `ceeb_devices_file_path` and `ceeb_class_file_path` in `configs/data_sources/ceeb.yml` at copies of these files, or select them in the GUI form. They are fixtures, not real registry data.

## Mock inventory result

After a run has paused for inventory, you can generate a filled mock inventory instead of doing the manual check. The generator reads the sampling result from the database for the given TERC and writes a workbook to `input/<terc>/postprocessing/inventory_files/my-mock-inventory.xlsx`:

=== "uv"

    ```bash
    uv run --no-sync src/datafusion/postprocessing/generate_mock_inwentaryzacja.py {terc_number}
    ```

=== "pip"

    ```bash
    source .venv/bin/activate
    python src/datafusion/postprocessing/generate_mock_inwentaryzacja.py {terc_number}
    ```

It requires the pipeline to have reached the inventory stage for that TERC (the building inventory table must exist). Then resume as described in the [full pipeline](../user-guide/pipeline.md) or [GUI workflow](../user-guide/gui.md).

## Limits

Mock inputs prove the mechanics run; they say nothing about real-data quality, remote service behaviour, or the manual inventory process. Go back to [preparation](../user-guide/preparation.md) with real files for an actual run.
