# Shared utility functions for Python PPRL analysis scripts.
# Import with: from utils import utils_pprl
# Disclaimer: This code was developed with AI assistance using Claude Sonnet 4.5 within GitHub Copilot.

import hashlib
import os
import re
import secrets
import dotenv
import pandas as pd

#############################
# COMPOSITE HASHING SPECS
#############################
# composite_name -> list of (field_name, optional transform)
COMPOSITES = {
    "fnamelnamedob": [
        ("first_name", None),
        ("last_name", None),
        ("dob", None),
    ],
    "fnamelnamedobssn": [
        ("first_name", None),
        ("last_name", None),
        ("dob", None),
        ("ssn", None),
    ],
    "tranposed_dob": [
        ("dob", lambda s: s[:4] + s[6:8] + s[4:6])
    ],
    "dobssn": [
        ("dob", None),
        ("ssn", None),
    ],
    "fnamelnamessn": [
        ("first_name", None),
        ("last_name", None),
        ("ssn", None),
    ],
    "fnamemnamelnamedob":[
        ("first_name", None),
        ("middle_name", None),
        ("last_name", None),
        ("dob", None),
    ],
    "fnamemnamelnamedobzip":[
        ("first_name", None),
        ("middle_name", None),
        ("last_name", None),
        ("zip", None),
    ],
    "fnmp_lnmp_dob":[
        ("first_name_mtph", None),
        ("last_name_mtph", None),
        ("dob", None),
    ],
    "fnmp_lnmp_dob_zip":[
        ("first_name_mtph", None),
        ("last_name_mtph", None),
        ("dob", None),
        ("zip", None),
    ],
    "fname3lname3dob": [
        ("first_name", lambda s: s[:3]),
        ("last_name", lambda s: s[:3]),
        ("dob", None),
    ],
    "fnamelname3dob": [
        ("first_name", None),
        ("last_name", lambda s: s[:3]),
        ("dob", None),
    ],
    "fnamemname1lnamedob": [
        ("first_name", None),
        ("middle_name", lambda s: s[:1] if s else ""),
        ("last_name", None),
        ("dob", None)
    ],
    "fnamemname1lnamezip" :[
        ("first_name", None),
        ("middle_name", lambda s: s[:1] if s else ""),
        ("last_name", None),
        ("zip", None)
    ],
    "fnmp_lname_dob": [
        ("first_name_mtph", None),
        ("last_name", None),
        ("dob", None)
    ],
}

# Used as separators of each field pre-hashing to avoid confusion (e.g. ANNA BELL -> "FNANNALNBELL" vs. "FNANNABELL")
FIELD_IDS = {
    "first_name": "FN",
    "middle_name": "MN",
    "last_name": "LN",
    "dob": "DB",
    "zip": "ZIP",
    "ssn": "SSN",
    "first_name_mtph": "FNMP",
    "last_name_mtph": "LNMP",
}


########################################
# SALTING AND HASHING FUNCTIONS
########################################

def generate_salt(length: int = 32) -> str:
    """
    Generate a cryptographically secure random salt string.
    
    This replicates linkja-crypto's generate_token() function:
    - Generates `length` random bytes using a cryptographically secure pseudo RNG
    - Converts to lowercase hexadecimal string
    
    Args:
        length (int): Number of random bytes to generate (default: 32)
                     Output will be length*2 hex characters
                     
    Returns:
        str: Hexadecimal string of length*2 characters
        
    Example:
        >>> salt = generate_salt(32)
        >>> len(salt)
        64
        >>> salt
        'd71a16753a7a31d6780ce6318a764524'
    
    Notes:
        - Uses secrets.token_bytes() - cryptographically secure
        - Equivalent to OpenSSL's RAND_priv_bytes()
        - 16 bytes (128 bits) → 32 hex characters
        - 32 bytes (256 bits) → 64 hex characters
    """
    # Generate cryptographically secure random bytes
    random_bytes = secrets.token_bytes(length)
    
    # Convert bytes to lowercase hexadecimal string
    # This matches linkja-crypto's bytes_to_hex_string() using "%02x" format
    hex_string = random_bytes.hex()
    
    return hex_string

def hash_with_salt(pii_string: str, salt: str) -> str:

    """
    Hash a PII string with a salt, matching linkja's approach.
    
    This replicates linkja-hashing's HashingStep behavior:
    - Concatenates salt + pii_string
    - Encodes as UTF-8 to represent the string as bytes
    - Applies SHA-256 hash
    - Returns lowercase hexadecimal string
    
    Args:
        pii_string (str): The PII data to hash (e.g., "JOHNSMITHH19900101")
        salt (str): The salt string (hex string from generate_salt())
        
    Returns:
        str: SHA-256 hash as 64-character lowercase hex string
        
    Example:
        >>> salt = "d71a16753a7a31d6780ce6318a764524"
        >>> pii = "JOHNSMITH19900101"
        >>> hash_result = hash_with_salt(pii, salt)
        >>> len(hash_result)
        64
    
    Notes:
        - SHA-256 produces 32 bytes → 64 hex characters
        - Salt is prepended to PII before hashing
        - Matches linkja-crypto's hash_string() behavior
    """
    # Concatenate salt and PII (salt comes first)
    salted_input = salt + pii_string
    
    # Hash using SHA-256
    hash_bytes = hashlib.sha256(salted_input.encode('utf-8')).digest()
    
    # Convert to lowercase hex string (64 characters)
    hash_hex = hash_bytes.hex()
    
    return hash_hex


#############################
# COMPOSITE GENERATION FOR STATE AGENCY DATASETS
#############################


def map_fields_to_cols(cols_to_hash: list[str]) -> dict[str, str]:
    """
    Map canonical composite FIELD_IDS keys to actual column names.

    Missing fields (expected but not found in cols_to_hash) are mapped to None
    and will be skipped when checking composite feasibility.

    Args:
        cols_to_hash: List of actual column names available in the DataFrame.

    Returns:
        Dict mapping canonical field type to actual column name, or None if absent.
        Example: {"first_name": "first_name", "zip": "site_zip",
                  "ssn": None}  ← None means the field was not found in cols_to_hash
    """
    field_id_to_col = {}

    for field_type in FIELD_IDS.keys():
        if field_type in cols_to_hash:
            # Exact match between field_type and column name (e.g. "first_name" matches "first_name")
            field_id_to_col[field_type] = field_type
        else:
            # Non-exact match between field_type and column name (e.g. "zip" matches "site_zip" or whichever is the first col that contains "zip")
            field_id_to_col[field_type] = next((c for c in cols_to_hash if field_type in c), None) 

    return field_id_to_col


def _build_composite_series(df: pd.DataFrame, parts: list, field_map: dict) -> pd.Series:
    """
    Build a composite string Series using column-wise operations.

    Concatenates field ID prefix + column value across all parts of a composite variable, accumulating
    into a single Series. Column transforms (e.g. s[:3]) are applied
    per-column before accumulation.
    """
    composite = None
    for field_type, transform in parts:
        col = field_map[field_type]
        s = df[col]
        # Apply any field-level transform (e.g. truncation) at column level
        if transform is not None:
            s = s.apply(transform)
        # Prepend field ID prefix and accumulate into the composite Series
        piece = FIELD_IDS[field_type] + s
        composite = piece if composite is None else composite + piece
    return composite


def build_composites(df: pd.DataFrame, cols_to_hash: list[str]) -> pd.DataFrame:
    """
    Auto-generate composite columns for all composite fields detected in cols_to_hash.

    Assumes df columns in cols_to_hash are already preprocessed.
    Calls map_fields_to_cols to resolve composite field → column mappings, 
    then builds composite strings column-wise.

    Output column is named "{composite_name}".

    Args:
        df: DataFrame with preprocessed columns.
        cols_to_hash: List of column names to be hashed.
    
    Returns:
        DataFrame with new composite (or composite hash) columns appended.
    """

    df_result = df.copy()

    # Resolve field_type → actual column name for this dataframe.
    # Missing fields are mapped to None by map_fields_to_cols.
    field_map = map_fields_to_cols(cols_to_hash)

    for composite_name, parts in COMPOSITES.items():
        # Skip this composite if any required field is absent (None) for this entity
        required_types = [ft for ft, _ in parts]
        if not all(field_map.get(ft) is not None for ft in required_types):
            continue

        # Build composite strings column-wise (vectorized)
        composite_series = _build_composite_series(df_result, parts, field_map)
        df_result[composite_name] = composite_series

    return df_result


def generate_salt_file(file_path: str = ".env", length: int = 32) -> str:
    """
    Generate a salt and save to a .env file for use across multiple runs.
    
    Args:        
        file_path: Path to the .env file to create (default: ".env")
        length: Number of random bytes for the salt (default: 32, which gives 64 hex characters)
    
    Returns:
        str: The generated salt.
    """
    salt = generate_salt(length=length)  
    
    with open(file_path, "w") as f:
        f.write(f"SECRET_SALT={salt}\n")
    
    print(f"Generated salt saved to {file_path}")
    return salt


def load_salt_from_file(file_path: str = ".env", length: int = 32) -> str:
    """
    Load the salt from the .env file.

    Args:
        file_path: Path to the .env file to read (default: ".env")
        length: Number of random bytes for the salt (default: 32, which gives 64 hex characters)

    Returns:
        str: The loaded salt.
    """
    dotenv.load_dotenv(file_path)
    salt = os.getenv("SECRET_SALT")
    
    # Validate salt exists 
    if salt is None:
        raise ValueError("SECRET_SALT not found in .env file")
    
    # Remove any surrounding quotes and whitespace
    salt = salt.replace('"', '').replace("'", '').strip()
    
    # Validate salt format and length
    if not salt:
        raise ValueError("SECRET_SALT is empty after stripping whitespace")
    
    if not bool(re.match(r"^[0-9a-fA-F]+$", salt)):
        raise ValueError(f"SECRET_SALT must be a valid hexadecimal string, got: {salt}")
    
    if len(salt) != length * 2:  # Each byte is represented by 2 hex characters
        raise ValueError(f"SECRET_SALT must be {length * 2} characters ({length} bytes), got {len(salt)} characters")
   
    return salt        


def apply_hashing_vectorized(df: pd.DataFrame, cols_to_hash: list[str]) -> pd.DataFrame:
    """
    Apply hash creation to a DataFrame with PII fields, using vectorized operations.

    All detected composite columns are salted and hashed with hash_with_salt().
    All individual columns in cols_to_hash are salted and hashed into new
    `{col}_hash` columns, and the original plaintext columns are then dropped.

    Args:
        df: DataFrame with preprocessed PII columns.
        cols_to_hash: List of column names to include in the composite hash
                      and to individually salt and hash.

    Returns:
        DataFrame with composite hash columns and individual `{col}_hash` columns,
        with original plaintext cols_to_hash columns removed.
    """

    # Read salt from file (assumes it was generated and saved by generate_salt_file())
    salt = load_salt_from_file()

    # Build raw composite strings for all feasible composites detected in the DataFrame.
    df_result = build_composites(df, cols_to_hash=cols_to_hash)

    # Identify newly added composite columns (exact match against COMPOSITES keys)
    composite_cols = [col for col in df_result.columns if col in COMPOSITES]

    # Hash all composite columns in place
    for col in composite_cols:
        df_result[col] = df_result[col].apply(lambda x: hash_with_salt(x, salt))

    # Hash each individual col in cols_to_hash, then drop the original plaintext column
    for col in cols_to_hash:
        if col not in df_result.columns:
            continue
        df_result[f"{col}_hash"] = df_result[col].apply(
            lambda x: hash_with_salt(x, salt) if x != "" else ""
        )
        df_result = df_result.drop(columns=[col])

    return df_result
