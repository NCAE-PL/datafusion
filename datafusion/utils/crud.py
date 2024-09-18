from typing import Any, Dict

from sqlalchemy.orm.session import Session

from datafusion.database.models.metadata import ImportMetadata


def create_import_metadata(
    session: Session, table_name: str, metadata: Dict[str, Any]
) -> ImportMetadata:
    obj = ImportMetadata(table_name=table_name, meta=metadata)
    session.add(obj)
    session.flush()
    return obj
