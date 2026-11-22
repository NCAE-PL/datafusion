import xml.etree.ElementTree as ET
from pathlib import Path

from sqlalchemy.orm.session import Session

from datafusion.database.models.terc import Terc


def import_terc_codes(db: Session, teryt_urzedowy_path: Path) -> None:
    """Import administrative-unit codes from an official TERYT XML file
    (https://eteryt.stat.gov.pl/eTeryt/rejestr_teryt/udostepnianie_danych/baza_teryt/uzytkownicy_indywidualni/pobieranie/pliki_pelne.aspx?contrast=default)

    Args:
        db: SQLAlchemy session used to insert and commit TERC records.
        teryt_urzedowy_path: Path to the official full TERYT XML file.

    Raises:
        OSError: If the XML file cannot be opened.
        xml.etree.ElementTree.ParseError: If the file is not valid XML.
        AttributeError: If the XML document does not contain a ``catalog`` element.
        KeyError: If a row is missing one of the expected TERYT elements.
        Exception: Propagates database insertion and commit errors.

    Side Effects:
        Parses the XML file, bulk-inserts all mapped rows into the TERC table, and commits the transaction.

    Note:
        The function does not roll back the session when insertion or commit fails. Verify whether transaction cleanup
        is handled by the caller. It also assumes that every child of ``catalog`` has the expected TERYT structure.
    """
    tree = ET.parse(teryt_urzedowy_path)
    root = tree.getroot()
    mappings = []
    for row in root.find("catalog"):
        elements = {el.tag: el.text for el in row}
        teryt = "".join(elements[code] if elements[code] is not None else "" for code in ["WOJ", "POW", "GMI", "RODZ"])
        mappings.append(
            {
                "kod": teryt,
                "woj": elements["WOJ"],
                "pow": elements["POW"],
                "gmi": elements["GMI"],
                "rodz": elements["RODZ"],
                "nazwa": elements["NAZWA"],
                "nazwa_dod": elements["NAZWA_DOD"],
            }
        )
    db.bulk_insert_mappings(Terc, mappings)
    db.commit()
