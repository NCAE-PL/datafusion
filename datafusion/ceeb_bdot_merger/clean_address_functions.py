from __future__ import annotations

import logging
import re
import string
from typing import Dict, Iterable, List, Tuple

import numpy as np
import pandas as pd

from datafusion.configs.merge_config import BdotParams, CeebParams

_logger = logging.getLogger(__name__)


# -----------------------------
# Module-level regex constants
# -----------------------------
# Centralized patterns to ensure consistency and easier maintenance.
PAT_STREET_ABBREVIATIONS = r"^ul\.|^pl\.|^os\.|^ulica"
PAT_LEADING_WHITESPACE = r"^\s"
PAT_STREET_ENDS_WITH_NUMBER = r"^\w.*\d+$"
PAT_TRAILING_NUMBER_BLOCK = r"\s+\d+.*$"
PAT_OFICINA_BLOCK = r"oficyna.*"
PAT_PAREN_CONTENT = r"\(.*"
PAT_NO_NUMBER = r"\d"
PAT_ROD_DZIALKA = r"dzialka|dz|działka|rod|altanka|altana|garaż|R\.O\.D|-$"
PAT_REDUNDANT_INFO = r"lokal.*|\s*-*\s*front.*|lok.*|bud.*|paw.*|pawilon.*"
PAT_TOO_MANY_LETTERS = r"[a-zA-Z]{3,}"
PAT_SINGLE_DASH_RANGE = r"^[^-]*-[^-]*$"
PAT_SLASH_IN_NUMBER = r"/"
PAT_SLASH_SUFFIX_CAPTURE = r"/(.+)$"
PAT_SLASH_AND_AFTER = r"/.+$"
PAT_STRIP_ALL_SPACES = " "  # used with regex=False replaces
PAT_PUNCT_TO_REMOVE = r" |_|--|'|^-$|^,|\s"


def remove_street_abbreviations(data: pd.DataFrame, street_column: str) -> pd.DataFrame:
    """Remove abbreviations like ul., pl., os., ulica from street names.

    Parameters
    ----------
    data : pd.DataFrame
        DataFrame which contains address information.
    street_column : str
        Column name that points to the street name.

    Returns
    -------
    pd.DataFrame
        DataFrame with abbreviations removed from street names.

    Details
    -------
    Removed abbreviations: ul., pl., os. and ulica.
    """
    df = data.copy()
    if street_column in df.columns:
        # Remove abbreviations
        df[street_column] = df[street_column].str.replace(
            PAT_STREET_ABBREVIATIONS, "", case=False, regex=True
        )
        # Remove leading whitespace
        df[street_column] = df[street_column].str.replace(
            PAT_LEADING_WHITESPACE, "", regex=True
        )
    return df


def address_flag_list(
    data: pd.DataFrame, street_name: str, house_number_column: str
) -> Dict[str, List[str]]:
    """Create list divided into three vectors: streets with numbers, address number with dash and slasher.

    Parameters
    ----------
    data : pd.DataFrame
        DataFrame which contains address information.
    street_name : str
        Column name that points to the street name.
    house_number_column : str
        Column name that points to the number in address.

    Returns
    -------
    Dict[str, List[str]]
        List of three vectors containing:
        - street_with_number: streets with numbers in their names
        - numer_with_dash: address numbers containing dash
        - slasher_numer: address numbers containing slasher

    Details
    -------
    In cleaning procedure is needed information when street's name or address number,
    which contain unusual symbols are in fact correct.
    """
    ulice = data[street_name].unique()
    street_with_number = [s for s in ulice if re.search(r"\d", str(s))]

    addr_numb = data[house_number_column].unique()
    numer_with_dash = [n for n in addr_numb if "-" in str(n)]
    slasher_numer = [n for n in addr_numb if "/" in str(n)]

    return {
        "street_with_number": street_with_number,
        "numer_with_dash": numer_with_dash,
        "slasher_numer": slasher_numer,
    }


def clean_street_name(
    data: pd.DataFrame,
    street_column: str,
    house_number_column: str,
    bdot_var: Iterable[str],
    log_file: bool = False,
) -> pd.DataFrame:
    """Clean street name from slasher pattern.

    Parameters
    ----------
    data : pd.DataFrame
        DataFrame which contain address information, which need cleaning.
    street_column : str
        Column name that points to the street name.
    house_number_column : str
        Column name that points to the number in address.
    bdot_var : Iterable[str]
        Vector which contain street's with number in its name.
    log_file : bool, optional
        Should be printed in logs more information. Default is False.

    Returns
    -------
    pd.DataFrame
        Cleaned DataFrame.

    Details
    -------
    Check if street's name, which contain numbers in data is not in bdot_var. If is, than
    do nothing. If isn't than number is moved to numer_var column if there is no value.
    Only numbers in the end of string are examined. Also it need be to be sequence of
    numbers - in the end of string must be numbers.
    """
    df = data.copy()
    # Remove abbreviations like ul., pl., os., ulica from street names
    df = remove_street_abbreviations(df, street_column)

    if log_file:
        _logger.info("Starting clean_street_name")

    bdot_var_lower = [str(x).lower() for x in bdot_var]

    # Identify streets that end with numbers but are not known 'street-with-number' names
    mask_street_ends_with_number = df[street_column].str.match(
        PAT_STREET_ENDS_WITH_NUMBER, na=False
    )
    mask_not_in_bdot = ~df[street_column].str.lower().isin(bdot_var_lower)
    mask = mask_street_ends_with_number & mask_not_in_bdot

    # Extract trailing number-like block and move it to house_number_column if empty
    suffix = df[street_column].str.extract(f"({PAT_TRAILING_NUMBER_BLOCK})")[0]
    cond_move = mask & df[house_number_column].isna() & suffix.notna()

    # Assign extracted numbers and trim street values
    df.loc[cond_move, house_number_column] = suffix[cond_move].str.strip()
    df.loc[mask, street_column] = df.loc[mask, street_column].str.replace(
        PAT_TRAILING_NUMBER_BLOCK, "", regex=True
    )

    if log_file:
        _logger.info(
            f"Moved trailing number blocks to {house_number_column} and trimmed street name for {mask.sum()} rows"
        )

    return df


def oficyna_remover(
    data: pd.DataFrame, house_number_column: str, deklaracja: str
) -> pd.DataFrame:
    """Remove oficyna string from address number and change type of declaration.

    Parameters
    ----------
    data : pd.DataFrame
        DataFrame which contain address information, which need cleaning.
    house_number_column : str
        Column name that points to the number in address.
    deklaracja : str
        Column name that points to the declaration type.

    Returns
    -------
    pd.DataFrame
        DataFrame with oficyna removed and declaration type updated.

    Details
    -------
    Oficyna usually is special part of residential building intended for commercial
    activities, thus it should be B type of declaration.
    """
    df = data.copy()

    # Change declaration type to "B" for oficyna cases
    oficyna_mask = df[house_number_column].str.contains("oficyna", case=False, na=False)
    df.loc[oficyna_mask, deklaracja] = "B"

    # Remove oficyna and everything after it
    df[house_number_column] = (
        df[house_number_column]
        .str.replace(PAT_OFICINA_BLOCK, "", case=False, regex=True)
        .str.strip()
    )

    return df


def dzialka_remover(
    data: pd.DataFrame, house_number_column: str, log_file: bool = False
) -> pd.DataFrame:
    """Remove records related to ROD/działka.

    Parameters
    ----------
    data : pd.DataFrame
        DataFrame which contain address information, which need cleaning.
    house_number_column : str
        Column name that points to the number in address.
    log_file : bool, optional
        Should be printed in logs more information. Default is False.

    Returns
    -------
    pd.DataFrame
        DataFrame with ROD/działka related records removed.

    Details
    -------
    Those observations are removed due mostly to problematic merging with building data.
    """
    df = data.copy()

    if log_file:
        _logger.info("Starting dzialka_remover")

    # Pattern to match działka/ROD related entries
    to_remove = df[house_number_column].str.contains(
        PAT_ROD_DZIALKA, case=False, na=False
    )

    df = df[~to_remove].reset_index(drop=True)

    if log_file:
        _logger.info(
            f"Number of removed records, which contains expressions related to działka: {to_remove.sum()}"
        )

    return df


def paranthesis_remover(data: pd.DataFrame, house_number_column: str) -> pd.DataFrame:
    """Remove parentheses and their contents.

    Parameters
    ----------
    data : pd.DataFrame
        DataFrame which contain address information, which need cleaning.
    house_number_column : str
        Column name that points to the number in address.

    Returns
    -------
    pd.DataFrame
        DataFrame with parentheses and their contents removed.
    """
    df = data.copy()
    df[house_number_column] = (
        df[house_number_column]
        .str.replace(PAT_PAREN_CONTENT, "", regex=True)
        .str.strip()
    )
    return df


def filter_records_with_number(
    data: pd.DataFrame, house_number_column: str, log_file: bool = False
) -> pd.DataFrame:
    """Remove records which don't have numbers in address number.

    Parameters
    ----------
    data : pd.DataFrame
        DataFrame which contain address information, which need cleaning.
    house_number_column : str
        Column name that points to the number in address.
    log_file : bool, optional
        Should be printed in logs more information. Default is False.

    Returns
    -------
    pd.DataFrame
        DataFrame with records that don't have numbers removed.

    Details
    -------
    In future there are needed small correction for checking if some address doesn't
    have numbers in address number.
    """
    df = data.copy()

    if log_file:
        _logger.info("Starting with_number case")

    to_remove = ~df[house_number_column].str.contains(PAT_NO_NUMBER, na=False)
    df = df[~to_remove].reset_index(drop=True)

    if log_file:
        _logger.info(
            f"Number of removed records, which don't have number in {house_number_column}: {to_remove.sum()}"
        )
        _logger.info("Records with no number in address number removed")

    return df


def remove_redundant_info(data: pd.DataFrame, house_number_column: str) -> pd.DataFrame:
    """Remove some redundant strings from address number.

    Parameters
    ----------
    data : pd.DataFrame
        DataFrame which contain address information, which need cleaning.
    house_number_column : str
        Column name that points to the number in address.

    Returns
    -------
    pd.DataFrame
        DataFrame with redundant strings removed.

    Details
    -------
    List of removed strings are not complete, but these are the most common.
    """
    df = data.copy()

    df[house_number_column] = (
        df[house_number_column]
        .str.replace(PAT_REDUNDANT_INFO, "", case=False, regex=True)
        .str.strip()
    )

    return df


def remove_records_with_excessive_letters(
    data: pd.DataFrame, house_number_column: str, log_file: bool = False
) -> pd.DataFrame:
    """Remove strings which contain 3 or more letters in address number.

    Parameters
    ----------
    data : pd.DataFrame
        DataFrame which contain address information, which need cleaning.
    house_number_column : str
        Column name that points to the number in address.
    log_file : bool, optional
        Should be printed in logs more information. Default is False.

    Returns
    -------
    pd.DataFrame
        DataFrame with records containing 3 or more letters removed.

    Details
    -------
    Warning is printed if number of removed records exceeds 100.
    """
    df = data.copy()

    if log_file:
        _logger.info("Starting records_too_many_letter")

    to_remove = df[house_number_column].str.contains(PAT_TOO_MANY_LETTERS, na=False)

    if to_remove.sum() > 100:
        _logger.info(
            "Warning: There is above 100 removed records due to too many letters in number variable"
        )

    if log_file:
        _logger.info(
            f"Number of deleted record, which contains 3 or more letters in {house_number_column}: {to_remove.sum()}"
        )

    return df[~to_remove].reset_index(drop=True)


def divide_address(
    data: pd.DataFrame, address_var: str, new_street_var: str, new_number_var: str
) -> pd.DataFrame:
    """Divide address data into two columns: street names and address number.

    Parameters
    ----------
    data : pd.DataFrame
        DataFrame which contain address information, which need cleaning.
    address_var : str
        Column name that points to the address column.
    new_street_var : str
        Name of new column for street name.
    new_number_var : str
        Name of new column for address number.

    Returns
    -------
    pd.DataFrame
        DataFrame with address divided into street and number columns.

    Details
    -------
    Used with external data source, e.g. zabytki data. No use in ceeb or building data.
    """
    df = data.copy()

    # Extract number part
    df[new_number_var] = df[address_var].str.extract(r"(\s+\d+.*$|\s$)")

    # Extract street part
    df[new_street_var] = df[address_var].str.extract(
        r"(.*\w)(?=\s+\d+.*$)", flags=re.IGNORECASE
    )

    return df


def normalize_slash_pattern(
    data: pd.DataFrame,
    house_number_column: str,
    apartment_number_column: str,
    bdot_slasher: Iterable[str],
    log_file: bool = False,
) -> pd.DataFrame:
    """Remove slasher and numbers after it, if it isn't present in bdot_slasher.

    Parameters
    ----------
    data : pd.DataFrame
        DataFrame which contain address information, which need cleaning.
    house_number_column : str
        Column name that points to the address number.
    apartment_number_column : str
        Column name that points to the apartment number.
    bdot_slasher : Iterable[str]
        Vector which contains address numbers, which contain slasher in its name from address data.
    log_file : bool, optional
        Should be printed in logs more information. Default is False.

    Returns
    -------
    pd.DataFrame
        DataFrame with slasher patterns processed.

    Details
    -------
    These cases are based on assumptions, that string after slasher are flat number's
    in multifamily house or just wrong number and that part should go to lokal_var
    if it is empty. In both case (empty/no-empty) symbols after slasher are removed,
    if isn't present in bdot_slasher.
    """
    df = data.copy()

    if log_file:
        _logger.info("Starting slasher_case")

    # Check for slash pattern and not in bdot_slasher
    state_to_modify = df[house_number_column].str.contains(
        PAT_SLASH_IN_NUMBER, na=False
    ) & ~df[house_number_column].isin(bdot_slasher)

    if log_file:
        _logger.info(f"Number of modified records is: {state_to_modify.sum()}")

    # Extract part after slash to apartment number if empty
    extracted_after_slash = df[house_number_column].str.extract(
        PAT_SLASH_SUFFIX_CAPTURE
    )[0]
    cond_assign_apartment = (
        state_to_modify
        & df[apartment_number_column].isna()
        & extracted_after_slash.notna()
    )
    df.loc[cond_assign_apartment, apartment_number_column] = extracted_after_slash[
        cond_assign_apartment
    ]

    # Remove slash and everything after it
    df.loc[state_to_modify, house_number_column] = df.loc[
        state_to_modify, house_number_column
    ].str.replace(PAT_SLASH_AND_AFTER, "", regex=True)

    return df


def dash_duplicator(
    prob_mixed: pd.DataFrame, var_number: str
) -> Tuple[pd.DataFrame, bool]:
    """Detection and replication based on dash pattern.

    Parameters
    ----------
    prob_mixed : pd.DataFrame
        DataFrame containing address information.
    var_number : str
        Column name that points to the address number.

    Returns
    -------
    Tuple[pd.DataFrame, bool]
        Tuple containing the processed DataFrame and a boolean indicating if pattern was invalid.

    Details
    -------
    Function detect pattern of dash in var_number. If pattern is unknown than that
    record is removed. Overall it checks what symbol is in left and right hand and
    than creates natural ordered sequence. Function assumption is that only last symbol is
    changeable. It works with numbers and letters.
    """
    numer_val = str(prob_mixed[var_number].iloc[0])
    last_symbol = numer_val[-1]

    if last_symbol.isdigit():
        dec_x = "number"
    else:
        dec_x = "letter"

    if dec_x == "number":
        left_hand = re.search(r"(\d+)-", numer_val)
        right_hand = re.search(r"-(\d+)", numer_val)
    else:
        left_hand = re.search(r"([a-zA-Z]+)-", numer_val)
        right_hand = re.search(r"-\d*([a-zA-Z]+)", numer_val)

    if dec_x != "number":
        base_string = re.search(r"\d+", numer_val)
        left_length = len(left_hand.group(1)) if left_hand else None
        right_length = len(right_hand.group(1)) if right_hand else None

    # Check if pattern is invalid
    if not right_hand or (not left_hand and dec_x == "number"):
        return prob_mixed, True

    if dec_x == "number":
        left_val = int(left_hand.group(1))
        right_val = int(right_hand.group(1))

        if left_val > right_val:
            return prob_mixed, True
        else:
            numer_var = list(range(left_val, right_val + 1))
            new_df = prob_mixed.iloc[[0] * len(numer_var)].copy()
            new_df[var_number] = numer_var
            return new_df, False
    else:
        # Letter case - following R logic exactly
        if left_length is not None and left_length != right_length and left_length >= 1:
            return prob_mixed, True

        if left_hand:
            left_str = left_hand.group(1)
            left_position = string.ascii_lowercase.find(left_str[-1].lower()) + 1
            base_case = None
        else:
            left_position = 1
            base_case = base_string.group() if base_string else None
            left_str = right_hand.group(1)

        right_str = right_hand.group(1)
        right_position = string.ascii_lowercase.find(right_str[-1].lower()) + 1

        if left_position > right_position:
            return prob_mixed, True

        letter_var = list(range(left_position, right_position + 1))

        if left_str[-1].isupper():
            x = [left_str[:-1] + string.ascii_uppercase[i - 1] for i in letter_var]
        else:
            x = [left_str[:-1] + string.ascii_lowercase[i - 1] for i in letter_var]

        # Add base_case if it exists (following R logic)
        if base_case:
            x = [base_case] + x

        new_df = prob_mixed.iloc[[0] * len(x)].copy()
        new_df[var_number] = x
        return new_df, False


def duplicated_by_dash(
    data: pd.DataFrame,
    numer_var: str,
    bdot_dash: Iterable[str],
    duplication_id: str,
    log_file: bool = False,
) -> pd.DataFrame:
    """Replicate record based on pattern of dash in numer_var.

    Parameters
    ----------
    data : pd.DataFrame
        DataFrame which contain address information.
    numer_var : str
        Column name that points to the address number.
    bdot_dash : Iterable[str]
        Address number with dash from address data.
    duplication_id : str
        Column name for duplication identifier.
    log_file : bool, optional
        Should be printed in logs more information. Default is False.

    Returns
    -------
    pd.DataFrame
        DataFrame with records replicated based on dash pattern.

    Details
    -------
    Function detect records, which should be call with dash_duplicator
    function by safely map. Some string can have unknown pattern, e.g. 15a-12, and than
    are removed.
    """
    df = data.copy()

    if log_file:
        _logger.info("Starting duplicated_by_dash")

    # Detect records to modify
    state_to_modify = df[numer_var].str.match(PAT_SINGLE_DASH_RANGE, na=False) & ~df[
        numer_var
    ].isin(bdot_dash)

    data_to_modify = df[state_to_modify].copy()
    data_to_keep = df[~state_to_modify].copy()
    rows_to_mod = len(data_to_modify)

    if rows_to_mod > 0:
        repaired_data = []
        rewizja_ceeb = []

        for idx, row in data_to_modify.iterrows():
            try:
                result_df, review = dash_duplicator(pd.DataFrame([row]), numer_var)
                if review:
                    rewizja_ceeb.append(result_df)
                else:
                    repaired_data.append(result_df)
            except Exception as e:
                if log_file:
                    _logger.info(f"Error processing row {idx}: {e}")
                rewizja_ceeb.append(pd.DataFrame([row]))

        if repaired_data:
            # Add duplication_id to repaired data
            for i, df_part in enumerate(repaired_data):
                df_part[duplication_id] = f"dash_{i + 1}"

            repaired_df = pd.concat(repaired_data, ignore_index=True)

            if log_file:
                _logger.info(f"Number of observation to modified: {rows_to_mod}")
                _logger.info(
                    f"Number of observation after replication: {len(repaired_df)}"
                )
                _logger.info(
                    f"Number of discarded observations due to unknown pattern is: {len(rewizja_ceeb)}"
                )

            return pd.concat([data_to_keep, repaired_df], ignore_index=True)
        else:
            if log_file:
                _logger.info("No data has to be modified")
            return data_to_keep
    else:
        if log_file:
            _logger.info("No data has to be modified")
        return data_to_keep


def coma_duplicator(data: pd.DataFrame, numer_var: str) -> pd.DataFrame:
    """Detection and replication based on comma pattern.

    Parameters
    ----------
    data : pd.DataFrame
        DataFrame containing address information.
    numer_var : str
        Column name that points to the address number.

    Returns
    -------
    pd.DataFrame
        DataFrame with records replicated based on comma pattern.

    Details
    -------
    Function detects a comma-separated pattern in the number column and creates
    a sequence by splitting on comma.
    """
    numer_val = str(data[numer_var].iloc[0])

    # Check if pattern is like "123a, b" (number followed by letters separated by comma)
    if re.search(r"\d+[a-zA-Z]+\s*,[a-zA-Z]", numer_val):
        number_to_add = re.search(r"^(\d+)", numer_val).group(1)
        new_numbers = numer_val.split(",")
        new_numbers = [new_numbers[0]] + [
            number_to_add + n.strip() for n in new_numbers[1:]
        ]
    else:
        new_numbers = [n.strip() for n in numer_val.split(",")]

    new_df = data.iloc[[0] * len(new_numbers)].copy()
    new_df[numer_var] = new_numbers
    return new_df


def duplicated_by_comma(
    data: pd.DataFrame, numer_var: str, duplication_id: str, log_file: bool = False
) -> pd.DataFrame:
    """Replicate record based on comma pattern in numer_var.

    Parameters
    ----------
    data : pd.DataFrame
        DataFrame which contain address information.
    numer_var : str
        Column name that points to the address number.
    duplication_id : str
        Column name for duplication identifier.
    log_file : bool, optional
        Should be printed in logs more information. Default is False.

    Returns
    -------
    pd.DataFrame
        DataFrame with records replicated based on comma pattern.

    Details
    -------
    Detects records which should be processed with comma-based replication.
    """
    df = data.copy()

    if log_file:
        _logger.info("Starting duplicated_by_comma")

    state_to_modify = df[numer_var].str.contains(",", na=False)
    data_to_modify = df[state_to_modify].copy()
    data_to_keep = df[~state_to_modify].copy()
    rows_to_mod = len(data_to_modify)

    if rows_to_mod != 0:
        repaired_data = []

        for idx, row in data_to_modify.iterrows():
            try:
                result_df = coma_duplicator(pd.DataFrame([row]), numer_var)
                repaired_data.append(result_df)
            except Exception as e:
                if log_file:
                    _logger.info(f"Error processing row {idx}: {e}")

        if repaired_data:
            # Add duplication_id to repaired data
            for i, df_part in enumerate(repaired_data):
                df_part[duplication_id] = f"coma_{i + 1}"

            data_to_modify = pd.concat(repaired_data, ignore_index=True)

            if log_file:
                _logger.info(f"Number of observation to modified: {rows_to_mod}")
                _logger.info(
                    f"Number of observation after replication: {len(data_to_modify)}"
                )

            return pd.concat([data_to_keep, data_to_modify], ignore_index=True)
        else:
            if log_file:
                _logger.info("No data has to be modified")
            return data_to_keep
    else:
        if log_file:
            _logger.info("No data has to be modified")
        return data_to_keep


def and_duplicator(data: pd.DataFrame, numer_var: str) -> pd.DataFrame:
    """Detection and replication based on 'i' pattern.

    Parameters
    ----------
    data : pd.DataFrame
        DataFrame containing address information.
    numer_var : str
        Column name that points to the address number.

    Returns
    -------
    pd.DataFrame
        DataFrame with records replicated based on 'i' pattern.

    Details
    -------
    Function detect pattern of 'i' in var_number. It creates new sequence based
    on splitting symbols in var_number by 'i' symbol.
    """
    numer_val = str(data[numer_var].iloc[0])
    new_numbers = [n.strip() for n in numer_val.split(" i ")]

    new_df = data.iloc[[0] * len(new_numbers)].copy()

    # Check if all or none have numbers
    has_numbers = [bool(re.search(r"\d+", n)) for n in new_numbers]

    if not (all(has_numbers) or not any(has_numbers)):
        # Some have numbers, some don't - add number from first to others
        first_number = re.search(r"\d+", new_numbers[0])
        if first_number:
            for i in range(1, len(new_numbers)):
                if not has_numbers[i]:
                    new_numbers[i] = first_number.group() + new_numbers[i]

    new_df[numer_var] = new_numbers
    return new_df


def duplicated_by_and(
    data: pd.DataFrame, numer_var: str, duplication_id: str, log_file: bool = False
) -> pd.DataFrame:
    """Replicate record based on pattern in numer_var.

    Parameters
    ----------
    data : pd.DataFrame
        DataFrame which contain address information.
    numer_var : str
        Column name that points to the address number.
    duplication_id : str
        Column name for duplication identifier.
    log_file : bool, optional
        Should be printed in logs more information. Default is False.

    Returns
    -------
    pd.DataFrame
        DataFrame with records replicated based on 'i' pattern.

    Details
    -------
    Function detect records, which should be call with and_duplicator
    function by safely map.
    """
    df = data.copy()

    if log_file:
        _logger.info("Starting duplicated_by_and")

    state_to_modify = df[numer_var].str.contains(" i ", na=False)
    data_to_modify = df[state_to_modify].copy()
    data_to_keep = df[~state_to_modify].copy()
    rows_to_mod = len(data_to_modify)

    if rows_to_mod != 0:
        repaired_data = []

        for idx, row in data_to_modify.iterrows():
            try:
                result_df = and_duplicator(pd.DataFrame([row]), numer_var)
                repaired_data.append(result_df)
            except Exception as e:
                if log_file:
                    _logger.info(f"Error processing row {idx}: {e}")

        if repaired_data:
            # Add duplication_id to repaired data
            for i, df_part in enumerate(repaired_data):
                df_part[duplication_id] = f"and_{i + 1}"

            data_to_modify = pd.concat(repaired_data, ignore_index=True)

            if log_file:
                _logger.info(f"Number of observation to modified: {rows_to_mod}")
                _logger.info(
                    f"Number of observation after replication: {len(data_to_modify)}"
                )

            result_df = pd.concat([data_to_keep, data_to_modify], ignore_index=True)
            if log_file:
                _logger.info("Replication by 'i' - done")
            return result_df
        else:
            if log_file:
                _logger.info(
                    "No data has to be modified in duplication by 'i' procedure"
                )
            return data_to_keep
    else:
        if log_file:
            _logger.info("No data has to be modified in duplication by 'i' procedure")
        return data_to_keep


def mieszkania_modification(
    data: pd.DataFrame,
    duplication_id: str,
    living_indicator: str,
    BorA: str,
    var_div2: str,
    var_div1: str,
) -> pd.DataFrame:
    """Variable modification based on frequency.

    Parameters
    ----------
    data : pd.DataFrame
        DataFrame containing address information.
    duplication_id : str
        Column name that points that record came from same record before replication.
    living_indicator : str
        Value of BorA which indicates living building.
    BorA : str
        Column name that points to declaration type.
    var_div2 : str
        Column name which should be decreased.
    var_div1 : str
        Column name which should be decreased.

    Returns
    -------
    pd.DataFrame
        DataFrame with values modified based on frequency.

    Details
    -------
    Function is responsible for changing values in var_div1 and var_div2. Values in these
    columns are divides by number of replication.
    """
    df = data.copy()

    # Filter records to modify
    state_to_modify = df[duplication_id].notna() & df[BorA].isin(living_indicator)

    data_to_modify = df[state_to_modify].copy()
    data_to_keep = df[~state_to_modify].copy()

    if len(data_to_modify) > 0:
        # Count frequency of each duplication_id
        divider = data_to_modify[duplication_id].value_counts().reset_index()
        divider.columns = [duplication_id, "Freq"]

        # Merge frequency back to data
        data_to_modify = data_to_modify.merge(divider, on=duplication_id, how="left")

        # Divide values by frequency
        data_to_modify[var_div2] = np.floor(
            data_to_modify[var_div2] / data_to_modify["Freq"]
        )
        data_to_modify[var_div1] = np.floor(
            data_to_modify[var_div1] / data_to_modify["Freq"]
        )

        # Set minimum value to 1 if not zero
        data_to_modify[var_div2] = np.where(
            (data_to_modify[var_div2] == 0) & data_to_modify[var_div2].notna(),
            1,
            data_to_modify[var_div2],
        )
        data_to_modify[var_div1] = np.where(
            (data_to_modify[var_div1] == 0) & data_to_modify[var_div1].notna(),
            1,
            data_to_modify[var_div1],
        )

        # Remove frequency column
        data_to_modify = data_to_modify.drop("Freq", axis=1)

        return pd.concat([data_to_keep, data_to_modify], ignore_index=True)

    return df


class AddressCleaner:
    """Class to clean addresses using the full pipeline of cleaning functions.

    This class provides a comprehensive address cleaning pipeline that applies
    multiple cleaning functions in sequence to standardize and clean address data.

    Parameters
    ----------
    data : pd.DataFrame
        Input DataFrame containing address information to be cleaned.
    bdot_params : BdotParams
        Parameters related to BDOT data.
    ceeb_params : CeebParams
        Parameters related to CEEB data.
    flags_list : Dict[str, List[str]]
        Dictionary containing lists of known valid patterns for different address
        components.
    duplication_id : str, optional
        Column name for duplication identifier. Default is "duplication_id".
    log_file : bool, optional
        Whether to print detailed logging information. Default is False.

    Attributes
    ----------
    df : pd.DataFrame
        The DataFrame being processed.
    street_var : str
        Street column name.
    numer_var : str
        Address number column name.
    lokal_var : str
        Apartment number column name.
    deklaracja : str
        Declaration type column name.
    flags_list : Dict[str, List[str]]
        Valid patterns dictionary.
    duplication_id : str
        Duplication identifier column name.
    living_indicator : Iterable[str]
        Living building indicators.
    BorA : str
        Building type column name.
    var_div2 : str
        Second variable to divide column name.
    var_div1 : str
        First variable to divide column name.
    log_file : bool
        Logging flag.
    """

    def __init__(
        self,
        data: pd.DataFrame,
        bdot_params: BdotParams,
        ceeb_params: CeebParams,
        flags_list: Dict[str, List[str]],
        duplication_id: str = "duplication_id",
        log_file: bool = False,
    ):
        self.df = data.copy()
        self.street_var = bdot_params.bdot_street_col
        self.numer_var = bdot_params.bdot_number_col
        self.lokal_var = ceeb_params.ceeb_lokal_col
        self.deklaracja = ceeb_params.ceeb_declare_col
        self.flags_list = flags_list
        self.duplication_id = duplication_id
        self.living_indicator = ceeb_params.ceeb_living
        self.BorA = ceeb_params.ceeb_declare_col
        self.var_div2 = ceeb_params.ceeb_nmb_col
        self.var_div1 = ceeb_params.ceeb_eksp_col
        self.log_file = log_file

    def clean(self) -> pd.DataFrame:
        """Execute the full address cleaning pipeline.

        This method applies a sequence of cleaning functions to standardize
        and clean address data according to the configured parameters.

        Returns
        -------
        pd.DataFrame
            Cleaned DataFrame with processed address information.

        Details
        -------
        The cleaning pipeline includes:
        - Street name cleaning
        - Oficyna removal and declaration type updates
        - ROD/działka record removal
        - Parentheses removal
        - Records without numbers removal
        - 'i' pattern duplication
        - Redundant information removal
        - Records with too many letters removal
        - Space normalization
        - Slasher pattern processing
        - Space removal and pattern normalization
        - Comma pattern duplication
        - Dash pattern duplication
        - Variable modification based on frequency
        """
        df = self.df
        df = clean_street_name(
            df,
            self.street_var,
            self.numer_var,
            self.flags_list.get("street_with_number", []),
            log_file=self.log_file,
        )
        df = oficyna_remover(df, self.numer_var, self.deklaracja)
        df = dzialka_remover(df, self.numer_var, log_file=self.log_file)
        df = paranthesis_remover(df, self.numer_var)
        df = filter_records_with_number(df, self.numer_var, log_file=self.log_file)
        df = duplicated_by_and(
            df,
            self.numer_var,
            self.duplication_id,
            log_file=self.log_file,
        )
        df = remove_redundant_info(df, self.numer_var)
        df = remove_records_with_excessive_letters(
            df, self.numer_var, log_file=self.log_file
        )
        if self.numer_var in df.columns:
            df[self.numer_var] = df[self.numer_var].str.replace(
                PAT_STRIP_ALL_SPACES, "", regex=False
            )
        df = normalize_slash_pattern(
            df,
            self.numer_var,
            self.lokal_var,
            self.flags_list.get("slasher_numer", []),
            log_file=self.log_file,
        )
        if self.numer_var in df.columns:
            df[self.numer_var] = df[self.numer_var].str.replace(
                PAT_PUNCT_TO_REMOVE, "", regex=True
            )
        df = duplicated_by_comma(
            df,
            self.numer_var,
            self.duplication_id,
            log_file=self.log_file,
        )
        df = duplicated_by_dash(
            df,
            self.numer_var,
            self.flags_list.get("numer_with_dash", []),
            self.duplication_id,
            log_file=self.log_file,
        )
        df = mieszkania_modification(
            df,
            self.duplication_id,
            self.living_indicator,
            self.BorA,
            self.var_div2,
            self.var_div1,
        )
        return df
