from airflow.operators.python import PythonOperator
from osgeo import gdal

from airflow import DAG


def hello() -> None:
    print("HELLO WORLD")
    gdal.AllRegister()
    drv_count = gdal.GetDriverCount()
    print(drv_count)
    for idx in range(10):
        driver = gdal.GetDriver(idx)
        print("%10s: %s" % (driver.ShortName, driver.LongName))


with DAG(dag_id="Hello_DAG") as dag:
    task = PythonOperator(task_id="hello_world", python_callable=hello)

task
