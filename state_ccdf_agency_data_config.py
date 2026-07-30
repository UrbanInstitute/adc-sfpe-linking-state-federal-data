"""
State CCDF Agency Data Configuration

HOW TO USE THIS FILE
--------------------
This file tells the linkage system where your data files are, what your columns are called,
and which fields contain sensitive information that must be protected before sharing.

Fill in each section below with information about your agency's data. Each dataset you
provide gets its own entry in the STATE_CCDF_AGENCY_DATASETS list.

SETTINGS EXPLAINED
------------------
- dataset_name        : Name of the dataset (e.g., "Family Detail Data").
- dataset_directory   : The folder path where source data files are located.
- source_files        : The name(s) of the data file(s) to use (CSV format).
- col_mapping         : A lookup table that renames your original columns to the standard names the
                        system expects. The format is "Your Column Name": "standard_name".
- cols_to_hash        : A list of column names whose values contain sensitive information. 
                        These columns will be encrypted before any data leaves your
                        agency. Use the standard column names here (after renaming).
- dedup_keys          : Column(s) that together uniquely identify one row. The system uses
                        these to remove duplicate rows before linkage.
- validate_for_linkage: Set to True to have the system check that your data contains the
                        minimum required PII fields before running linkage.

REQUIRED COLUMN NAMES FOR PII FIELDS
-------------------------------------
If your data includes any of the personal information fields listed below, you MUST rename
them to the exact standard names shown. Use the `col_mapping` section to do this.
The system will not recognize PII fields used for linkage unless they have these exact names.

  Standard Name      | What it represents
  -------------------|--------------------------------------------
  first_name         | Person's first (given) name
  middle_name        | Person's middle name
  last_name          | Person's last (family/surname) name
  dob                | Date of birth
  zip                | ZIP or postal code
  ssn                | Social Security Number
  address            | Street address
  first_name_mtph    | (Auto-generated) Phonetic encoding of first name
  last_name_mtph     | (Auto-generated) Phonetic encoding of last name

NOTE: Metaphone column names -- additional variables based on pronunciation, rather than spelling -- follow the 
pattern <original_column_name>_mtph (e.g., first_name_mtph, last_name_mtph) and are generated automatically 
during preprocessing. Include them in `cols_to_hash` if you want them used for linkage.
"""

# Each entry in the following STATE_CCDF_AGENCY_DATASETS list represents a placeholder dataset configuration.
# Update STATE_CCDF_AGENCY_DATASETS with the details of your actual data.
STATE_CCDF_AGENCY_DATASETS = [
    {   
        "dataset_name": "Family Detail Data",
        "dataset_directory": "data/family_detail_data",
        "source_files": [
            "sample_state_ccdf_agency_Family_Data.csv",
        ],
        # Rename your columns to the standard names the system requires.
        # Format: "Your Column Name As It Appears In Your File": "standard_name"
        # For PII fields, the standard name on the right MUST match exactly
        # (see the table at the top of this file).
        "col_mapping": {
            # PII fields (right-hand names must be exact)
            "First Name": "first_name",
            "Last Name": "last_name",
            "Social Security Number": "ssn",
            "Birthdate": "dob",
            # Non-PII fields (rename as needed for your analysis)
            "name_in_original_data": "cleaned_name",
        },
        # List every column that needs to be encrypted before data is shared
        # Use the standard column names here (after renaming in col_mapping above).
        "cols_to_hash": [
            "first_name",
            "last_name",
            "ssn",
            "dob",
            "indiv_id",
            "contact_type",
        ],
        # List the column(s) that uniquely identify one record so duplicates can be removed.
        "dedup_keys": [
            "case_number", 
            "indiv_id"
            ],
        # Set to True to verify your data has the minimum required PII fields before linkage runs.
        "validate_for_linkage": True,
    },
    # Add additional dataset configurations below as needed.
    {
        "dataset_name": "",
        "dataset_directory": "",
        "source_files": [],
        "col_mapping": {},
        "cols_to_hash": [],
        "dedup_keys": None,
        "validate_for_linkage": False,
    },
]
