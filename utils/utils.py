# Shared utility functions for Python analysis scripts.
# Import with: from utils import utils
# Disclaimer: This code was developed with AI assistance using Claude Sonnet 4.5 within GitHub Copilot.

import os
import re
import pandas as pd
import numpy as np

#############################
# LINKAGE HELPER FUNCTIONS
#############################

def get_latest_splink_db(db_dir: str) -> str:
    """
    Get the most recently modified splink_*.db file from the specified directory.
    
    Args:
        db_dir (str): Directory to search for splink_*.db files

    Returns:
        str: Path to the most recently modified splink_*.db file
    """
    db_files = [f for f in os.listdir(db_dir) if re.match(r"splink_\d{8}_\d{6}\.db", f)]
    if not db_files:
        raise FileNotFoundError(f"No splink_*.db files found in {db_dir}")
    
    db_files.sort(reverse=True)
    return os.path.join(db_dir, db_files[0])


def get_run_dir(base_path: str, run_id: str, *subdirs: str) -> str:
    """
    Build a path under <base_path>/<run_id>/[subdirs...] and ensure it exists.

    Args:
        base_path (str): Root output directory (e.g. BOX_SIMULATION_PATH).
        run_id (str): Run identifier (e.g. 'run_1').
        *subdirs (str): Optional subdirectory segments (e.g. 'splink-results').

    Returns:
        str: The resolved directory path (guaranteed to exist).
    """
    path = os.path.join(base_path, run_id, *subdirs)
    os.makedirs(path, exist_ok=True)
    return path


def get_next_run_id(output_dir) -> str:
    """
    Generate a unique run ID based on the number of runs executed.
    
    Args:
        output_dir (str): Directory to search for existing run IDs

    Returns:
        str: Run ID in the format 'run_n' where n is the next run number
    """
    run_files = [f for f in os.listdir(output_dir) if re.match(r"run_\d+", f)]
    if not run_files:
        return "run_1"
    
    run_numbers = [int(re.search(r"run_(\d+)", f).group(1)) for f in run_files]
    next_run_number = max(run_numbers) + 1
    return f"run_{next_run_number}"


def save_splink_model(linker, filename="models/splink_model.json", overwrite=True):
    linker.misc.save_model_to_json(filename, overwrite=overwrite)

#############################
# NOISE FUNCTIONS
#############################

def _get_idx(len_df, proportion):
    """
    Receives a DataFrame and randomly selects which indices to modify using the
    proportion. Returns the list of indices of randomly selected records to modify.
    Used as a helper function by the other noise functions.

    Args:
        len_df (int): Number of records in DataFrame.
        proportion (float): Proportion of records to modify

    Returns:
        list of integers

    Example:
        >>> res = _get_idx(len(df), 0.2)
        >>> res
        [8, 48, 3, 36, 0, 10, 24, 4, 18, 13...]
    """
    # Calculate num and idx of records to modify
    n_modify = int(len_df * proportion)
    indices_to_modify = np.random.choice(len_df, size=n_modify, replace=False).tolist()
    return indices_to_modify


def _validate_proportion(proportion):
    """
    Noise helper function to check whether a proportion is valid.
    Proportion must be between 0 and 1 inclusive.
    
    Args:
        proportion (float)

    Returns:
        None
    
    Example:
        >>> _validate_proportion(2)
        AssertionError: Invalid proportion provided: 2
        >>> _validate_proportion(0.1)
    """
    if not 0 <= proportion <= 1:
        raise AssertionError(f"Invalid proportion provided: {proportion}")


def _validate_string_cols(df, target_cols):
    """
    Noise helper function to check column type.
    Raises TypeError if column is not string type.

    Args:
        df (pd.DataFrame): dataframe of records
        target_cols (list of strings): list of column names

    Returns:
        None

    Example:
        >>> _validate_string_cols(df, ["first_name", "birth_year"])
        False
    """
    for col_name in target_cols:
        if df[col_name].dtype != "string":
            raise TypeError(f"Provided target col {col_name} not a valid string type.")


def _get_string_cols(df):
    """
    Noise helper function to find and return columns of type string
    in the provided df. Raises AssertionError if no string columns are found.

    Also checks whether columns of object dtype are strings by dropping
    any null values and manually confirming whether values are string types.

    Args:
        df (pd.DataFrame): dataframe of records

    Returns:
        list of string col names, or raises an AssertionError
    
    Example:
        >>> target_cols = _get_string_cols(df)
        >>> target_cols
        ["first_name", "middle_name", "last_name", ...]

        >>> target_cols = _get_string_cols(df)
        AssertionError: No string type cols found in dataframe

    """
    target_cols = []

    for col in df.columns:
        s = df[col]

        # Native pandas string dtype (StringDtype)
        if str(s.dtype) == "str":
            target_cols.append(col)
            continue

        # For object dtype: include only if non-null values are all Python str
        if s.dtype == "object":
            non_null = s.dropna()
            if not non_null.empty and non_null.map(lambda v: isinstance(v, str)).all():
                target_cols.append(col)

    if not target_cols:
        raise AssertionError("No string type cols found in dataframe")
    return target_cols


def add_missingness_noise(df, proportion, target_cols=[]):
    """
    Randomly select rows to convert to empty strings to simulate missingness noise,
    or when some cells contain empty strings instead of values ("").

    If no target columns are provided, randomly apply missingness to all string cols.
    Columns must be of type string, not object.

    Args:
        df (pd.DataFrame): DataFrame to be modified in place
        proportion (float): Proportion of records to modify
        target_cols (list), optional: List of column names.

    Returns:
        pd.DataFrame modified in place.

    Example:
        >>> modified_df = add_missingness_noise(df, 0.2, ["first_name", "last_name"])
    """
    # Validate proportion
    _validate_proportion(proportion)

    # Validate target_cols, or retrieve string col names
    if target_cols:
        _validate_string_cols(df, target_cols)
    else:
        target_cols = _get_string_cols(df)

    # Get number and indices of rows to modify
    target_indices = _get_idx(len(df), proportion)
    skipped = 0

    print("Adding missingness noise")
    for idx in target_indices:
        # Choose a column name at random
        target_col = np.random.choice(target_cols)

        # Skip nan values
        if pd.isna(df.loc[idx, target_col]):
            skipped += 1
            continue
        df.loc[idx, target_col] = ""
    print(f"{len(target_indices) - skipped} records modified, {skipped} records skipped.")
    return df


def add_proximity_typos(df, proportion, target_cols=None):
    """
    Randomly select rows to convert to empty strings to simulate proximity
    typos (ex: "Orange" becomes "Orsnge"). For each letter, a key that is 
    adjacent to the letter on the QWERTY keyboard is randomly selected and 
    replaces the letter. In other words, the letter "r" could be randomly replaced
    with "e", "d", "f", or "t". The case of the original letter is preserved.

    If no target_cols are provided, randomly apply typos to all string cols.
    Columns must be of type string, not object.
    
    Args:
        df (pd.DataFrame): DataFrame to be modified in place
        proportion (float): Proportion of records to modify
        target_cols (list), optional: List of column names.
    
    Returns:
        modified DataFrame

    Example:
        >>> modified_df = add_proximity_noise(df, 0.2, ["first_name", "race_eth"])
    
    Notes:
        Assumptions made about strings:
            - All strings are one case (either upper or lower)
            - All leading or trailing whitespace is trimmed
            - Only some punctuation / whitespace characters are allowed
    """
    # Validate proportion
    _validate_proportion(proportion)

    # Validate target_cols, or retrieve string col names
    if target_cols:
        _validate_string_cols(df, target_cols)
    else:
        target_cols = _get_string_cols(df)

    # Get number and indices of rows to modify
    target_indices = _get_idx(len(df), proportion)
    skipped = 0
    qwerty_neighbors = {
        'a': 'qwsz', 'b': 'vghn', 'c': 'xdfv', 'd': 'serfxc', 'e': 'wrds',
        'f': 'drtgcv', 'g': 'ftyhvb', 'h': 'gyujbn', 'i': 'uokj', 'j': 'huikmn',
        'k': 'jiolm', 'l': 'kop', 'm': 'njk', 'n': 'bhjm', 'o': 'iplk', 'p': 'ol',
        'q': 'wsa', 'r': 'etdf', 's': 'awedxz', 't': 'rygf', 'u': 'yijh', 'v': 'cfgb',
        'w': 'qesa', 'x': 'zsdc', 'y': 'tuhg', 'z': 'xsa',
        '0': '9', '1': '2', '2': '13', '3': '24', '4': '35', '5': '46',
        '6': '57', '7': '68', '8': '79', '9': '80',
    }

    print("Adding proximity typo noise")
    for idx in target_indices:
        # Choose a column name at random
        target_col = np.random.choice(target_cols)

        # Retrieve value at idx
        val = df.loc[idx, target_col]
        if pd.isna(val) or str(val).isspace() or not val: # Ignores blank and nan values
            skipped += 1
            continue

        # Select letter at random and replace with neighbor
        # Use for loop so while loop doesn't go on indefinitely
        for _ in range(len(val)):
            val_idx = np.random.randint(0, len(val))
            letter = val[val_idx]
            if letter.isalnum():
                break
        if not letter.isalnum(): # Give up and move to next one if can't find alnum
            skipped += 1
            continue
        new_letter = np.random.choice(list(qwerty_neighbors[letter.lower()]))

        # Match the case of the original
        if letter.isupper():
            new_letter = new_letter.upper()

        val = f"{val[:val_idx]}{new_letter}{val[val_idx + 1:]}"
        df.loc[idx, target_col] = val

    print(f"{len(target_indices) - skipped} records modified, {skipped} records skipped.")
    return df


def add_removal_typos(df, proportion, target_cols=None):
    """
    Introduce removal typos by deleting characters at random from randomly
    selected rows (Ex: "Orange" because "Ornge").

    If no target_cols are provided, removal typos will be introduced
    to any col of type string.

    Args:
        df (pd.DataFrame): DataFrame to be modified in place
        proportion (float): Proportion of records to modify
        target_cols (list), optional: List of column names.

    Returns:
        modified DataFrame

    Example:
        >>> modified_df = add_removal_typos(df, 0.2, ["first_name", "race_eth"])
    """
    # Validate proportion
    _validate_proportion(proportion)

    # Validate target_cols, or retrieve string col names
    if target_cols:
        _validate_string_cols(df, target_cols)
    else:
        target_cols = _get_string_cols(df)

    # Calculate num and idx of records to modify
    indices_to_modify = _get_idx(len(df), proportion)
    skipped = 0

    print("Adding removal typo noise")
    for idx in indices_to_modify:
        # Choose a column name at random
        target_col = np.random.choice(target_cols)
        val = df.loc[idx, target_col]

        # Skip if nan value
        if pd.isna(val) or str(val).isspace() or not val: # Ignores blank and nan values
            skipped += 1
            continue

        # Select letter at random and remove it
        # Use for loop so while loop doesn't go on indefinitely
        for _ in range(len(val)):
            val_idx = np.random.randint(0, len(val))
            letter = val[val_idx]
            if letter.isalnum():
                break
        if not letter.isalnum(): # Give up and move to next one if can't find alnum
            skipped += 1
            continue

        df.loc[idx, target_col] = f"{val[:val_idx]}{val[val_idx + 1:]}"

    print(f"{len(indices_to_modify) - skipped} records modified, {skipped} records skipped.")
    return df


def add_transposition_typos(df, proportion, target_cols=None):
    """
    Introduces transposition typos (ex: "The Urban Institute" becomes "Teh Urban Institute")
    by randomly selecting an index position in a string and switching it with the one before
    or after it.

    If no target_cols are provided, transposition typos will be applied randomly to 
    any col of type string.

    If the randomly selected index position is 0, switch with the character following it.
    If the randomly selected index position is len(val)-1, switch with the character preceding it.
    Otherwise, randomly choose to switch between the preceding and following character.

    Args:
        df (pd.DataFrame): DataFrame of records
        proportion (float): Proportion of records to modify
        target_cols (list), optional: List of column names

    Returns:
        modified DataFrame
    
    Example:
        add_transposition_typos(df, 0.2, ["first_name", "last_name"])
    """
    # Validate proportion
    _validate_proportion(proportion)

    # Validate target_cols, or retrieve string col names
    if target_cols:
        _validate_string_cols(df, target_cols)
    else:
        target_cols = _get_string_cols(df)

    # Calculate num and idx of records to modify
    indices_to_modify = _get_idx(len(df), proportion)
    skipped = 0

    print("Adding transposition typo noise")
    for idx in indices_to_modify:
        # Choose a column name at random
        target_col = np.random.choice(target_cols)
        val = df.loc[idx, target_col]

        # Skip if nan value
        if pd.isna(val) or str(val).isspace() or not val: # Ignores blank and nan values
            skipped += 1
            continue

        # Skip if only one char
        if len(val) <= 1:
            skipped += 1
            continue

        # Select letter at random
        # Then randomly choose whether to switch with letter before or after
        val_idx = np.random.randint(0, len(val))
        if val_idx == 0:
            switch_pos = 1
        elif val_idx == len(val) - 1:
            switch_pos = -1
        else:
            switch_pos = np.random.choice([1, -1])

        # Switch chars
        list_val = list(val)
        list_val[val_idx], list_val[val_idx + switch_pos] = list_val[val_idx + switch_pos], list_val[val_idx]

        df.loc[idx, target_col] = "".join(list_val)

    print(f"{len(indices_to_modify) - skipped} records modified, {skipped} records skipped.")
    return df

def add_concatenation_noise(df, proportion, cols_to_concat):
    """
    Select a set of columns at random from cols_to_concat and concatenate values
    from rows selected at random.

    Columns must be strings, and function will concatenate values to the first column in tuple.
    The second column in tuple will be left blank.

    Args:
        df (pd.DataFrame): DataFrame of records
        proportion (float): Proportion of records to modify
        cols_to_concat (list[(str, str)]): List of tuples containing cols to concatenate

    Returns:
        modified DataFrame

    Example:
        >>> add_concatenation_noise(df, 0.2, [("first_name", "last_name"), ("middle_name", "last_name")])
    """

    # Validate proportion
    _validate_proportion(proportion)

    # Validate col types
    unpacked_cols = [col for pair in cols_to_concat for col in pair]
    _validate_string_cols(df, unpacked_cols)

    # Calculate num and idx of records to modify
    indices_to_modify = _get_idx(len(df), proportion)
    skipped = 0

    print("Adding concatenation noise")
    for idx in indices_to_modify:
        col_pair = cols_to_concat[np.random.randint(0, len(cols_to_concat))]

        # Skip if nan value
        if pd.isna(df.loc[idx, col_pair[0]]) or pd.isna(df.loc[idx, col_pair[1]]):
            skipped += 1
            continue

        # Concat vals
        joined_val = f"{df.loc[idx, col_pair[0]]}{df.loc[idx, col_pair[1]]}" 

        # Modify vals in place
        df.loc[idx, col_pair[0]] = joined_val
        df.loc[idx, col_pair[1]] = ""
    
    print(f"{len(indices_to_modify) - skipped} records modified, {skipped} records skipped.")
    return df


#############################
# EVALUATION FUNCTIONS
#############################

def calculate_febrl_eval_metrics(df_harm):
    """
    Calculate evaluation metrics for the harmonized DataFrame.

    Args:
        df_harm (pd.DataFrame): Harmonized DataFrame with columns 'unique_id_dataset_a' and 'unique_id_dataset_b'.

    Returns:
        dict: Dictionary containing precision, recall, and F1 score.
    """

    # Consider prediction to be true positive if unique_id values match in linked datasets a and b
    tp = ((df_harm["unique_id_dataset_a"] == df_harm["unique_id_dataset_b"]) & df_harm["unique_id_dataset_b"].notna()).sum()
    # Consider prediction to be false positive if unique_id value in dataset a is linked to a non-matching unique_id in dataset b
    fp = ((df_harm["unique_id_dataset_a"] != df_harm["unique_id_dataset_b"]) & df_harm["unique_id_dataset_a"].notna() & df_harm["unique_id_dataset_b"].notna()).sum()
    # Consider prediction to be false negative if unique_id value in dataset a does not have a corresponding linked value in dataset b
    fn = (df_harm["unique_id_dataset_a"].notna() & df_harm["unique_id_dataset_b"].isna()).sum()

    precision = tp/(tp + fp) if (tp + fp) > 0 else 0
    recall = tp/5000 # FEBRL dataset a has 5000 records, so recall is calculated as tp / total actual positives
    f1 = 2 * (precision * recall) / (precision + recall) if (precision + recall) > 0 else 0

    return {"tp": tp, "fp": fp, "fn": fn, "precision": precision, "recall": recall, "f1": f1}