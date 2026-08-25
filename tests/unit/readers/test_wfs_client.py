from typing import cast

import pytest
from sqlalchemy.engine import Engine

from datafusion.configs.address_config import AddressConfig
from datafusion.readers.address_reader.wfs_client import AddressWfsClient


@pytest.fixture
def wfs_client() -> AddressWfsClient:
    config = AddressConfig(
        terc="0207011",
        url="https://example.test/wfs",
        layer_name="ms:prg-adresy",
        tmp_table_name="tmp_address_point_test",
    )
    return AddressWfsClient(config, db_engine=cast(Engine, object()))


def test_validate_wfs_response_accepts_features(wfs_client: AddressWfsClient) -> None:
    response = b"""
        <wfs:FeatureCollection xmlns:wfs="http://www.opengis.net/wfs/2.0"
            numberReturned="1">
            <wfs:member><ms:prg-adresy xmlns:ms="http://mapserver.gis.umn.edu/mapserver" /></wfs:member>
        </wfs:FeatureCollection>
    """

    wfs_client._validate_wfs_response(response)


def test_validate_wfs_response_rejects_empty_feature_collection(wfs_client: AddressWfsClient) -> None:
    response = b"""
        <wfs:FeatureCollection xmlns:wfs="http://www.opengis.net/wfs/2.0"
            numberMatched="0" numberReturned="0" />
    """

    with pytest.raises(ValueError, match="contains no address features for TERC 0207011"):
        wfs_client._validate_wfs_response(response)
