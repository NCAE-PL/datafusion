"""Fetch PVGIS solar irradiation data and store it in the database."""

import json
import logging
from collections import defaultdict

import pandas as pd
import requests
from sqlalchemy.engine import Engine

from datafusion.configs.pvgis_config import PVGISConfig
from datafusion.database.models.pvgis import PVGis
from datafusion.readers.base_reader import Reader

_logger = logging.getLogger(__name__)

COLUMN_MAPPING = {"G(i)": "Gi"}


class PVGISReader(Reader):
    """Fetch PVGIS irradiation data from the online API into the database.

    Downloads hourly irradiation and weather data for the configured
    location, transforms it into the configured table shape, and replaces
    the existing PVGIS records.
    """

    def __init__(
        self,
        config: PVGISConfig,
        engine: Engine,
    ) -> None:
        """Initialize the reader.

        Args:
            config: PVGIS configuration with location, system parameters, and API URL.
            engine: SQLAlchemy engine used to persist the fetched records.
        """
        self.config = config
        self.engine = engine

    def run(self) -> None:
        """Fetch PVGIS data for the configured location and save it to the database.

        Downloads hourly irradiation and weather data from the PVGIS API,
        transforms it into the configured table shape, adds the configured
        location metadata, and replaces the existing PVGIS records.
        """
        _logger.info("Getting meta data")
        self.get_meta_obj(
            table_name=PVGis.__tablename__,
            config=self.config,
            engine=self.engine,
        )
        _logger.info("Reading data from online database")
        data = self._read_data()
        data = self._transform_data(data)
        data = self._add_aditional_columns(data)
        prepared_data = self._set_mapping(data)
        _logger.info("Saving data to database")
        prepared_data.to_sql(
            name="pvgis",
            con=self.engine,
            if_exists="replace",
            index=True,
            index_label="id",
        )
        _logger.info("Commiting changes to database")

    def _set_mapping(self, data: pd.DataFrame) -> pd.DataFrame:
        """Rename PVGIS API columns to the database column names.

        Args:
            data: Raw PVGIS records as a DataFrame.

        Returns:
            DataFrame with columns renamed per COLUMN_MAPPING.
        """
        data = data.rename(columns=COLUMN_MAPPING)
        return data

    def _add_aditional_columns(self, data: pd.DataFrame) -> pd.DataFrame:
        """Add configured location and system columns to the records.

        Args:
            data: PVGIS records as a DataFrame.

        Returns:
            DataFrame with latitude, longitude, peakpower, and loss columns added.
        """
        data["latitude"] = self.config.lat
        data["longitude"] = self.config.lon
        data["peakpower"] = self.config.peakpower
        data["loss"] = self.config.loss
        return data

    def _transform_data(self, data: list) -> pd.DataFrame:
        """Convert raw PVGIS hourly records into a DataFrame.

        Args:
            data: List of hourly record mappings from the PVGIS API.

        Returns:
            DataFrame with one row per hour and parsed timestamps.
        """
        tmp_data = defaultdict(list)
        for dict_ in data:
            for item, value in dict_.items():
                tmp_data[item].append(value)
        df = pd.DataFrame(tmp_data)
        _logger.info(df["time"])
        if "time" in df.columns:
            df["time"] = pd.to_datetime(df["time"], format="%Y%m%d:%H%M", errors="coerce")
        return df

    def _read_data(self) -> list:
        """Download hourly PVGIS records from the configured API endpoint.

        Returns:
            List of hourly record mappings from the API response.
        """
        response = requests.get(self.config.base_url, params=self.config.url_params)
        return json.loads(response.text)["outputs"]["hourly"]
