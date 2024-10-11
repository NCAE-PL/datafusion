from dataclasses import dataclass
from enum import StrEnum
from typing import Set, Type

import pandas as pd

DataFramesColumnsType = Type[str | int | float | bool]


class CEEBValidatorException(Exception):
    pass


class CEEBColumns(StrEnum):
    GMINA = "Gmina"
    STREET = "Ulica"
    BUILDING_NR = "Numer budynku"
    HEAT_SOURCE = "Źródło ciepła"
    TOWN = "Miejscowość"
    USABLE_HEAT_SOURCE_QUANTITY = "Liczba eksploatowanych źródeł ciepła"
    HEAT_SOURCE_SINCE_1072021 = "Źródło ciepła po  1.07.2021"
    DECLARATION_STATUS = "Status deklaracji"
    INSTALLED_HEAT_SOURCE_QUANTITY = "Liczba zainstalowanych źródeł ciepła"
    DECLARATION_TYPE = "Typ deklaracji"
    DECLARATION_SUBMITTED_BY_OFFICIAL = "Deklaracja złożona przez Urzędnika"
    APPLICABLE_TO_ALL_UNITS = "Dotyczy wszystkich lokali"
    HOT_WATER = "C.W.U."
    HEATING = "C.O."
    BUILDING_TYPE_A = "Rodzaj budynku A"
    GARAGE = "Garaż"
    BAKERY_GASTRONOMY = "Piekarnia/gastronomia"
    COMMERCIAL_SERVICE = "Handlowo-usługowy"
    BOILER_ROOM = "Kotłownia"
    TECHNOLOGICAL_FUNCTION = "Funkcja technologiczna"
    SCHOOL = "Szkoła"
    FARM = "Gospodarstwo rolne"
    HOSPITAL = "Szpital"
    INDUSTRIAL = "Przemysłowy"
    MUSEUM_LIBRARY = "Muzeum/biblioteka"
    HISTORIC_BUILDING = "Zabytek"
    SILO_WAREHOUSE = "Silos/magazyn"
    OFFICE = "Biuro"
    STATION_TERMINAL = "Dworzec/terminal"
    SPORTS_FACILITY = "Obiekt kultury fizycznej"
    OTHER_BUILDINGS = "Pozostałe budynki"
    RELIGIOUS_OBJECT = "Obiekt kultu religijnego"
    CULTURAL_OBJECT = "Obiekt kulturalny"


@dataclass
class CEEBStructure:
    column_name: CEEBColumns
    column_types: Set[DataFramesColumnsType]


def get_valid_structure() -> list[CEEBStructure]:
    return [
        CEEBStructure(
            column_name=CEEBColumns.GMINA,
            column_types={str},
        ),
        CEEBStructure(
            column_name=CEEBColumns.STREET,
            column_types={str},
        ),
        CEEBStructure(
            column_name=CEEBColumns.BUILDING_NR,
            column_types={str, int},
        ),
        CEEBStructure(
            column_name=CEEBColumns.HEAT_SOURCE,
            column_types={str},
        ),
        CEEBStructure(
            column_name=CEEBColumns.TOWN,
            column_types={str},
        ),
        CEEBStructure(
            column_name=CEEBColumns.USABLE_HEAT_SOURCE_QUANTITY,
            column_types={int, float},
        ),
        CEEBStructure(
            column_name=CEEBColumns.HEAT_SOURCE_SINCE_1072021,
            column_types={bool},
        ),
        CEEBStructure(
            column_name=CEEBColumns.DECLARATION_STATUS,
            column_types={str},
        ),
        CEEBStructure(
            column_name=CEEBColumns.INSTALLED_HEAT_SOURCE_QUANTITY,
            column_types={float, int},
        ),
        CEEBStructure(
            column_name=CEEBColumns.DECLARATION_TYPE,
            column_types={str},
        ),
        CEEBStructure(
            column_name=CEEBColumns.DECLARATION_SUBMITTED_BY_OFFICIAL,
            column_types={bool},
        ),
        CEEBStructure(
            column_name=CEEBColumns.APPLICABLE_TO_ALL_UNITS,
            column_types={bool},
        ),
        CEEBStructure(
            column_name=CEEBColumns.HOT_WATER,
            column_types={bool},
        ),
        CEEBStructure(
            column_name=CEEBColumns.HEATING,
            column_types={bool},
        ),
        CEEBStructure(
            column_name=CEEBColumns.BUILDING_TYPE_A,
            column_types={str},
        ),
        CEEBStructure(
            column_name=CEEBColumns.GARAGE,
            column_types={bool},
        ),
        CEEBStructure(
            column_name=CEEBColumns.BAKERY_GASTRONOMY,
            column_types={bool},
        ),
        CEEBStructure(
            column_name=CEEBColumns.COMMERCIAL_SERVICE,
            column_types={bool},
        ),
        CEEBStructure(
            column_name=CEEBColumns.BOILER_ROOM,
            column_types={bool},
        ),
        CEEBStructure(
            column_name=CEEBColumns.TECHNOLOGICAL_FUNCTION,
            column_types={bool},
        ),
        CEEBStructure(
            column_name=CEEBColumns.SCHOOL,
            column_types={bool},
        ),
        CEEBStructure(
            column_name=CEEBColumns.FARM,
            column_types={bool},
        ),
        CEEBStructure(
            column_name=CEEBColumns.HOSPITAL,
            column_types={bool},
        ),
        CEEBStructure(
            column_name=CEEBColumns.INDUSTRIAL,
            column_types={bool},
        ),
        CEEBStructure(
            column_name=CEEBColumns.MUSEUM_LIBRARY,
            column_types={bool},
        ),
        CEEBStructure(
            column_name=CEEBColumns.HISTORIC_BUILDING,
            column_types={bool},
        ),
        CEEBStructure(
            column_name=CEEBColumns.SILO_WAREHOUSE,
            column_types={bool},
        ),
        CEEBStructure(
            column_name=CEEBColumns.OFFICE,
            column_types={bool},
        ),
        CEEBStructure(
            column_name=CEEBColumns.STATION_TERMINAL,
            column_types={bool},
        ),
        CEEBStructure(
            column_name=CEEBColumns.SPORTS_FACILITY,
            column_types={bool},
        ),
        CEEBStructure(
            column_name=CEEBColumns.OTHER_BUILDINGS,
            column_types={bool},
        ),
        CEEBStructure(
            column_name=CEEBColumns.RELIGIOUS_OBJECT,
            column_types={bool},
        ),
        CEEBStructure(
            column_name=CEEBColumns.CULTURAL_OBJECT,
            column_types={bool},
        ),
    ]


class CEEBValidator:
    def __init__(
        self, columns_dict: dict[str, str], valid_structure: list[CEEBStructure]
    ):
        self.dataframe_structure = self._translate_pandas_type_to_python_type(
            columns_dict
        )
        self.valid_structure = valid_structure

    def validate(self, data: pd.DataFrame):
        diff = set([x.column_name for x in self.valid_structure]).symmetric_difference(
            set(data.columns)
        )
        if diff:
            raise CEEBValidatorException(
                f"Structure of passed CEEB data does not match "
                f"with expected structure. Column difference: {diff}"
            )
        self._check_dataframe_structure()

    def _check_dataframe_structure(
        self,
    ) -> None:
        for valid_col in self.valid_structure:
            if valid_col.column_name not in self.dataframe_structure.keys():
                raise CEEBValidatorException(
                    f"No column: {valid_col.column_name} found in input dataset."
                )

            data_type = self.dataframe_structure.get(valid_col.column_name)
            if data_type not in valid_col.column_types:
                raise CEEBValidatorException(
                    f"Data type in column {valid_col.column_name} "
                    f"is: {data_type}, but {valid_col.column_types} is expected."
                )

    @staticmethod
    def _translate_pandas_type_to_python_type(
        dataframe_structure: dict[str, str]
    ) -> dict[str, DataFramesColumnsType]:
        translated_structure: dict[str, DataFramesColumnsType] = dict()
        for column_name, pandas_type_name in dataframe_structure.items():
            match pandas_type_name:
                case "int64":
                    translated_structure[column_name] = int
                case "float64":
                    translated_structure[column_name] = float
                case "object":
                    translated_structure[column_name] = str
                case "bool":
                    translated_structure[column_name] = bool
                case _:
                    raise CEEBValidatorException(
                        f"CEEB dataset column type error. "
                        f"Column: {column_name} type: {pandas_type_name} "
                        f"cannot be translated into python type"
                    )
        return translated_structure
