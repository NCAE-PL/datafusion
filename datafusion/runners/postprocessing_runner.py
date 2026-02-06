from __future__ import annotations

import logging
import os
from pathlib import Path

import click
from sqlalchemy import text
from sqlalchemy.engine import Engine

from datafusion.database.db_settings import DBSettings
from datafusion.database.session import create_engine, get_engine
from datafusion.postprocessing.assign_termo_class import run_assign_termo_class
from datafusion.postprocessing.creating_operat_losowania import run_creating_operat_losowania
from datafusion.postprocessing.estimation_A import run_estimation_a
from datafusion.postprocessing.estimation_B import run_estimation_b
from datafusion.postprocessing.find_global_values import run_find_global_values
from datafusion.postprocessing.protostrefy import run_protostrefy
from datafusion.postprocessing.sampling_miasta import run_sampling_miasta
from datafusion.runners.runner import Runner
from datafusion.utils.setup_logging import setup_logging

setup_logging()
_logger = logging.getLogger(__name__)


def _env(name: str) -> str:
    v = os.environ.get(name)
    if not v:
        raise RuntimeError(f"Brak zmiennej środowiskowej: {name}")
    return v


def base_city_dir() -> Path:
    """
    Returns: DATAFUSION_INPUT_DIR / data_zefir / MIASTO (Path absolutny)
    """
    root = Path(_env("DATAFUSION_INPUT_DIR")).expanduser().resolve()
    city = _env("MIASTO")
    return (root / "data_zefir" / city).resolve()


class Postprocessing(Runner):
    """Runner of postprocessing"""

    def __init__(self, config: Path, engine: Engine, db_settings: DBSettings) -> None:
        super().__init__(config=config, engine=engine)
        self.db_settings = db_settings

    def run(self) -> None:
        _logger.info("Postprocessing started (shared config_postprocessing.yaml)")

        cfg_path = Path(self.config).expanduser().resolve()
        if not cfg_path.exists():
            raise FileNotFoundError(f"Config not found: {cfg_path}")

        base_dir = base_city_dir()
        _logger.info("Base city dir: %s", base_dir)

        engine = self.engine

        _logger.info("Step 1/6: creating_operat_losowania...")
        run_creating_operat_losowania(base_dir, engine, cfg_path)

        _logger.info("Step 2/6: find_global_values...")
        run_find_global_values(base_dir, engine, cfg_path)

        _logger.info("Step 3/6: sampling_miasta...")
        run_sampling_miasta(base_dir, engine, cfg_path)

        _logger.info("Step 4/6: assign_termo_class...")
        run_assign_termo_class(base_dir, engine, cfg_path)

        _logger.info("Step 5A/6: estimation_A...")
        run_estimation_a(base_dir, engine, cfg_path)

        _logger.info("Step 5B/6: estimation_B...")
        run_estimation_b(base_dir, engine, cfg_path)

        _logger.info("Step 6/6: protostrefy...")
        run_protostrefy(base_dir, engine, cfg_path)

        _logger.info("Postprocessing finished")


def postprocessing_runner(config_path: Path) -> None:
    base_engine = get_engine()
    url = base_engine.url
    engine = create_engine(
        url,
        connect_args={"options": "-c client_encoding=UTF8"},
        future=True,
    )
    db_settings = DBSettings()

    with engine.connect() as conn:
        _logger.info("DB client_encoding = %s", conn.execute(text("SHOW client_encoding")).scalar())
        _logger.info("DB server_encoding = %s", conn.execute(text("SHOW server_encoding")).scalar())

    Postprocessing(config=config_path, engine=engine, db_settings=db_settings).run()


@click.command()
@click.option(
    "-c",
    "--config",
    required=True,
    type=click.Path(exists=True, dir_okay=False, path_type=Path),
    help="Path to shared config_postprocessing.yaml",
)
def postprocessing_runner_cli(config: Path) -> None:
    postprocessing_runner(config)


if __name__ == "__main__":
    postprocessing_runner_cli()
