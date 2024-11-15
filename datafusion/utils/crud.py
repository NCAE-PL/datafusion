from typing import Any

from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from datafusion.database.models.import_metadata import ImportMetadata
from datafusion.database.models.kiut_layer import KIUTLayer
from datafusion.database.models.mapping_import_to_terc import MappingImportToTerc
from datafusion.database.session import SessionContext


def create_import_metadata(
    db_engine: Engine, table_name: str, metadata: dict[str, Any]
) -> ImportMetadata:
    with SessionContext(db_engine) as session:
        obj = ImportMetadata(table_name=table_name, meta=metadata)
        session.add(obj)
        session.commit()
    return obj


def create_import_to_terc_mapping(
    db_engine: Engine, import_id: int, terc: str
) -> MappingImportToTerc:
    with SessionContext(db_engine) as session:
        obj = MappingImportToTerc(import_id=import_id, terc=terc)
        session.add(obj)
        session.commit()
        return obj


def get_kiut_layer_by_name(db_engine: Engine, layer_name: str) -> KIUTLayer:
    with SessionContext(db_engine) as session:
        obj = session.query(KIUTLayer).filter(KIUTLayer.name == layer_name).one()
        return obj


def get_kiut_layername_to_id_dict(session: Session) -> dict[str, int]:
    return {obj.name: obj.id for obj in session.query(KIUTLayer).all()}
