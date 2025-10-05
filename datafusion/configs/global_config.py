from pydantic import BaseModel


class GlobalConfig(BaseModel):
    """
    Global configuration containing shared settings across all modules.

    Attributes:
        terc (str): TERC (Territorial Electronic Register of Territorial Units)
                   number - identification code of territorial unit in Poland
    """

    terc: str
