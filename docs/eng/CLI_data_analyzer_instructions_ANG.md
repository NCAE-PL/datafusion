# Instructions for Running the DataAnalyzer Module via CLI

## Introduction

The module can be run using the command-line interface (CLI), allowing users to easily perform data analysis without needing to modify the source code. All that is required is to use the appropriate commands and prepare a configuration file.

## Step 1: Preparing the Configuration File

The configuration file should be saved in YAML format (e.g., `config.yml`) and include key settings for data analysis. Below is an example structure of the configuration file:

```yaml
data_analyzer:
  terc: "12345678"  # Unique identifier for the dataset
```

### Description of Fields in the Configuration File:

- **terc**: A unique identifier used to filter data from the database. It should match the values in the database tables.


## Step 2: Running the Module

To run the module, open a terminal and navigate to the directory where your script is located. Then use the following command:

```bash
data_analyzer --config path/to/config.yml
```

### Example:

```bash
data_analyzer --config config.yml
```

In the command above:

- `path/to/config.yml`: The path to the configuration file you prepared in Step 1.

## Step 3: Monitoring Results

During the execution of the module, the logging system will record information about the analysis process. You can monitor the terminal to see whether the process completed successfully and if the results were saved to the database.

## Summary

Running the module via CLI is a simple and efficient way to conduct data analysis. Make sure you have all the necessary files and a correctly configured YAML file to avoid errors during execution.
