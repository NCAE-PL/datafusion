from typing import Any

from sqlalchemy.orm.session import Session

from datafusion.database.models.import_metadata import ImportMetadata
from datafusion.database.models.kiut_layer import KIUTLayer
from datafusion.database.models.mapping_import_to_terc import MappingImportToTerc


def create_import_metadata(
    session: Session, table_name: str, metadata: dict[str, Any]
) -> ImportMetadata:
    obj = ImportMetadata(table_name=table_name, meta=metadata)
    session.add(obj)
    session.flush()
    return obj


def create_import_to_terc_mapping(
    db: Session, import_id: int, terc: str
) -> MappingImportToTerc:

    obj = MappingImportToTerc(import_id=import_id, terc=terc)
    db.add(obj)
    db.flush()
    return obj


def get_kiut_layer_by_name(db: Session, layer_name: str) -> KIUTLayer:
    obj = db.query(KIUTLayer).filter(KIUTLayer.name == layer_name).one()
    return obj


def get_kiut_layername_to_id_dict(db: Session) -> dict[str, int]:
    return {obj.name: obj.id for obj in db.query(KIUTLayer).all()}
