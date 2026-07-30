########## Imports ##########

import argparse
from dotenv import load_dotenv
import logging
import shutil
from splink import Linker, SettingsCreator, DuckDBAPI, block_on
from splink.exploratory import completeness_chart, profile_columns
from splink.blocking_analysis import cumulative_comparisons_to_be_scored_from_blocking_rules_chart
from config import SIMULATION_SCENARIOS
import pandas as pd
from datetime import datetime
import duckdb
import numpy as np
import os
from utils import utils as u

########## Constants ##########

load_dotenv()
SIMULATION_PATH = os.getenv("SIMULATION_PATH")

CONFIG = SIMULATION_SCENARIOS["non_hashed"]

DB_DIR = os.path.join('data', 'splink-db', CONFIG["db_subdir"]) # Directory to store DuckDB databases for Splink linkage runs; can be reused across runs for faster iteration

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run Splink linkage workflow.")
    parser.add_argument(
        "--scenario",
        type=str,
        default="non_hashed",
        help="Simulation scenario type to run.",
    )
    return parser.parse_args()


def configure_scenario(scenario: str) -> str:
    """
    Sets simulation scenario if scenario argument is passed
    through command line.
    Default scenario is non_hashed.
    """
    global CONFIG, DB_DIR
    CONFIG = SIMULATION_SCENARIOS[scenario]
    DB_DIR = os.path.join("data", "splink-db", CONFIG["db_subdir"])
    return scenario

########## Functions ##########

########## Setup ##########

def create_logger(resource_name='splink_full'):
    '''
    Create a new logger that will store relevant information in a log file. 
   `resource_name` is used to create informatively named log files.
    '''
    # Get the current date and time for the log filename
    log_filename = f"logs/{resource_name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
    os.makedirs(os.path.dirname(log_filename), exist_ok=True)
    
    # Create a logger
    logger = logging.getLogger(resource_name)
    logger.setLevel(logging.INFO)
    
    # Create file handler which logs even debug messages
    fh = logging.FileHandler(log_filename)
    fh.setLevel(logging.INFO)
    
    # Create console handler with a higher log level
    ch = logging.StreamHandler()
    ch.setLevel(logging.INFO)
    
    # Create formatter and add it to the handlers
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    fh.setFormatter(formatter)
    ch.setFormatter(formatter)
    
    # Add the handlers to the logger
    logger.addHandler(fh)
    logger.addHandler(ch)
    
    return logger, log_filename


def set_up_data(logger, reuse_db: bool = False) -> tuple[duckdb.DuckDBPyConnection, DuckDBAPI, pd.DataFrame, pd.DataFrame]:
    """
    Set up the data for Splink linkage by connecting to DuckDB, reading hashed data, and preparing it for linkage.

    Args:
        logger: Logger instance for logging messages.
        reuse_db (bool): Whether to reuse the most recent existing DuckDB database or create a new one.
    """
    
    # Connect to DuckDB and read in the hashed data
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    os.makedirs(DB_DIR, exist_ok=True)

    # Reuse the most recently modified existing splink_*.db when reuse_db=True;
    # otherwise create a new timestamped DB
    if not reuse_db:
        db_path = os.path.join(DB_DIR, f'splink_{timestamp}.db')
    else:
        db_path = u.get_latest_splink_db(DB_DIR)
    
    con = duckdb.connect(database=db_path, read_only=False)
    db_api = DuckDBAPI(con)

    if not reuse_db:

        logger.info(f"Creating new DuckDB at {db_path}")
        # Read in the hashed data
        if CONFIG["file_a"].endswith(".feather"):
            df_a = pd.read_feather(os.path.join(SIMULATION_PATH, CONFIG["file_a"]))
        elif CONFIG["file_a"].endswith(".csv"):
            df_a = pd.read_csv(CONFIG["file_a"],  dtype={"dob": str})
        
        if CONFIG["file_b"].endswith(".feather"):
            df_b = pd.read_feather(os.path.join(SIMULATION_PATH, CONFIG["file_b"]))
        elif CONFIG["file_b"].endswith(".csv"):
            df_b = pd.read_csv(CONFIG["file_b"],  dtype={"dob": str})

        # Keep only the hashed columns for linkage
        df_a_hashed = df_a[[c for c in CONFIG["linkage_cols"] if c in df_a.columns]]
        df_b_hashed = df_b[[c for c in CONFIG["linkage_cols"] if c in df_b.columns]]

        # Persist the hashed data in DuckDB for linkage
        con.register("temp_a", df_a_hashed)
        con.execute("CREATE OR REPLACE TABLE dataset_a AS SELECT * FROM temp_a")

        con.register("temp_b", df_b_hashed)
        con.execute("CREATE OR REPLACE TABLE dataset_b AS SELECT * FROM temp_b")

        tables = con.execute("SHOW TABLES").fetchall()
        table_names = [table[0] for table in tables]
        for name in table_names:
            logger.info(f" - {name}")
    else:
        logger.info(f"Using existing DuckDB at {db_path} with tables:")
        tables = con.execute("SHOW TABLES").fetchall()
        table_names = [table[0] for table in tables]

        required = ['dataset_a', 'dataset_b']
        missing = [t for t in required if t not in table_names]

        if missing:
            logger.error(f"Missing required tables: {', '.join(missing)}")
            raise ValueError(f"Missing required tables in DuckDB: {', '.join(missing)}")

        for name in table_names:
            logger.info(f" - {name}")
        
        # Load the hashed data from DuckDB 
        df_a_hashed = con.execute("SELECT * FROM dataset_a").fetchdf()
        df_b_hashed = con.execute("SELECT * FROM dataset_b").fetchdf()

    return con, db_api, df_a_hashed, df_b_hashed


######### EDA ##########

def run_eda(db_api: DuckDBAPI, logger, run_id) -> None:
    """
    Perform exploratory data analysis (EDA) and save visualizations.

    Args:
        db_api (DuckDBAPI): DuckDBAPI instance for database operations.
        logger: Logger instance for logging messages.
        run_id (str): Unique identifier for the current run.

    """
    logger.info("Running EDA...")
    dataset_a_completeness = completeness_chart("dataset_a", db_api=db_api)
    dataset_b_completeness = completeness_chart("dataset_b", db_api=db_api)
    
    # Save into results directory 
    results_dir = u.get_run_dir(SIMULATION_PATH, run_id, 'splink-results')
    dataset_a_completeness.save(os.path.join(results_dir, 'dataset_a_completeness_full.html'))
    dataset_b_completeness.save(os.path.join(results_dir, 'dataset_b_completeness_full.html'))
    logger.info(f"Completeness charts saved to {results_dir}.")

    dataset_a_cols = profile_columns("dataset_a", db_api=db_api, top_n=10, bottom_n=5)
    dataset_b_cols = profile_columns("dataset_b", db_api=db_api, top_n=10, bottom_n=5)
    dataset_a_cols.save(os.path.join(results_dir, 'dataset_a_cols_full.html'))
    dataset_b_cols.save(os.path.join(results_dir, 'dataset_b_cols_full.html'))
    logger.info("Column profile charts saved.")


######### Blocking analysis ##########

def run_blocking_diagnostics(db_api, logger, run_id) -> None:
    """
    Visualizes blocking rules.

    Args:
        db_api (DuckDBAPI): DuckDBAPI instance for database operations.
        logger: Logger instance for logging messages.
        run_id (str): Unique identifier for the current run.
    """
    
    logger.info("Creating blocking comparisons chart...")
    comparisons_charts = (
            cumulative_comparisons_to_be_scored_from_blocking_rules_chart(
                table_or_tables=["dataset_a", "dataset_b"],
                blocking_rules=CONFIG["blocking_rules"],
                link_type="link_only",
                db_api=db_api,
            )
        )
    results_dir = u.get_run_dir(SIMULATION_PATH, run_id, 'splink-results')
    comparisons_charts.save(os.path.join(results_dir, 'blocking_comparisons_full.html'))        
    logger.info(f"Blocking comparisons chart saved to {results_dir}.")


def run_em_blocking(linker, blocking_vars):
    """
    Helper to run EM training given a specific blocking rule.
    """
    if isinstance(blocking_vars, tuple):
        blocking_rule = block_on(*blocking_vars)
    else:
        blocking_rule = block_on(blocking_vars)
    
    linker.training.estimate_parameters_using_expectation_maximisation(blocking_rule)
    return linker


######### Comparison ###########

def create_comparisons(logger):
    """
    Define comparison rules for Splink.

    Args:
        logger: Logger instance for logging messages.

    Returns:
        list: List of comparison configurations.
    """
    logger.info("Comparison rules created.")
    return CONFIG["comparisons"]


######### Linker ###########

def create_linker(db_api, blocking_rules, comparisons, logger, prior_prob=1e-5):
    """
    Create a Splink linker with specified settings.

    Args:
        db_api (DuckDBAPI): DuckDBAPI instance for database operations.
        blocking_rules (list): List of blocking rules.
        comparisons (list): List of comparison configurations.
        logger: Logger instance for logging messages.
        prior_prob (float): Prior probability of a match.

    Returns:
        Linker: Configured Splink linker.
    """
    logger.info("Creating Splink linker...")
    settings = SettingsCreator(
        link_type='link_only',
        comparisons=comparisons,
        blocking_rules_to_generate_predictions=blocking_rules,
        probability_two_random_records_match=prior_prob,
        retain_intermediate_calculation_columns=True
    )
    linker = Linker(["dataset_a", "dataset_b"], settings=settings, db_api=db_api)
    return linker


def train_linker(linker, logger, max_pairs=1e8, random_seed=234, save=True, run_id=None):
    """
    Train the Splink linker using random sampling and EM algorithm.

    Args:
        linker (Linker): Splink linker instance.
        logger: Logger instance for logging messages.
        max_pairs (int): Maximum pairs for random sampling.
        random_seed (int): Random seed for reproducibility.
        save (bool): Whether to save the trained model.
        run_id (str): Unique identifier for the current run.

    Returns:
        Linker: Trained Splink linker.
    """
    logger.info("Training linker...")
    linker.training.estimate_u_using_random_sampling(max_pairs=max_pairs, seed=random_seed)

    output_dir = u.get_run_dir(SIMULATION_PATH, run_id, 'splink-db')

    if save:
        intermediate_path = os.path.join(output_dir, 'intermediate_model_full.json')
        u.save_splink_model(linker, intermediate_path)
        logger.info(f"Intermediate model saved to {intermediate_path}")

    for blocking_vars in CONFIG["em_blocking_vars"]:
        run_em_blocking(linker, blocking_vars)

    if save:
        trained_path = os.path.join(output_dir, 'trained_model_full.json')
        u.save_splink_model(linker, trained_path)
        logger.info(f"Trained model saved to {trained_path}")

    return linker


def visualize_linker(linker, logger, run_id, save=True):
    """
    Generate and optionally save visualizations for the Splink linker.

    Args:
        linker (Linker): Splink linker instance.
        logger (logging.Logger): Logger instance for logging messages.
        run_id (str): Unique identifier for the current run.
        save (bool): Whether to save the visualizations.

    Returns:
        tuple: Visualizations for match weights, m/u parameters, parameter estimates,
            accuracy analysis, and unlinkables. 
    """
    results_dir = u.get_run_dir(SIMULATION_PATH, run_id, 'splink-results')
    match_weights = m_u_params = param_est = None

    logger.info("Generating model-parameter visualizations...")
    match_weights = linker.visualisations.match_weights_chart()
    m_u_params = linker.visualisations.m_u_parameters_chart()
    param_est = linker.visualisations.parameter_estimate_comparisons_chart()

    logger.info("Generating visualizations using labelled data...")
    linker_eval = linker.evaluation.accuracy_analysis_from_labels_column("unique_id", add_metrics=["f1", "accuracy"])
    unlinkables = linker.evaluation.unlinkables_chart()

    if save:
        match_weights.save(os.path.join(results_dir, 'match_weights_full.html'))
        m_u_params.save(os.path.join(results_dir, 'm_u_params_full.html'))
        param_est.save(os.path.join(results_dir, 'param_estimates_full.html'))
        linker_eval.save(os.path.join(results_dir, 'linker_eval_full.html'))
        unlinkables.save(os.path.join(results_dir, 'unlinkables_full.html'))
        logger.info(f"Linker visualizations saved to {results_dir}.")

    return match_weights, m_u_params, param_est, linker_eval, unlinkables


def load_trained_linker(db_api, logger, run_id, linker_name='trained_model_full.json'):
    """
    Load a trained Splink linker from a JSON file.

    Args:
        db_api (DuckDBAPI): DuckDBAPI instance for database operations.
        logger (logging.Logger): Logger instance for logging messages.
        run_id (str): Unique identifier for the current run.
        linker_name (str): Name of the JSON file containing the trained model.

    Returns:
        Linker: Loaded Splink linker.
    """
    model_path = os.path.join(u.get_run_dir(SIMULATION_PATH, run_id, 'splink-db'), linker_name)
    logger.info(f"Loading trained linker from {model_path}...")
    settings = SettingsCreator.from_path_or_dict(model_path)
    linker = Linker(["dataset_a", "dataset_b"], settings=settings, db_api=db_api)
    return linker


######### Predictions ###########

def make_predictions(linker, logger, run_id, predict_threshold=0.0, match_threshold=0.85, save=False):
    """
    Make predictions and cluster records based on match probabilities.

    Args:
        linker (Linker): Splink linker instance.
        logger (logging.Logger): Logger instance for logging messages.
        run_id (str): Unique identifier for the current run.
        predict_threshold (float): Minimum match probability for predictions.
        match_threshold (float): Threshold for clustering matches.

    Returns:
        tuple: Predictions, clusters, and cluster IDs as DataFrames.
    """
    logger.info(f"Making predictions at {100*predict_threshold}% threshold...")
    link_predictions = linker.inference.predict(threshold_match_probability=predict_threshold)
    logger.info(f"Creating match clusters at {100*match_threshold}% threshold...")
    clusters = linker.clustering.cluster_pairwise_predictions_at_threshold(link_predictions, match_threshold)

    df_clusters = clusters.as_pandas_dataframe()
    df_cluster_ids = df_clusters[['unique_id', 'cluster_id', 'source_dataset']].drop_duplicates()
    if save:
        results_dir = u.get_run_dir(SIMULATION_PATH, run_id, 'processed-data')
        df_cluster_ids.to_csv(os.path.join(results_dir, 'dataset_a_dataset_b_clusters.csv'), index=False)
        logger.info(f"Predictions and clusters saved to {os.path.join(results_dir, 'dataset_a_dataset_b_clusters.csv')}.")
    
    return link_predictions, df_clusters, df_cluster_ids


def create_waterfall(linker, link_predictions, logger, run_id, lower_bound, upper_bound):
    """
    Generate a waterfall chart for predictions within a specified probability range.

    Args:
        linker (Linker): Splink linker instance.
        link_predictions (DuckDBPyRelation): Predictions as a DuckDB relation.
        logger (logging.Logger): Logger instance for logging messages.
        run_id (str): Unique identifier for the current run.
        lower_bound (float): Lower bound of match probability.
        upper_bound (float): Upper bound of match probability.
    """
    logger.info(f"Creating waterfall chart for probabilities between {lower_bound} and {upper_bound}...")
    filtered_relation = (
        link_predictions
        .as_duckdbpyrelation()
        .filter(f"match_probability >= {lower_bound} AND match_probability <= {upper_bound}")
    )
    
    total_records = filtered_relation.aggregate('COUNT(*)').fetchone()[0]
    logger.info(f'{total_records} total records between {lower_bound} and {upper_bound} match probability.')

    limited_records = (
        filtered_relation
        .limit(200)
        .to_df()
        .to_dict(orient='records')
    )
    
    link_waterfall = linker.visualisations.waterfall_chart(limited_records, filter_nulls=False)
    # Save into results directory if available
    results_dir = u.get_run_dir(SIMULATION_PATH, run_id, 'splink-results')
    link_waterfall.save(os.path.join(results_dir, f'link_waterfall_{int(lower_bound*100)}_{int(upper_bound*100)}.html'))


def create_matched_df(dataset_a, dataset_b, df_cluster_ids, logger):
    """
    Create a harmonized DataFrame of matched records.

    Args:
        dataset_a (pd.DataFrame): Dataset A DataFrame.
        dataset_b (pd.DataFrame): Dataset B DataFrame.
        df_cluster_ids (pd.DataFrame): Cluster IDs DataFrame.
        logger (logging.Logger): Logger instance for logging messages.

    Returns:
        pd.DataFrame: Harmonized DataFrame of matched records.
    """
    logger.info("Creating harmonized DataFrame of matched records...")

    # Drop rows with missing cluster_id so NaNs don't interfere with the merge
    df_cluster_ids = df_cluster_ids.dropna(subset=['cluster_id'])

    # Ensure cluster_id is a string in df_cluster_ids
    df_cluster_ids['cluster_id'] = df_cluster_ids['cluster_id'].astype(str)

    # Merge cluster IDs with dataset A and B, scoped by source_dataset to avoid
    # cross-dataset unique_id collisions (e.g. both datasets share "rec-1" after trimming)
    df_cluster_ids_a = df_cluster_ids[df_cluster_ids['source_dataset'] == '__splink__input_table_0'][['unique_id', 'cluster_id']]
    df_cluster_ids_b = df_cluster_ids[df_cluster_ids['source_dataset'] == '__splink__input_table_1'][['unique_id', 'cluster_id']]
    dataset_a_harm = pd.merge(dataset_a, df_cluster_ids_a, on='unique_id', how='left')
    dataset_b_harm = pd.merge(dataset_b, df_cluster_ids_b, on='unique_id', how='left')

    # Ensure cluster_id is a string in both DataFrames before merging
    dataset_a_harm['cluster_id'] = dataset_a_harm['cluster_id'].astype("string")
    dataset_b_harm['cluster_id'] = dataset_b_harm['cluster_id'].astype("string")

    # Merge DataFrames on cluster_id
    harmonized_df = pd.merge(dataset_a_harm, dataset_b_harm, on='cluster_id', how='outer')

    # Log the number of rows on each side and total clusters
    dataset_a_rows = len(dataset_a_harm)
    dataset_b_rows = len(dataset_b_harm)
    total_clusters = harmonized_df['cluster_id'].nunique()
    logger.info(f"Number of rows in Dataset A DataFrame: {dataset_a_rows}")
    logger.info(f"Number of rows in Dataset B DataFrame: {dataset_b_rows}")
    logger.info(f"Total unique clusters: {total_clusters}")

    # Rename columns for clarity
    harmonized_df = harmonized_df[['unique_id_x', 'unique_id_y', 'cluster_id']].rename(columns={
        'unique_id_x': 'unique_id_dataset_a',
        'unique_id_y': 'unique_id_dataset_b',
        'cluster_id': 'harmonized_id'
    })

    return harmonized_df


########## Workflow ##########


def run_entire_workflow(
    reuse_db_flag=False,
    eda_flag=False,
    run_diagnostics=True,
    train=False,
    predict=True,
    export=False,
    match_threshold=0.85,
    run_id=None,
    linker_run_id=None,
):
    """
    Run the Splink workflow with flexible execution modes.

    Args:
        reuse_db_flag (bool): Whether to reuse the most recent existing DuckDB database or create a new one.
        eda_flag (bool): Whether to run exploratory data analysis (EDA).
        run_diagnostics (bool): Whether to run diagnostics such as blocking analysis and visualizations.
        train (bool): Whether to train a new linker or load an existing trained model.
        predict (bool): Whether to make predictions and create a harmonized DataFrame.
        export (bool): Whether to export the harmonized DataFrame to a file.
        match_threshold (float): Threshold for clustering matches.
        run_id (str): Unique identifier for the current run.
        linker_run_id (str): Unique identifier for the trained linker run to load for prediction.
    Returns:
        tuple: (df_dataset_a_hashed, df_dataset_b_hashed, df_cluster_ids, harmonized_df).
            Values are None for objects not computed (e.g., when predict=False).
    """
    # Set up logging
    logger, log_filename = create_logger('splink_full')

    # Set up data
    con, db_api, df_dataset_a_hashed, df_dataset_b_hashed = set_up_data(logger, reuse_db=reuse_db_flag)

    if eda_flag:
        run_eda(db_api, logger, run_id)

    # Run blocking diagnostics during training OR before training or prediction to inform blocking rule decisions
    if run_diagnostics and not (predict and not train):
        run_blocking_diagnostics(db_api, logger, run_id)

    # Only create/load a linker when training or predicting
    linker = None
    df_cluster_ids = None
    harmonized_df = None

    if train:
        # Create comparison rules
        comparisons = create_comparisons(logger)
        # Create linker
        linker = create_linker(db_api, CONFIG["blocking_rules"], comparisons, logger)
        # Train linker
        linker = train_linker(linker, logger, run_id=run_id)

        if run_diagnostics:
            # Visualize linker (all charts, since we just trained)
            visualize_linker(linker, logger, run_id)

    if predict:
        if linker is None:
            # Load trained linker
            linker = load_trained_linker(db_api, logger, run_id=linker_run_id)
            if run_diagnostics:
                visualize_linker(linker, logger, run_id)

        # Make predictions
        link_predictions, df_clusters, df_cluster_ids = make_predictions(linker, logger, run_id, match_threshold=match_threshold)

        # Create waterfall charts for different thresholds
        if run_diagnostics:
            for i in np.arange(0, 1, 0.1):
                create_waterfall(linker, link_predictions, logger, run_id, lower_bound=i, upper_bound=i+0.1)

        # Create harmonized DataFrame of matched records
        harmonized_df = create_matched_df(df_dataset_a_hashed, df_dataset_b_hashed, df_cluster_ids, logger)

        if export:
            output_dir = u.get_run_dir(SIMULATION_PATH, run_id, 'processed-data')
            harmonized_df.to_csv(os.path.join(output_dir, 'splink_harmonized_data.csv'))
            logger.info(f"Harmonized DataFrame saved to {os.path.join(output_dir, 'splink_harmonized_data.csv')}")

    # Close the DuckDB connection
    con.close()

    # Copy log file into the run folder
    if run_id and SIMULATION_PATH:
        run_log_dir = u.get_run_dir(SIMULATION_PATH, run_id)
        for handler in logger.handlers:
            if isinstance(handler, logging.FileHandler):
                handler.flush()
        shutil.copy2(log_filename, os.path.join(run_log_dir, os.path.basename(log_filename)))
        logger.info(f"Log file copied to {run_log_dir}")

    # Return just for diagnostic purposes
    return df_dataset_a_hashed, df_dataset_b_hashed, df_cluster_ids, harmonized_df


if __name__ == "__main__":
    args = parse_args()
    scenario_key = configure_scenario(args.scenario)

    if not SIMULATION_PATH:
        raise EnvironmentError("SIMULATION_PATH is not set. Check your .env file.")

    # Get a unique run ID for this execution
    run_id = u.get_next_run_id(SIMULATION_PATH)

    print(f"Starting Splink workflow with run ID: {run_id} (scenario: {scenario_key})")

    df_dataset_a_hashed, df_dataset_b_hashed, df_cluster_ids, harmonized_df = run_entire_workflow(
        reuse_db_flag=False,
        eda_flag=True,
        run_diagnostics=True,
        train=True,
        predict=True,
        export=True,
        match_threshold=0.85,
        run_id=run_id,
        linker_run_id=None, # Set to a previous run_id to load an existing trained linker for prediction
    )
    print("Splink workflow completed.")
