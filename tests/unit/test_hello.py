def test_hello():
    print("HELLO WORLD")
    assert True


def test_hello2():
    from osgeo import gdal

    assert gdal.__version__ == "3.6.2"
