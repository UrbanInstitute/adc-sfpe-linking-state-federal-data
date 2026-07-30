#############################
# IMPORTS
#############################
import os
import re
from datetime import datetime
import logging
import pandas as pd
import phonetics
from dateutil import parser as dateutil_parser
import pyap

#############################
# COLUMN CONFIGURATION
#############################

######################################
# FIELD-LEVEL PREP FUNCTIONS
######################################

EXPLICIT_DATE_FORMATS = [
        "%Y%m%d",       # 19910403
        "%Y-%m-%d",     # 1991-04-03
        "%Y/%m/%d",     # 1991/04/03
        "%m/%d/%Y",     # 04/03/1991
        "%m-%d-%Y",     # 04-03-1991
        "%d/%m/%Y",     # 03/04/1991
        "%d-%m-%Y",     # 03-04-1991
        "%B %d, %Y",    # April 3, 1991
        "%b %d, %Y",    # Apr 3, 1991
        "%d %B %Y",     # 3 April 1991
        "%d %b %Y",     # 3 Apr 1991
    ]

def prep_name(x: str, logger=None) -> str:
    
    if pd.isnull(x) or str(x).strip() == "":
        return ""
    
    # Transform to uppercase and trim leading/trailing whitespace
    result = x.upper().strip()
    
    # Remove hyphens so hyphenated names are joined (e.g., JOE-SMITH -> JOESMITH)
    result = result.replace("-", "")
    
    # Strip common prefixes
    prefixes = ["MISS ", "MRS. ", "MRS ", "MR. ", "MR "]

    for prefix in prefixes:
        if result.startswith(prefix):
            result = result[len(prefix):].strip()
            break
    
    # Strip common suffixes
    suffixes = [" III", " 1ST", " JR", " JR."]
    for suffix in suffixes:
        if result.endswith(suffix):
            result = result[:-len(suffix)].strip()
            break
    
    # Remove all remaining non-alphabetical and non-whitespace characters
    result = re.sub(r'[^A-Za-z ]', '', result)
    
    # Replace multiple consecutive spaces with single space
    result = re.sub(r' {2,}', ' ', result)
    
    return result.strip()

def prep_dob(x: str, logger: logging.Logger) -> str:
    '''
    Accepts any common DOB format, including but not limited to:
      - 'YYYYMMDD'
      - 'YYYY-MM-DD', 'YYYY/MM/DD'
      - 'MM/DD/YYYY', 'MM-DD-YYYY'
      - 'DD/MM/YYYY', 'DD-MM-YYYY'  (ambiguous; year-first formats preferred)
      - 'Month DD, YYYY' (e.g. 'April 3, 1991')
      - 'DD Month YYYY' (e.g. '3 April 1991')

    Returns:
      - 'YYYYMMDD'
    '''
    if pd.isnull(x) or str(x).strip() == "":
        return ""
    else:
        raw = str(x).strip()

    dt = None

    # Check for known date formats
    for fmt in EXPLICIT_DATE_FORMATS:
        try:
            dt = datetime.strptime(raw, fmt)
            break
        except ValueError:
            continue

    # If explicit formats failed, try flexible dateutil parsing (accounts for time components and other variations)
    if dt is None:
        try:
            dt = dateutil_parser.parse(raw, dayfirst=False)
        except (ValueError, OverflowError):
            logger.warning(f"Failed to parse DOB with dateutil: {x!r}")
            pass
    
    if dt is None:
        logger.warning(f"Unrecognized DOB format: {x!r}")
        return ""
    
    dob_date = dt.date()
    if dob_date.year < 1900 or dob_date > datetime.today().date():
        logger.warning(f"Implausible DOB value: {x!r}")
        return ""

    return dob_date.strftime("%Y%m%d")

def prep_zip(x: str, logger: logging.Logger) -> str:
    if pd.isnull(x) or str(x).strip() == "":
        return ""
    
    s = str(x).strip()

    if not re.fullmatch(r"\d+", s):
        logger.warning(f"Invalid ZIP (non-numeric chars): {x}")
        return ""
    
    return s[:5].zfill(5)

def prep_ssn(x: str, logger: logging.Logger) -> str:

    if pd.isnull(x) or str(x).strip() == "":
        return ""

    # Remove all dashes and spaces
    s = str(x).strip().replace("-", "").replace(" ", "")

    # Validate: must be exactly 9 digits
    if len(s) != 9 or not s.isdigit():
        logger.warning(f"Invalid SSN format: {x}")
        return ""
    
    # Validate: must not be a single digit repeated 9 times
    if re.fullmatch(r'(\d)\1{8}', s):
        logger.warning(f"Invalid SSN: cannot be a single digit repeated (e.g., 111111111): {x}")
        return ""
    
    # Validate: must not begin with unallocated prefix 666 or series 900-999
    if s.startswith('666') or s.startswith('9'):
        logger.warning(f"Invalid SSN: unallocated prefix 666 or series 900-999: {x}")
        return ""
    
    # Validate: must not match known advertisement and documentation placeholders
    if s in ['078051120', '123456789']:
        logger.warning(f"Invalid SSN: known placeholder value: {x}")
        return ""
    
    # Validate: must match structural pattern
    # Area code (first 3 digits) cannot be 000 or 999
    # Group code (middle 2 digits) cannot be 00
    # Serial number (last 4 digits) cannot be 0000
    if not re.fullmatch(r'^(?!000|999)[0-9]{3}(?!00)[0-9]{2}(?!0000)[0-9]{4}$', s):
        logger.warning(f"Invalid SSN: does not match structural requirements: {x}")
        return ""
    
    return s

def prep_metaphone(x: str, logger=None) -> str:
    """Preprocess a name field and return its Metaphone encoding."""
    if pd.isnull(x) or str(x).strip() == "":
        return ""
    
    cleaned = prep_name(x, logger)
    return phonetics.metaphone(cleaned) if cleaned else ""

def prep_generic(x: str, logger=None) -> str:
    """Preprocess a generic text field by stripping whitespace."""
    if pd.isnull(x) or str(x).strip() == "":
        return ""
    
    return str(x).strip()

STREET_TYPE_MAP = {
    # Street types
    r"\bAVENUE\b": "AVE",
    r"\bAVE\.(?=[\s,]|$)": "AVE",
    r"\bSTREET\b": "ST",
    r"\bSTR\b": "ST",
    r"\bST\.(?=[\s,]|$)": "ST",
    r"\bROAD\b": "RD",
    r"\bRD\.(?=[\s,]|$)": "RD",
    r"\bBOULEVARD\b": "BLVD",
    r"\bBLVD\.(?=[\s,]|$)": "BLVD",
    r"\bDRIVE\b": "DR",
    r"\bDR\.(?=[\s,]|$)": "DR",
    r"\bLANE\b": "LN",
    r"\bLN\.(?=[\s,]|$)": "LN",
    r"\bCOURT\b": "CT",
    r"\bCT\.(?=[\s,]|$)": "CT",
    r"\bPLACE\b": "PL",
    r"\bPL\.(?=[\s,]|$)": "PL",
    r"\bCIRCLE\b": "CIR",
    r"\bCIR\.(?=[\s,]|$)": "CIR",
    r"\bTERRACE\b": "TER",
    r"\bTER\.(?=[\s,]|$)": "TER",
    r"\bHIGHWAY\b": "HWY",
    r"\bHWY\.(?=[\s,]|$)": "HWY",
    r"\bPARKWAY\b": "PKWY",
    r"\bPKWY\.(?=[\s,]|$)": "PKWY",
    r"\bTRAIL\b": "TRL",
    r"\bTRL\.(?=[\s,]|$)": "TRL",
    r"\bEXPRESSWAY\b": "EXPY",
    # Directionals
    r"\bNORTH\b": "N",
    r"\bSOUTH\b": "S",
    r"\bEAST\b": "E",
    r"\bWEST\b": "W",
    r"\bNORTHEAST\b": "NE",
    r"\bNORTHWEST\b": "NW",
    r"\bSOUTHEAST\b": "SE",
    r"\bSOUTHWEST\b": "SW",
    r"\bN\.E\.": "NE",
    r"\bN\.W\.": "NW",
    r"\bS\.E\.": "SE",
    r"\bS\.W\.": "SW",
    # Unit designators
    r"\bAPARTMENT\b": "APT",
    r"\bAPT\.(?=[\s,]|$)": "APT",
    r"\bSUITE\b": "STE",
    r"\bSTE\.(?=[\s,]|$)": "STE",
    r"\bP\.O\. BOX\b": "PO BOX",
}

COMPILED_STREET_TYPE_MAP = [
    (re.compile(pattern), replacement)
    for pattern, replacement in STREET_TYPE_MAP.items()
]

def prep_address(x: str, logger=None) -> str:
    """Preprocess an address field by standardizing common street types and directionals."""
    if pd.isnull(x) or str(x).strip() == "":
        return ""
    s = str(x).upper().strip()
    for pattern, replacement in COMPILED_STREET_TYPE_MAP:
        s = pattern.sub(replacement, s)
    
    return s.strip()

# Maps canonical field type names to their prep functions.
PREPROCESSORS = {
    "first_name": prep_name,
    "middle_name": prep_name,
    "last_name": prep_name,
    "dob": prep_dob,
    "zip": prep_zip,
    "ssn": prep_ssn,
    "first_name_mtph": prep_metaphone,
    "last_name_mtph": prep_metaphone,
    "address": prep_address,
}

# Maps substrings found in column names to prep functions.
# Order matters: more specific patterns must come before broader ones.
PREP_PATTERNS = [
    ("mtph", prep_metaphone),
    ("address", prep_address),
    ("name", prep_name),
    ("dob", prep_dob),
    ("zip", prep_zip),
    ("ssn", prep_ssn),
]


######################################
# DATAFRAME-LEVEL PREP FUNCTIONS
######################################

def rename_cols(df: pd.DataFrame, col_mapping: dict) -> pd.DataFrame:
    """Rename columns in the DataFrame based on the provided mapping."""
    return df.rename(columns=col_mapping)

def deduplicate(
    df: pd.DataFrame,
    keys: list[str] | None = None,
) -> pd.DataFrame:
    """
    Deduplicate rows, keeping the row with the most non-null fields per group.

    Groups by `keys` (defaults to DEDUP_KEYS). Within each group, the row
    with the highest count of non-null values is retained.

    Args:
        df: Input DataFrame.
        keys: Columns that define a unique record. Defaults to DEDUP_KEYS.

    Returns:
        Deduplicated DataFrame.
    """

    # Count non-null values per row (excluding key columns)
    non_key_cols = [c for c in df.columns if c not in keys]
    df = df.copy()
    df["_non_null_count"] = df[non_key_cols].notna().sum(axis=1)

    # Sort so the row with the most non-nulls comes first, then drop duplicates
    df = df.sort_values("_non_null_count", ascending=False)
    df = df.drop_duplicates(subset=keys, keep="first")
    df = df.drop(columns=["_non_null_count"]).reset_index(drop=True)

    return df


def clean_prep_address(col: pd.Series) -> pd.Series:
    """Clean address component column by removing punctuation and extra spaces."""
    return (
        col.fillna("")
           .astype(str)
           .str.replace(r'[#.,-]', '', regex=True)
           .str.replace(r' {2,}', ' ', regex=True)
           .str.strip()
    )


def parse_address_field(df: pd.DataFrame, address_col: str) -> pd.DataFrame:
    """Parse an address column into street, city, and zip code columns."""
    # Use `pyap2` to parse address components 
    df["address_col_parsed"] = df[address_col].apply(
        lambda x: (
            pyap.parse(str(x), country="US")
            if pd.notnull(x)
            and str(x).strip() != ""
            else None
        )
    )
    df["address_col_parsed"] = df["address_col_parsed"].apply(lambda x: x[0] if isinstance(x, list) and len(x) > 0 else None)

    df["addr_full_street"] = df[f"address_col_parsed"].apply(lambda x: x.as_dict().get("full_street", "") if x else "")
    df["addr_city"] = df[f"address_col_parsed"].apply(lambda x: x.as_dict().get("city", "") if x else "")
    df["addr_region"] = df[f"address_col_parsed"].apply(lambda x: x.as_dict().get("region1", "") if x else "")
    df["addr_street_name"] = df[f"address_col_parsed"].apply(lambda x: x.as_dict().get("street_name", "") if x else "")
    df["addr_street_number"] = df[f"address_col_parsed"].apply(lambda x: x.as_dict().get("street_number", "") if x else "")
    df["addr_occupancy"] = df[f"address_col_parsed"].apply(lambda x: x.as_dict().get("occupancy", "") if x else "")

    df.drop(columns=[f"address_col_parsed"], inplace=True)

    # Clean and prep the original address column and the parsed components for hashing
    addr_cols = [
        address_col, 
        "addr_full_street", "addr_city", "addr_region",
        "addr_street_name","addr_street_number", "addr_occupancy",
    ]

    df[addr_cols] = df[addr_cols].apply(clean_prep_address)

    return df


def infer_prep_function(col_name: str):
    """
    Infer the preprocessing function for a column based on substring matching.
    If no patterns match, returns the generic prep function.
    """
    for pattern, func in PREP_PATTERNS:
        if pattern in col_name:
            return func
    return prep_generic


def validate_records(row: pd.Series) -> bool:
    """Return True if the row has non-empty first name, last name, and DOB."""
    required = ["first_name", "last_name", "dob"]
    return all(
        pd.notna(row.get(col, "")) and str(row.get(col, "")).strip() != "" 
        for col in required
    )


def apply_preprocessing(
    df: pd.DataFrame, cols_to_hash: list[str], dedup_keys: list[str] | None = None, validate_for_linkage: bool = False
) -> pd.DataFrame:
    """
    Apply preprocessing functions to columns listed in cols_to_hash.

    For each column in cols_to_hash, infers the appropriate prep function
    via substring pattern matching on the column name, then applies it.

    Returns a new DataFrame containing:
      - All columns NOT in cols_to_hash (passed through unchanged)
      - Preprocessed versions of columns in cols_to_hash

    Args:
        df: Input DataFrame.
        cols_to_hash: List of column names that need preprocessing.
        dedup_keys: Optional list of columns to use for deduplication before preprocessing. 
        If None, no deduplication is applied.
        validate_for_linkage: If True, filters out records that don't have the minimum
        required PII fields for linkage after preprocessing.

    Returns:
        New DataFrame with prepped columns replacing originals.
    """
    # Get logger for preprocessing
    logger = get_logger()

    # Deduplicate dataset before preprocessing to retain the most complete record per individual
    if dedup_keys is not None:
        logger.info("Deduplicating records based on keys: %s", dedup_keys)
        df = deduplicate(df, keys=dedup_keys)

    # Apply preprocessing functions to columns that need to be hashed, based on inferred column types from their names
    for col in cols_to_hash:
        # Source column for preprocessing may not be the same as target column for metaphone (e.g., "first_name_mtph" is derived from "first_name")
        source_col = col
        if col not in df.columns:
            if col.endswith("_mtph"):
                source_col = col.replace("_mtph", "")
                if source_col not in df.columns:
                    continue
            else:
                logger.warning(f"Column specified for hashing not found in DataFrame: {col}")
                continue

        prep_func = infer_prep_function(col)

        try:
            logger.info(f"Preprocessing column '{col}'.")
            df[col] = df[source_col].apply(
                lambda x: (
                    prep_func(x, logger)
                )
            )
            if "address" in col:
                logger.info(f"Parsing address components for column '{col}'.")
                df = parse_address_field(df, col)

        except Exception as e:
            logger.error(f"Error preprocessing column '{col}' with function '{prep_func.__name__}': {e}")
            logger.error(f"Ensure column name is one of type: {[p for p, _ in PREP_PATTERNS]} or is a generic text field.")
            raise e

    # After preprocessing, filter out records that don't have the minimum required PII fields for linkage
    if validate_for_linkage:
        logger.info("Validating records for linkage: filtering out records with missing required PII fields...")
        df = df[df.apply(validate_records, axis=1)].reset_index(drop=True)

    return df


def read_and_prep(dataset_cfg: dict, logger: logging.Logger) -> pd.DataFrame:
    """
    Read the datasets from the specified dataset configuration and apply preprocessing to the specified columns.

    Args:
        dataset_cfg: Dictionary containing dataset configuration, including:
            - dataset_directory: Directory where source files are located
            - source_files: List of source file names to read and combine
            - col_mapping: Dictionary mapping original column names to standardized column names
            - cols_to_hash: List of column names to apply preprocessing to for hashing
        logger: Logger object for logging preprocessing steps and warnings.

    Returns:    
        A combined DataFrame containing the preprocessed data from all source files.
    """

    input_path = dataset_cfg["dataset_directory"]
    validate_flag = dataset_cfg.get("validate_for_linkage", False) 
    deduplicate_keys = dataset_cfg.get("dedup_keys", None)

    df_combined = pd.DataFrame()
    for f in dataset_cfg["source_files"]:
        file_path = os.path.join(input_path, f)

        if os.path.exists(file_path):

            logger.info(f"Reading data and applying preprocessing for: {file_path}")
            df = pd.read_csv(file_path)
            df = rename_cols(df, dataset_cfg["col_mapping"])
            df = apply_preprocessing(
                df,
                dataset_cfg["cols_to_hash"],
                dedup_keys=deduplicate_keys,
                validate_for_linkage=validate_flag,
            )
            logger.info(f"Finished preprocessing for: {file_path}")
            df_combined = pd.concat([df_combined, df], ignore_index=True)
        else:
            logger.warning(f"Input file not found, skipping: {file_path}")

    return df_combined


######################################
# LOGGING
######################################

def get_logger():
    """Set up a logger that writes to both console and a file."""
    
    # Create a logger
    logger = logging.getLogger("preprocess")
    logger.setLevel(logging.INFO)

    if not logger.hasHandlers():
        # Get the current date and time for the log filename
        BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        log_filename = os.path.join(BASE_DIR, "logs", f"preprocess_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log")
        os.makedirs(os.path.dirname(log_filename), exist_ok=True)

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

    return logger
