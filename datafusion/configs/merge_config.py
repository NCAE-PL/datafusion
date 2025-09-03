from pathlib import Path
from typing import List, Self

from pydantic import BaseModel, Field, model_validator


class CeebParams(BaseModel):
    """Represents the 'ceeb_params' section of the config."""

    ceeb_merger: List[str] = Field(
        default_factory=lambda: ["Typ_deklaracji", "ulica", "numer_porzadkowy"]
    )
    ceeb_boiler: List[str] = Field(default_factory=list)
    ceeb_summary: List[str] = Field(default_factory=list)
    ceeb_living: List[str] = Field(default_factory=list)
    ceeb_non_living: List[str] = Field(default_factory=list)
    ceeb_diverge: str = "Numer_domu"
    ceeb_important_col: List[str] = Field(default_factory=list)
    ceeb_device_col: str = "Źródło_ciepła"
    ceeb_street_param: str = "Ulica"
    ceeb_number_param: str = "Numer_budynku"
    ceeb_class_col: str = "Klasa_kotła"
    ceeb_declare_col: str = "Typ_deklaracji"
    ceeb_eksp_col: str = "Liczba_eksploatowanych_źródeł_ciepła"
    ceeb_nmb_col: str = "Liczba_zainstalowanych_źródeł_ciepła"
    ceeb_lokal_col: str = "Numer_lokalu"
    ceeb_cwu: str = "C.W.U."
    ceeb_co: str = "C.O."
    ind_var: List[str] = Field(default_factory=list)


class BdotParams(BaseModel):
    """Represents the 'bdot_params' section of the config."""

    bdot_street_col: str = "ulica"
    bdot_number_col: str = "numer_porzadkowy"
    bdot_geom_var: str = "geom_wkt"
    bdot_floors: str = "liczba_kondygnacji"
    bdot_pow_uzytkow: str = "pow_uzytkowa_m2"
    bdot_obrys: str = "pow_obrysu_m2"
    bdot_detail: str = "funkcja_szczegolowa_budynku"
    bdot_heat: str = "heat_connected"
    heat_distance: str = "heat_distance"
    h3_excluded_type: List[str] = Field(default_factory=list)
    bdot_col_output: List[str] = Field(default_factory=list)
    bdot_addr_var: List[str] = Field(default_factory=list)
    bdot_addr_distance: str = "addr_distance"
    bdot_id: str = "id"
    bdot_merge_var: str = "nazwa_funkcji_ogolnej"
    bdot_binary_var: List[str] = Field(default_factory=list)
    bdot_sum_var: List[str] = Field(default_factory=list)
    living_bdot: List[str] = Field(default_factory=list)
    multifamily_bdot: List[str] = Field(default_factory=list)
    non_inventory_build: List[str] = Field(default_factory=list)


class JoiningParams(BaseModel):
    """Represents the 'joining_params' section of the config."""

    var_ceeb: str = "Rodzaj_budynku_A"
    ceeb_single: str = (
        "Budynek jednorodzinny (w tym w zabudowie bliźniaczej i szeregowej)"
    )
    ceeb_multi: str = "Budynek wielorodzinny"
    ceeb_other: str = "Budynek zbiorowego zamieszkania"
    single_order: List[str] = Field(default_factory=list)
    multi_order: List[str] = Field(default_factory=list)
    other_order: List[str] = Field(default_factory=list)
    nonliving_order: List[str] = Field(default_factory=list)


class MergeConfig(BaseModel):
    """
    Configuration class for the final merge runner.

    This class stores configuration parameters needed for merging
    BDOT and CEEB data results from previous processing steps.
    """

    terc: str
    output_path: Path | None = None
    mock_data_path: Path | None = None

    expanded_logs: bool = True
    h3_resolution: int = 7
    coord_system: str = "EPSG:2180"
    h3_name: str = "h3_index"
    string_method: str = "cosine"
    string_max_distance: float = 0.1
    string_param: float = 1.0
    complex_distance: float = 10.0
    trash_treshold: float = 0.25
    gini_in_topsis: bool = False
    gini_lorenz: bool = False
    gini_method: str = "trapz"
    classification_method: str = "topsis"
    avg_flat: float = 68.3
    gus_multiplicator: int = 1
    heat_threshold: float = 0.5
    heat_development: str = "h3"

    ceeb_params: CeebParams = Field(default_factory=CeebParams)
    bdot_params: BdotParams = Field(default_factory=BdotParams)
    joining_params: JoiningParams = Field(default_factory=JoiningParams)

    @model_validator(mode="after")
    def validate_model(self) -> Self:
        """Validate Params values according to rules in yml_validation.R.

        Raises ValueError with collected messages when validations fail.
        """
        errors: list[str] = []

        # h3_resolution must be an integer strictly between 5 and 10 (6..9)
        if not isinstance(self.h3_resolution, int) or not (5 < self.h3_resolution < 10):
            errors.append("h3_resolution must be integer between 6 and 9")

        # gini flags must be boolean
        if not isinstance(self.gini_in_topsis, bool):
            errors.append("gini_in_topsis must be a boolean")
        if not isinstance(self.gini_lorenz, bool):
            errors.append("gini_lorenz must be a boolean")

        # gini_method must be one of allowed
        if self.gini_method not in {"trapz", "aprox"}:
            errors.append("gini_method must be 'trapz' or 'aprox'")

        # classification_method allowed values
        if self.classification_method not in {
            "average",
            "volatility",
            "distance",
            "topsis",
        }:
            errors.append(
                "classification_method must be one of: average, volatility, distance, topsis"
            )
        # heat_development allowed values
        if self.heat_development not in {"h3", "none", "distance"}:
            errors.append("heat_development must be one of: 'h3', 'none', 'distance'")

        # numeric bounds
        if not (self.complex_distance > 1):
            errors.append("complex_distance must be a number greater than 1")
        if not (0 < self.string_max_distance < 1):
            errors.append("string_max_distance must be a number between 0 and 1")

        # string method allowed values (follow R list)
        allowed_string_methods = {
            "sa",
            "lv",
            "dl",
            "hamming",
            "lcs",
            "qgram",
            "cosine",
            "jaccard",
            "jw",
            "sounde",
        }
        if self.string_method not in allowed_string_methods:
            errors.append(
                "string_method must be one of: sa, lv, dl, hamming, lcs, qgram, cosine, jaccard, jw, sounde"
            )

        # special-case: if using 'jw' method, require smaller max distance (<= 0.25)
        if self.string_method == "jw" and not (0 < self.string_max_distance <= 0.25):
            errors.append(
                "for 'jw' string_method, string_max_distance must be > 0 and <= 0.25"
            )

        if errors:
            raise ValueError("; ".join(errors))

        if self.output_path and not self.output_path.exists():
            self.output_path.mkdir(parents=True, exist_ok=True)
        if self.mock_data_path and not self.mock_data_path.exists():
            self.mock_data_path.mkdir(parents=True, exist_ok=True)
        return self
