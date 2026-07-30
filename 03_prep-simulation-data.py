from splink import splink_datasets
import os
import pandas as pd
from utils.preprocess import apply_preprocessing
from utils.utils_pprl import apply_hashing_vectorized
import argparse

OUTPUT_DIR = "data/febrl"

COL_MAPPING = {
    "given_name": "first_name",
    "surname": "last_name",
    "postcode": "zip",
    "date_of_birth": "dob",
    "soc_sec_id": "ssn",
    # Unique record identifier
    "rec_id": "unique_id"
}

COLS_TO_HASH = [
    "first_name", "last_name",
    "dob", "zip", "ssn",
    "first_name_mtph", "last_name_mtph",
    "address_1", "address_2", "suburb", "state"
]


def _load_febrl_dataset(df):
    """Load and rename a FEBRL dataset."""
    df.columns = df.columns.str.strip()
    df.rename(columns=COL_MAPPING, inplace=True)
    df["dob"] = pd.to_datetime(df["dob"], errors="coerce")
    # Clean the unique_id column to extract the part matching the format 'rec-<number>'
    df["unique_id"] = df["unique_id"].str.extract(r'(rec-\d+)', expand=False)
    return df


def prep_simulation_data(hash_flag=False):
    """Prepare simulation data for FEBRL datasets.

    Args:
        hash_flag (bool): Whether to apply hashing to the specified columns.

    Returns:
        Tuple[pd.DataFrame, pd.DataFrame]: Preprocessed (and optionally hashed) DataFrames for Splink datasets FEBRL4A and FEBRL4B.
    """
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    df_a = _load_febrl_dataset(splink_datasets.febrl4a)
    df_b = _load_febrl_dataset(splink_datasets.febrl4b)

    df_prep_a = apply_preprocessing(df_a, COLS_TO_HASH)
    df_prep_b = apply_preprocessing(df_b, COLS_TO_HASH)

    if hash_flag:
        print("Applying hashing to specified columns...")
        df_out_a = apply_hashing_vectorized(df_prep_a, COLS_TO_HASH)
        df_out_b = apply_hashing_vectorized(df_prep_b, COLS_TO_HASH)
        subdir, label = "hashed", "Hashed"
        filename_a, filename_b = "febrl4a_hashed.csv", "febrl4b_hashed.csv"
    else:
        df_out_a, df_out_b = df_prep_a, df_prep_b
        subdir, label = "preprocessed", "Preprocessed"
        filename_a, filename_b = "febrl4a_preprocessed.csv", "febrl4b_preprocessed.csv"

    output_dir = os.path.join(OUTPUT_DIR, subdir)
    os.makedirs(output_dir, exist_ok=True)

    for df, filename in [(df_out_a, filename_a), (df_out_b, filename_b)]:
        path = os.path.join(output_dir, filename)
        df.to_csv(path, index=False)
        print(f"{label} data saved to: {path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Prepare simulation data for FEBRL datasets.")
    parser.add_argument("--hash", action="store_true", help="Hash specified columns")
    args = parser.parse_args()

    prep_simulation_data(hash_flag=args.hash)