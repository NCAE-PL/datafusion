How to use?
======================

You can use the command line interface (CLI) to run `datafusion`.

To import data into your database, run the following commands in the specified order:

Load data from the Topographic Objects Database
(`source <https://www.geoportal.gov.pl/pl/dane/baza-danych-obiektow-topograficznech-bdot10k/>`_):

.. code-block:: bash

   bdot -c config.yml

Load data from the Administrative Boundaries - part of the State Register of Boundaries
(`source <https://www.geoportal.gov.pl/pl/dane/panstwowy-rejestr-granic-prg/>`_):

.. code-block:: bash

   borders -c config.yml

Load data from the Terrain Utilities Network
(`source <https://www.geoportal.gov.pl/pl/dane/uzbrojenie-terenu-gesut/>`_):

.. code-block:: bash

   kiut -c config.yml

Load data from a xlsx file prepared by the user, which contains heating data
(`source <https://www.gunb.gov.pl/podmenu/1713>`_):

.. code-block:: bash

   ceeb -c config.yml

Load data from the National Register of Borders
(`source <https://www.geoportal.gov.pl/pl/dane/panstwowy-rejestr-granic-prg/>`_):

.. code-block:: bash

   prg -c config.yml

.. warning::

Running commands in a different order may cause errors. Each script may depend on the previous one.
Load data from PVGIS database
.. code-block:: bash

   pvgis -c config.yml
Merge procedure from PVGIS database and Address database
.. code-block:: bash

   pvgis_merger -c config.yml

Run postprocessing
------------------

Run postprocessing after the source imports and merge are complete:

.. code-block:: bash

   postprocessing -c config.yml

After Step 3, the command pauses for field inventory work. Complete the generated
templates in the output postprocessing directory and place the resulting `.xlsx`
files in the displayed `inventory_files` directory. Press Enter to validate and
continue. Type `q` or `exit` to save the paused state and return later. Run the
same command again to resume from the paused state.

Run the complete pipeline
-------------------------

The complete pipeline uses the same postprocessing checkpoint:

.. code-block:: bash

   run -c config.yml

If the command is paused, place the completed inventory files in the displayed
directory and run the same command again. The pipeline reports a paused state
instead of reporting success until postprocessing finishes.
