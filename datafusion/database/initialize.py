import logging

from sqlalchemy.orm import Session

from datafusion.configs.teryt_config import TerytConfig
from datafusion.database.models.kiut_layer import KIUTLayer
from datafusion.database.models.terc import Terc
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


def _add_terc_codes(db: Session, teryt_config: TerytConfig) -> None:
    if not db.query(Terc).first():
        import_terc_codes(db, teryt_config)


def initialize_kiut_util_database(db: Session, teryt_config: TerytConfig) -> None:
    logger.info("Initializing KIUT util database")
    _add_kiut_layers(db)
    _add_terc_codes(db, teryt_config)
