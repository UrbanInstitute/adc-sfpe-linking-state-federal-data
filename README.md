# adc-hud-data-linkage

This private repository contains code and resources for [ADC SFPE](https://www.americasdatahub.org/rfs-sfpe-25/) - Linking State and Federal Data to Strengthen Federal Program Evaluation. This includes the use of benchmark data for simulation, sample preprocessing and encryption code that state partners can use as a foundation for future initiatives, and linkage and evaluation pipelines. Reach out to Judah Axelrod (jaxelrod@urban.org) or Jeremy Seeman (jseeman@urban.org) with any questions about this repository.

## Table of Contents
- [Overview](#overview)
- [Repository Structure](#repository-structure)
- [File Descriptions](#file-descriptions)
- [Usage](#usage)
- [AI Disclosure](#ai-disclosure)

## Overview

The goal of our simulation analysis is to work with widely-used benchmark datasets for record linkage that can stand in for real administrative data from state and federal agencies. The Personally Identifiable Information (PII) fields in these simulated records are hashed using Privacy-Preserving Record Linkage (PPRL) techniques, and the hashed records are then linked probabilistically using the [Splink](https://moj-analytical-services.github.io/splink/) Python package.

This is done using **Privacy-Preserving Record Linkage (PPRL)**: sensitive fields (like name, date of birth, ZIP code, SSN) are scrambled into "hashes" (irreversible, fixed-length codes) before they ever leave the state or federal agency. Because the same hashing process is used on both sides, records that belong to the same person will end up with matching hashes. We then compare those hashed records using a linkage algorithm developed with **[Splink](https://moj-analytical-services.github.io/splink/index.html)**, an open-source tool that scores how likely two records are to represent the same entity, and groups likely matches together.

Since real state or federal agency data are not available for development, this repository also includes tools to build **realistic practice/test data** so the pipeline can be built, tested, and benchmarked. 

## Repository Structure

```
adc-hud-linkage/
├── 01_generate-salt.py                       # Creates a secret "salt" (random key) used to secure every hash
├── 02_apply-pprl-state-ccdf-agency.py         # Hashes a state partner's real data, ready for linkage
├── 03_prep-simulation-data.py                 # Preprocesses benchmark data for simulation
├── 04_splink-linkage.py                       # Runs the matching model that links hashed records together
├── 05_benchmark_computational_requirements.py # Scales datasets and benchmarks runtime/memory needs
├── config.py                                  # Technical settings for hashing and matching scenarios
├── state_ccdf_agency_data_config.py           # Where a state partner describes their own data files/columns
├── utils/
│   ├── preprocess.py                          # Cleans and standardizes names, dates, SSNs, addresses, etc.
│   ├── utils.py                               # Shared helper functions, plus tools to simulate "messy" data for testing
│   └── utils_pprl.py                          # Salting/hashing logic and combined (composite) field building
├── tests/                                     # Automated tests confirming the helper functions work correctly
├── data/                                      # Input/output data storage 
├── results/                                    # Saved benchmark results (CSV files) and Splink results from simulation
├── pyproject.toml / uv.lock                   # Python dependency management (uv)
├── github-setup.md                            # Git/GitHub workflow guide for contributors
└── README.md
```

## File Descriptions 

**`01_generate-salt.py`**
Generates a random secret code called a "salt" and saves it to a local `.env` file. A salt makes hashes much harder to guess or reverse-engineer, and the same salt must be used consistently across a linkage project so that matching values hash to the same result. A trusted third party would run this and share salt keys securely with both agency partners. Run this once before hashing any data:
```bash
python 01_generate-salt.py
```

**`02_apply-pprl-state-ccdf-agency.py`**
This is the script a state agency would run on their own real data. It reads each dataset described in `state_ccdf_agency_data_config.py`, cleans/standardizes the personal information fields (using `utils/preprocess.py`), and then scrambles them into hashes (using `utils/utils_pprl.py`) so the data is safe to share. This step makes sure only the hashed output is saved to `data/state_ccdf_agency_hashed/hashed/` for downstream analysis, and plaintext personal information is not retained.
```bash
python 02_apply-pprl-state-ccdf-agency.py
```

**`state_ccdf_agency_data_config.py`**
***Note:*** This script lives outside of the simulation workflow and is meant to assist state agencies participating in future linkages with preparing their data for linkage.

This is the file a state partner edits to describe their own data without needing to touch any other code. It's a template where you fill in: where your data files live, what your columns are named (mapped to standard names like `first_name`, `dob`, `ssn`), which columns contain sensitive information that must be hashed, and which columns uniquely identify a record so duplicates can be removed. The file itself includes detailed instructions and a table of required standard column names.

**`03_prep-simulation-data.py`**
This script builds simulation data using the public [FEBRL](https://moj-analytical-services.github.io/splink/api_docs/datasets.html) 4a/4b datasets (bundled with Splink) as a stand-in dataset pair for benchmarking. It renames columns to match the project's standard names, preprocesses the data, and optionally hashes it (`--hash` flag). Output is saved under `data/febrl/`.
```bash
python 03_prep-simulation-data.py --hash
```

**`04_splink-linkage.py`**
This script does the actual record matching by training a probabilistic record linkage model using Splink. It loads two hashed datasets, defines blocking rules for feasible groupings of  record to compare as candidate matches, trains a Splink model to learn how much weight to give each match variable, scores every candidate pair, and groups the records that are predicted to be the same person. It saves diagnostic charts, the trained model, and a final crosswalk of linked IDs. The `--scenario` flag selects a `SIMULATION_SCENARIOS` entry from `config.py` at runtime (default: `non_hashed`), this controls which datasets and comparison rules are used for linkage.
```bash
python 04_splink-linkage.py --scenario non_hashed
```
This script also requires a `SIMULATION_PATH` environment variable to be set in your `.env` file (see [Usage](#usage)). An error will be raised at startup if that variable is missing.

**`config.py`**
The technical "settings" file behind the PPRL hashing and Splink linkage scripts. It defines named scenarios so different hashing/matching approaches can be tried without changing code:
- `SIMULATION_SCENARIOS` — which comparison rules and columns `04_splink-linkage.py` should use for a given dataset or scenario name.

**`05_benchmark_computational_requirements.py`**
A performance-testing script to benchmark compute requirements of the linkage pipeline at different dataset sizes. It scales the simulation (FEBRL) data up to a target number of rows, runs the full hashing + linkage pipeline on it, and records how long it took and how much memory it used. Results are saved as CSV files in `results/`.
```bash
python 05_benchmark_computational_requirements.py --size 500000 --scenario non_hashed
```

> Note: Computational benchmark results (timing, CPU, memory) may vary depending on the OS and environment used to run them. The benchmarking code was initially developed on Mac and was later updated to also support Windows for running within the National Secure Data Service's Secure Compute Environment (NSDS SCE), which may result in differences at the result-file level between environments.

**`utils/preprocess.py`**
Shared cleaning functions used before any hashing happens, so that small differences (like "Bob" vs. "BOB " or "04/03/1991" vs. "1991-04-03") don't cause otherwise-matching records to hash differently. It standardizes names, dates of birth, ZIP codes, SSNs, and street addresses, removes duplicate records, and can filter out records missing the minimum information needed for linkage.

**`utils/utils_pprl.py`**
This file contains code to generate hashed data. It generates and stores the secret salt, combines the salt with a value and applies SHA-256 hashing, and builds "composite" hashes that combine several fields together (e.g. first name + last name + date of birth) to make matching more precise.

**`utils/utils.py`**
General-purpose helper functions used across scripts (like managing output folders and finding the latest Splink database file), plus a set of functions that intentionally introduce "noise" into simulation data such as typos, missing values, and swapped name fields. 

**`tests/`**
Automated tests (using `pytest`) that check the "noise" functions in `utils/utils.py` behave correctly and reproducibly. Run with:
```bash
pytest tests/
```

**`data/`**
Where all input and output data files live, organized into subfolders by stage (e.g. `state_ccdf_agency_hashed/`, `febrl/`, `splink-db/`). Only simulated or public data should be committed here.

**`results/`**
Stores CSV output from `05_benchmark_computational_requirements.py`, summarizing runtime and memory usage for each benchmark run. Also contains Splink output results from FEBRL simulation.

## Usage 

### 1. Clone the repository

```bash
git clone <repo-url>
```

### 2. Set up the Python environment
We use [`uv`](https://docs.astral.sh/uv/) to manage Python dependencies. Dependencies are declared in `pyproject.toml` and pinned in `uv.lock`.

**First-time setup** — install `uv`, then create the virtual environment and install all dependencies:

```bash
# Windows
pip install uv
# macOS / Linux
brew install uv
```

```bash
uv sync
```

`uv sync` will automatically create a `.venv/` environment in the project root if one does not exist.

**Activate the environment:**
```bash
# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate
```

**Add a new package** (updates `pyproject.toml` and `uv.lock` automatically):
```bash
uv add package-name
```

**Verify the lockfile is up to date:**
```bash
uv lock --check
```

### 3. Generate a salt

Before hashing any data, the same secret salt key must be generated by a trusted third party, so that it can be prepended to all PII fields in any data used for matching (saved to a local `.env` file, which should never be committed to GitHub):

```bash
python 01_generate-salt.py
```

If you plan to run `04_splink-linkage.py` (the simulation/linkage workflow below), also add a `SIMULATION_PATH` variable to the same `.env` file, pointing to a local folder where run outputs should be saved:
```
SIMULATION_PATH=/path/to/your/output/folder
```

### 4a. Simulation workflow (no real data required)

**Step 1:** Build simulation data and hash it:
```bash
python 03_prep-simulation-data.py # for simulating non-hashed scenario
python 03_prep-simulation-data.py --hash
```
Output is saved to `data/febrl/`.

**Step 2:** Run the linkage model on the simulation data. Requires `SIMULATION_PATH` to be set in your `.env` file:
```bash
python 04_splink-linkage.py --scenario non_hashed
```
Only the DuckDB linkage database is saved locally, under `data/splink-db/final/<scenario>/` (e.g. `data/splink-db/final/non_hashed/`). The trained Splink model, diagnostic charts, and the final crosswalk of linked IDs are saved to `<SIMULATION_PATH>/run_<n>/`.

**Step 3 (optional):** Benchmark how the pipeline performs at larger data sizes:
```bash
python 05_benchmark_computational_requirements.py --size 500000 --scenario non_hashed
```
Results are saved to `results/benchmark_results_<timestamp>.csv`.

### 4b. Real data workflow (state agencies)

***Note:*** This workflow is not part of the simulation excercise and is indicative of how real linkage workflow can be implemented using this codebase. 

**Step 1:** Edit `state_ccdf_agency_data_config.py` to describe your dataset(s) — file locations, column names, and which columns contain sensitive information. The file itself contains detailed step-by-step instructions.

**Step 2:** Run the hashing script:
```bash
python 02_apply-pprl-state-ccdf-agency.py
```
Hashed output with no plaintext personal information is saved to `data/state_ccdf_agency_hashed/hashed/`. 

## AI Disclosure
This codebase and README were reviewed and edited with assistance from Claude Sonnet 5 within GitHub Copilot.