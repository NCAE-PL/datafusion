import logging

from sqlalchemy.orm import Session

from datafusion.database.models.kiut_layer import KIUTLayer
from datafusion.database.models.terc import Terc
from datafusion.database.session import SessionLocal
from datafusion.kiut.layers import AllowedLayerNames
from datafusion.teryt_codes.teryt_codes import import_terc_codes
from datafusion.utils.crud import get_kiut_layername_to_id_dict

logger = logging.getLogger(__name__)


def _add_kiut_layers(db: Session) -> None:
    layers_in_db = get_kiut_layername_to_id_dict(db)
    for id_, layer in enumerate(AllowedLayerNames, 1):
        layername = layer.value
        if layername not in layers_in_db:
            obj = KIUTLayer(id=id_, name=layername)
            db.add(obj)
    db.commit()


def _add_terc_codes(db: Session) -> None:
    if not db.query(Terc).first():
        import_terc_codes(db)


def init(db: Session) -> None:
    logger.info("Initializing database")
    _add_kiut_layers(db)
    _add_terc_codes(db)


def main() -> None:
    with SessionLocal() as db:
        init(db)


if __name__ == "__main__":
    main()
