import logging

from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from datafusion.configs.kiut_config import KIUTConfig, KIUTImportParams
from datafusion.constants import CONFIG_KEY
from datafusion.database.models.map import Map
from datafusion.kiut.array_slicer import ArraySlicer
from datafusion.kiut.import_maps import import_maps
from datafusion.kiut.import_tiles import import_tiles
from datafusion.kiut.map_analyze.factory import get_grid_checker
from datafusion.readers.base_reader import Reader
from datafusion.utils.crud import create_import_metadata, create_import_to_terc_mapping

logger = logging.getLogger(__name__)

DEFAULT_LAYERS = ("przewod_cieplowniczy", "przewod_gazowy")


class KIUTReader(Reader):
    def __init__(
        self,
        config: KIUTConfig,
        import_params: KIUTImportParams,
        session: Session,
        engine: Engine,
    ) -> None:
        self.config = config
        self.import_params = import_params
        self.session = session
        self.engine = engine

    def run(self) -> None:
        try:
            for layer in self.import_params.layers:
                layer_name = layer.value
                logger.info(
                    "(%s) Import: maps table (layer '%s')",
                    self.import_params.terc,
                    layer_name,
                )

                self._run(layer_name)

        except ValueError as e:
            logger.error(f"Wrong terc parameter: {e}")

    def _run(self, layer_name: str) -> None:
        logger.info(
            "(%s) Import: maps table (layer '%s')",
            self.import_params.terc,
            layer_name,
        )
        metadata = {
            "terc": self.import_params.terc,
            "layer_name": layer_name,
            CONFIG_KEY: self.config.model_dump(),
        }
        meta_obj = create_import_metadata(
            self.session, Map.__tablename__, metadata=metadata
        )
        create_import_to_terc_mapping(
            self.session, import_id=meta_obj.id, terc=self.import_params.terc
        )
        import_maps(
            self.session,
            layer_name,
            terc=self.import_params.terc,
            import_id=meta_obj.id,
            wms_params=self.config.wms,
        )
        logger.info(
            "(%s) Import: tiles table. (layer '%s')",
            self.import_params.terc,
            layer_name,
        )
        polygonizer = get_grid_checker(layer_name, self.config.polygonization)
        slicer = ArraySlicer(self.config.number_of_slices_of_image_side)
        import_tiles(
            self.session, meta_obj.id, polygonizer, slicer, self.config.wms.srid
        )
        logger.info("(%s)(%s) Finished.", meta_obj.id, self.import_params.terc)
