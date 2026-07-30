import argparse
import os
import pyarrow.feather as feather
from datetime import datetime
from state_ccdf_agency_data_config import STATE_CCDF_AGENCY_DATASETS
from utils.preprocess import read_and_prep, get_logger
from utils.utils_pprl import apply_hashing_vectorized


def main():

    parser = argparse.ArgumentParser(description="Apply PPRL hashing to State CCDF Agency datasets.")
    parser.add_argument(
        "--output_dir",
        type=str,
        default="data/state_ccdf_agency_hashed",
        help="Directory to save the hashed outputs.",
    )
    args = parser.parse_args()

    # Create output directory if it doesn't exist
    os.makedirs(args.output_dir, exist_ok=True)

    # Set up logger
    logger = get_logger()

    for dataset_cfg in STATE_CCDF_AGENCY_DATASETS:
        logger.info(f"Processing dataset: {dataset_cfg['dataset_name']}")

        # Read and preprocess the dataset
        df_prep = read_and_prep(dataset_cfg, logger=logger)

        # Apply hashing to the specified columns
        df_hashed = apply_hashing_vectorized(df_prep, dataset_cfg["cols_to_hash"])

        # Save the hashed DataFrame for downstream analysis
        output_directory = args.output_dir if args.output_dir else dataset_cfg.get("dataset_directory", "data")
        hashed_output_dir = os.path.join(output_directory, "hashed")
        os.makedirs(hashed_output_dir, exist_ok=True)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        hashed_filename = f"{dataset_cfg['dataset_name'].lower().replace(' ', '_')}_hashed_{timestamp}.feather"

        feather.write_feather(
            df_hashed,
            os.path.join(hashed_output_dir, hashed_filename),
        )

        logger.info(f"Hashed data saved to: {os.path.join(hashed_output_dir, hashed_filename)}")

if __name__ == "__main__":
    main()



