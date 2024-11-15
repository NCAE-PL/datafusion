import logging
from pathlib import Path

import click

from datafusion.configs.config import Config
from datafusion.data_analyzer.main import execute_r_calculation
from datafusion.database.db_settings import db_settings
from datafusion.database.session import get_engine
from datafusion.readers.data_analyzer_reader import DataAnalyzerReader
from datafusion.utils.setup_logging import setup_logging

setup_logging()

_logger = logging.getLogger(__name__)


def data_analyzer_run(
    config_path: Path,
) -> None:
    """
    Runs the Data Analyzer process using the provided configuration and resources.

    Args:
    config_path (Path): The path to the configuration file in YAML format.
    resources_path (Path, optional): The path to the resources directory containing input data.

    Raises:
    Exception: If any errors occur during the execution of the Data Analyzer process.

    """
    _logger.info("Running Data Analyzer runner ...")
    config = Config.from_yml(config_path)
    engine = get_engine()
    data_analyzer_reader = DataAnalyzerReader(
        config=config.data_analyzer,
        engine=engine,
        db_settings=db_settings,
    )
    input_structure = data_analyzer_reader.load_input_structure_from_df()
    _logger.debug("Input data have been loaded from source.")
    output_structure = execute_r_calculation(input_structure)
    _logger.info("Running Data Analyzer done")
    data_analyzer_reader.save_result_to_database(output_structure)
    data_analyzer_reader.save_result_to_excel(output_structure)


@click.command()
@click.option(
    "-c",
    "--config",
    default=Path("config.yml"),
    required=True,
    type=click.Path(exists=True, dir_okay=False),
)
def data_analyzer_runner_cli(config: Path) -> None:
    """
    Runs the Data Analyzer process using the provided configuration and resources.

    This function is the command-line interface for running the Data Analyzer process.
    It takes a configuration file path as input and executes the Data Analyzer runner with the specified configuration.

    Args:
    config (Path): The path to the configuration file in YAML format.
    This file contains the necessary settings and parameters for the Data Analyzer process.

    Raises:
    Exception: If any errors occur during the execution of the Data Analyzer process.
    """
    data_analyzer_run(config)


if __name__ == "__main__":
    data_analyzer_runner_cli()
