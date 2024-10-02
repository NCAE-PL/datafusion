TEST_DATABASE_CONFIG: dict[str, str] = {
    "POSTGRES_HOST_ADDRESS": "localhost",
    "POSTGRES_DB": "test_postgres",
    "POSTGRES_USER": "test_postgres",
    "POSTGRES_PASSWORD": "test_postgres",
    "POSTGRES_PORT": "7777",
}


BDOT_CONFIG: dict[str, str] = {
    "nr_powiatu": "18",
    "nr_wojewodztwa": "1863",
    "layer_name": "OT_BUBD_A",
    "tmp_table_name": "bdot",
    "tmp_table_schema": "tmp",
    "geom_col_name": "geometria",
}
