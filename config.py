"""
Splink linkage configuration scenarios.
        
SIMULATION_SCENARIOS defines blocking/comparison scenarios for output of 03_prep-simulation-data.py (or 02_apply-pprl-state-ccdf-agency.py).

Each scenario is a dict with the following keys:
    db_subdir       - subdirectory under data/splink-db/ for DuckDB files
    file_a          - path to first dataset CSV file
    file_b          - path to second dataset CSV file
    linkage_cols    - columns to keep from source data for linkage
    blocking_rules  - SQL strings used to generate candidate pairs
    comparisons     - list of splink comparison objects
    em_blocking_vars- list of tuples passed to block_on() for EM training
"""

import splink.comparison_library as cl
from splink import block_on

# ------------------------------------------------------------------
# Simulation linkage configuration scenarios (used by 04_splink-linkage.py)
# ------------------------------------------------------------------
SIMULATION_SCENARIOS = {
    # ------------------------------------------------------------------
    # 1. Non-hashed (cleartext PII)
    #    Raw PII columns are used directly. Intended for development /
    #    ground-truth validation only. Never use with real PII in production.
    # ------------------------------------------------------------------
    "non_hashed": {
        "db_subdir": "final/non_hashed",
        "file_a": "data/febrl/preprocessed/febrl4a_preprocessed.csv",
        "file_b": "data/febrl/preprocessed/febrl4b_preprocessed.csv",
        "linkage_cols": [
            "unique_id",
            "first_name",
            "last_name",
            "dob",
            "zip",
            "ssn",
            "address_1",
            "address_2",
            "suburb",
            "state",
        ],
        "blocking_rules": [
            block_on("first_name", "last_name"),
            "l.first_name = r.last_name and l.last_name = r.first_name",
            block_on("dob"),
            block_on("ssn"),
            block_on("state", "address_1"),
            block_on("address_1", "address_2"),
            block_on("zip"),
        ],
        "comparisons": [
            # first name comparison
            cl.NameComparison("first_name", jaro_winkler_thresholds=[0.92]).configure(
                term_frequency_adjustments=True
            ),
            # last name comaprisons
            {
                "output_column_name": "last_name",
                "comparison_levels": [
                    {
                        "sql_condition": "last_name_l IS NULL AND last_name_r IS NULL",
                        "label_for_charts": "Null",
                        "is_null_level": True,
                    },
                    {
                        "sql_condition": "last_name_l = last_name_r",
                        "label_for_charts": "Exact match",
                        "tf_adjustment_column": "last_name",
                    },
                    {
                        "sql_condition": "jaro_winkler_similarity(last_name_l, last_name_r) > 0.92",
                        "label_for_charts": "Jaro-Winkler > 0.92",
                    },
                    {
                        "sql_condition": "jaro_winkler_similarity(last_name_l, last_name_r) > 0.85",
                        "label_for_charts": "Jaro-Winkler > 0.85",
                    },
                    {
                        "sql_condition": "ELSE",
                        "label_for_charts": "All other comparisons",
                    },
                ],
            },
            # first and last name switched
            {
                "output_column_name": "swapped_last_name",
                "comparison_levels": [
                    {
                        "sql_condition": "first_name_l IS NULL AND first_name_r IS NULL",
                        "label_for_charts": "Null",
                        "is_null_level": True,
                    },
                    {
                        "sql_condition": "first_name_l = last_name_r AND last_name_l = first_name_r",
                        "label_for_charts": "Names swapped (first/last reversed)",
                        "m_probability": 0.01,
                        "fix_m_probability": True,
                    },
                    {
                        "sql_condition": "ELSE",
                        "label_for_charts": "All other comparisons",
                    },
                ],
            },
            # date of birth comparisons
            cl.DateOfBirthComparison(
                "dob",
                input_is_string=True,
                datetime_format="%Y%m%d",
                invalid_dates_as_null=True,
            ),
            # zip code comparison
            cl.ExactMatch("zip").configure(term_frequency_adjustments=True),
            # address component comparisons
            {
                "output_column_name": "address_1",
                "comparison_levels": [
                    {
                        "sql_condition": "address_1_l IS NULL AND address_1_r IS NULL",
                        "label_for_charts": "Null",
                        "is_null_level": True,
                    },
                    {
                        "sql_condition": "address_1_l = address_1_r",
                        "label_for_charts": "Exact match",
                        "tf_adjustment_column": "address_1",
                    },
                    {
                        "sql_condition": "jaro_winkler_similarity(address_1_l, address_1_r) > 0.9",
                        "label_for_charts": "Jaro-Winkler > 0.9",
                    },
                    {
                        "sql_condition": "ELSE",
                        "label_for_charts": "All other comparisons",
                    },
                ],
            },
            {
                "output_column_name": "address_2",
                "comparison_levels": [
                    {
                        "sql_condition": "address_2_l IS NULL AND address_2_r IS NULL",
                        "label_for_charts": "Null",
                        "is_null_level": True,
                    },
                    {
                        "sql_condition": "address_2_l = address_2_r",
                        "label_for_charts": "Exact match",
                        "tf_adjustment_column": "address_2",
                    },
                    {
                        "sql_condition": "jaro_winkler_similarity(address_2_l, address_2_r) > 0.9",
                        "label_for_charts": "Jaro-Winkler > 0.9",
                    },
                    {
                        "sql_condition": "ELSE",
                        "label_for_charts": "All other comparisons",
                    },
                ],
            },
            {
                "output_column_name": "suburb",
                "comparison_levels": [
                    {
                        "sql_condition": "suburb_l IS NULL AND suburb_r IS NULL",
                        "label_for_charts": "Null",
                        "is_null_level": True,
                    },
                    {
                        "sql_condition": "suburb_l = suburb_r",
                        "label_for_charts": "Exact match",
                        "tf_adjustment_column": "suburb",
                    },
                    {
                        "sql_condition": "jaro_winkler_similarity(suburb_l, suburb_r) > 0.9",
                        "label_for_charts": "Jaro-Winkler > 0.9",
                    },
                    {
                        "sql_condition": "ELSE",
                        "label_for_charts": "All other comparisons",
                    },
                ],
            },
            cl.ExactMatch("state").configure(term_frequency_adjustments=True),
            cl.ExactMatch("ssn"),
        ],
        "em_blocking_vars": [
            ("first_name",),
            ("last_name",), 
            ("dob",),
            ("zip",),
            ("ssn",),
            ("address_1",),
            ("address_2",),
            ("suburb",),
            ("state",),
        ],
    },
    # ------------------------------------------------------------------
    # 2. Hashed individual PII columns
    #    Raw PII columns are used directly. Intended for development /
    #    ground-truth validation only. Never use with real PII in production.
    # ------------------------------------------------------------------
    "all_indiv_hashed": {
        "db_subdir": "final/all_indiv_hashed",
        "file_a": "data/febrl/hashed/febrl4a_hashed.csv",
        "file_b": "data/febrl/hashed/febrl4b_hashed.csv",
        "linkage_cols": [
            "unique_id",
            "first_name_hash",
            "last_name_hash",
            "ssn_hash",
            "dob_hash",
            "zip_hash",
            "address_1_hash",
            "address_2_hash",
            "suburb_hash",
            "state_hash",
        ],
        "blocking_rules": [
            block_on("first_name_hash"),
            block_on("last_name_hash"),
            block_on("ssn_hash"),
            block_on("dob_hash"),
            block_on("zip_hash"),
            "l.address_1_hash = r.address_1_hash AND l.address_2_hash = r.address_2_hash AND l.suburb_hash = r.suburb_hash",
        ],
        "comparisons": [
            cl.ExactMatch("first_name_hash"),
            cl.ExactMatch("last_name_hash"),
            cl.ExactMatch("ssn_hash"),
            cl.ExactMatch("dob_hash"),
            cl.ExactMatch("zip_hash"),
            cl.ExactMatch("address_1_hash"),
            cl.ExactMatch("address_2_hash"),
            cl.ExactMatch("suburb_hash"),
            cl.ExactMatch("state_hash"),
        ],
        "em_blocking_vars": [
            ("first_name_hash",),
            ("last_name_hash",),
            ("ssn_hash",),
            ("dob_hash",),
            ("zip_hash",),
            ("address_1_hash",),
            ("suburb_hash",),
            ("state_hash",),
            ("address_2_hash",),
        ],
    },
    # ------------------------------------------------------------------
    # 3. Composite hashes (linkja-style)
    #    Multiple PII fields are concatenated then hashed into a single token
    #    (e.g. fnamelnamedob, fnmp_lnmp_dob_zip). Blocking and comparisons
    #    reference composite columns.
    # ------------------------------------------------------------------
    "hashed": {
        "db_subdir": "final/hashed",
        "file_a": "data/febrl/hashed/febrl4a_hashed.csv",
        "file_b": "data/febrl/hashed/febrl4b_hashed.csv",
        "linkage_cols": [
            "unique_id",
            "fnamelnamedob",
            "fnamelnamedobssn",
            "fnmp_lnmp_dob_zip",
            "fnamelname3dob",
            "fnmp_lname_dob",
            "address_1_hash",
            "address_2_hash",
            "suburb_hash",
            "state_hash",
        ],
        "blocking_rules": [
            # Full name + DOB (broad blocking rule)
            "l.fnamelnamedob = r.fnamelnamedob",
            # Full name + DOB + SSN (tighter match when SSN is available)
            "l.fnamelnamedobssn = r.fnamelnamedobssn",
            # Phonetic first + last + DOB + ZIP (tighter match when ZIP is available)
            "l.fnmp_lnmp_dob_zip = r.fnmp_lnmp_dob_zip",
            # First name + first 3 chars of last name + DOB (tolerates last name typos)
            "l.fnamelname3dob = r.fnamelname3dob",
            # Phonetic first + last + DOB (accounts for variation in name spelling)
            "l.fnmp_lname_dob = r.fnmp_lname_dob",
            # Matching on hashed address fields
            "l.address_1_hash = r.address_1_hash AND l.address_2_hash = r.address_2_hash AND l.suburb_hash = r.suburb_hash",
        ],
        "comparisons": [
            cl.ExactMatch("fnamelnamedob"),
            cl.ExactMatch("fnamelname3dob"),
            cl.ExactMatch("fnmp_lname_dob"),
            cl.ExactMatch("fnmp_lnmp_dob_zip"),
            cl.ExactMatch("fnamelnamedobssn"),
            cl.ExactMatch("address_1_hash"),
            cl.ExactMatch("address_2_hash"),
            cl.ExactMatch("suburb_hash"),
            cl.ExactMatch("state_hash"),
        ],
        "em_blocking_vars": [
            ("fnamelname3dob",),
            ("fnmp_lnmp_dob_zip",),
            ("address_1_hash",),
            ("suburb_hash",),
            ("state_hash",),
            ("fnamelnamedob",),
            ("fnmp_lname_dob",),
            ("fnamelnamedobssn",),
            ("address_2_hash",),
        ],
    },
    # ------------------------------------------------------------------
    # 4. Composite and individual hashes (linkja-style)
    #    Multiple PII fields are concatenated then hashed into a single token
    #    (e.g. fnamelnamedob, fnmp_lnmp_dob_zip). Blocking and comparisons
    #    reference composite and individual columns.
    # ------------------------------------------------------------------
    "hashed_comp_indiv": {
        "db_subdir": "final/hashed_comp_indiv",
        "file_a": "data/febrl/hashed/febrl4a_hashed.csv",
        "file_b": "data/febrl/hashed/febrl4b_hashed.csv",
        "linkage_cols": [
            "unique_id",
            "first_name_hash",
            "last_name_hash",
            "ssn_hash",
            "dob_hash",
            "zip_hash",
            "fnamelnamedob",
            "fnamelnamedobssn",
            "fnmp_lnmp_dob_zip",
            "fnamelname3dob",
            "fnmp_lname_dob",
            "address_1_hash",
            "address_2_hash",
            "suburb_hash",
            "state_hash",
        ],
        "blocking_rules": [
            block_on("first_name_hash"),
            block_on("last_name_hash"),
            block_on("ssn_hash"),
            block_on("dob_hash"),
            block_on("zip_hash"),
            # Full name + DOB (broad blocking rule)
            "l.fnamelnamedob = r.fnamelnamedob",
            # Full name + DOB + SSN (tighter match when SSN is available)
            "l.fnamelnamedobssn = r.fnamelnamedobssn",
            # Phonetic first + last + DOB + ZIP (tighter match when ZIP is available)
            "l.fnmp_lnmp_dob_zip = r.fnmp_lnmp_dob_zip",
            # First name + first 3 chars of last name + DOB (tolerates last name typos)
            "l.fnamelname3dob = r.fnamelname3dob",
            # Phonetic first + last + DOB (accounts for variation in name spelling)
            "l.fnmp_lname_dob = r.fnmp_lname_dob",
            # Matching on hashed address fields
            "l.address_1_hash = r.address_1_hash AND l.address_2_hash = r.address_2_hash AND l.suburb_hash = r.suburb_hash",
        ],
        "comparisons": [
            cl.ExactMatch("first_name_hash"),
            cl.ExactMatch("last_name_hash"),
            cl.ExactMatch("ssn_hash"),
            cl.ExactMatch("dob_hash"),
            cl.ExactMatch("zip_hash"),
            cl.ExactMatch("fnamelnamedob"),
            cl.ExactMatch("fnamelname3dob"),
            cl.ExactMatch("fnmp_lname_dob"),
            cl.ExactMatch("fnmp_lnmp_dob_zip"),
            cl.ExactMatch("fnamelnamedobssn"),
            cl.ExactMatch("address_1_hash"),
            cl.ExactMatch("address_2_hash"),
            cl.ExactMatch("suburb_hash"),
            cl.ExactMatch("state_hash"),
        ],
        "em_blocking_vars": [
            ("fnamelnamedob",),
            ("fnamelname3dob",),
            ("fnmp_lnmp_dob_zip",),
            ("address_1_hash",),
            ("suburb_hash",),
            ("state_hash",),
            ("first_name_hash",),
            ("last_name_hash",),
            ("ssn_hash",),
            ("dob_hash",),
            ("zip_hash",),
            ("fnmp_lname_dob",),
            ("fnamelnamedobssn",),
            ("address_2_hash",),
        ],
    },
    # ------------------------------------------------------------------
    # 5. Hashed individual PII columns excluding first and last names
    # ------------------------------------------------------------------
    "without_fname_lname": {
        "db_subdir": "final/without_fname_lname",
        "file_a": "data/febrl/hashed/febrl4a_hashed.csv",
        "file_b": "data/febrl/hashed/febrl4b_hashed.csv",
        "linkage_cols": [
            "unique_id",
            "ssn_hash",
            "dob_hash",
            "zip_hash",
            "address_1_hash",
            "address_2_hash",
            "suburb_hash",
            "state_hash",
        ],
        "blocking_rules": [
            block_on("ssn_hash"),
            block_on("dob_hash"),
            block_on("zip_hash"),
            "l.address_1_hash = r.address_1_hash AND l.address_2_hash = r.address_2_hash AND l.suburb_hash = r.suburb_hash",
        ],
        "comparisons": [
            cl.ExactMatch("ssn_hash"),
            cl.ExactMatch("dob_hash"),
            cl.ExactMatch("zip_hash"),
            cl.ExactMatch("address_1_hash"),
            cl.ExactMatch("address_2_hash"),
            cl.ExactMatch("suburb_hash"),
            cl.ExactMatch("state_hash"),
        ],
        "em_blocking_vars": [
            ("ssn_hash",), 
            ("dob_hash",),
            ("zip_hash",),
            ("address_1_hash",),
            ("address_2_hash",),
            ("suburb_hash",),
            ("state_hash",),
        ],
    },
    # ------------------------------------------------------------------
    # 6. Hashed individual PII columns excluding SSN
    # ------------------------------------------------------------------
    "without_ssn": {
        "db_subdir": "final/without_ssn",
        "file_a": "data/febrl/hashed/febrl4a_hashed.csv",
        "file_b": "data/febrl/hashed/febrl4b_hashed.csv",
        "linkage_cols": [
            "unique_id",
            "first_name_hash",
            "last_name_hash",
            "dob_hash",
            "zip_hash",
            "address_1_hash",
            "address_2_hash",
            "suburb_hash",
            "state_hash",
        ],
        "blocking_rules": [
            block_on("first_name_hash"),
            block_on("last_name_hash"),
            block_on("dob_hash"),
            block_on("zip_hash"),
            "l.address_1_hash = r.address_1_hash AND l.address_2_hash = r.address_2_hash AND l.suburb_hash = r.suburb_hash",
        ],
        "comparisons": [
            cl.ExactMatch("first_name_hash"),
            cl.ExactMatch("last_name_hash"),
            cl.ExactMatch("dob_hash"),
            cl.ExactMatch("zip_hash"),
            cl.ExactMatch("address_1_hash"),
            cl.ExactMatch("address_2_hash"),
            cl.ExactMatch("suburb_hash"),
            cl.ExactMatch("state_hash"),
        ],
        "em_blocking_vars": [
            ("first_name_hash",),
            ("last_name_hash",),
            ("dob_hash",),
            ("zip_hash",),
            ("address_1_hash",),
            ("address_2_hash",),
            ("suburb_hash",),
            ("state_hash",),
        ],
    },
    # ------------------------------------------------------------------
    # 7. Hashed individual PII columns excluding date of birth
    # ------------------------------------------------------------------
    "without_dob": {
        "db_subdir": "final/without_dob",
        "file_a": "data/febrl/hashed/febrl4a_hashed.csv",
        "file_b": "data/febrl/hashed/febrl4b_hashed.csv",
        "linkage_cols": [
            "unique_id",
            "first_name_hash",
            "last_name_hash",
            "ssn_hash",
            "zip_hash",
            "address_1_hash",
            "address_2_hash",
            "suburb_hash",
            "state_hash",
        ],
        "blocking_rules": [
            block_on("first_name_hash"),
            block_on("last_name_hash"),
            block_on("ssn_hash"),
            block_on("zip_hash"),
            "l.address_1_hash = r.address_1_hash AND l.address_2_hash = r.address_2_hash AND l.suburb_hash = r.suburb_hash",
        ],
        "comparisons": [
            cl.ExactMatch("first_name_hash"),
            cl.ExactMatch("last_name_hash"),
            cl.ExactMatch("ssn_hash"),
            cl.ExactMatch("zip_hash"),
            cl.ExactMatch("address_1_hash"),
            cl.ExactMatch("address_2_hash"),
            cl.ExactMatch("suburb_hash"),
            cl.ExactMatch("state_hash"),
        ],
        "em_blocking_vars": [
            ("first_name_hash",),
            ("last_name_hash",),
            ("ssn_hash",),
            ("zip_hash",),
            ("address_1_hash",),
            ("address_2_hash",),
            ("suburb_hash",),
            ("state_hash",),
        ],
    },
    # ------------------------------------------------------------------
    # 8. Hashed individual PII columns excluding zip code
    # ------------------------------------------------------------------
    "without_zip": {
        "db_subdir": "final/without_zip",
        "file_a": "data/febrl/hashed/febrl4a_hashed.csv",
        "file_b": "data/febrl/hashed/febrl4b_hashed.csv",
        "linkage_cols": [
            "unique_id",
            "first_name_hash",
            "last_name_hash",
            "ssn_hash",
            "dob_hash",
            "address_1_hash",
            "address_2_hash",
            "suburb_hash",
            "state_hash",
        ],
        "blocking_rules": [
            block_on("first_name_hash"),
            block_on("last_name_hash"),
            block_on("ssn_hash"),
            block_on("dob_hash"),
            "l.address_1_hash = r.address_1_hash AND l.address_2_hash = r.address_2_hash AND l.suburb_hash = r.suburb_hash",
        ],
        "comparisons": [
            cl.ExactMatch("first_name_hash"),
            cl.ExactMatch("last_name_hash"),
            cl.ExactMatch("ssn_hash"),
            cl.ExactMatch("dob_hash"),
            cl.ExactMatch("address_1_hash"),
            cl.ExactMatch("address_2_hash"),
            cl.ExactMatch("suburb_hash"),
            cl.ExactMatch("state_hash"),
        ],
        "em_blocking_vars": [
            ("first_name_hash",),
            ("last_name_hash",),
            ("ssn_hash",),
            ("dob_hash",),
            ("address_1_hash",),
            ("address_2_hash",),
            ("suburb_hash",),
            ("state_hash",),
        ],
    }
}
