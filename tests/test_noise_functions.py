"""Tests for noise functions defined in utils/utils.py."""

import numpy as np

import pandas as pd
import pytest

from utils import utils


TEST_SEED = int("07334")


@pytest.fixture
def sample_df():
    """Create a sample DataFrame with pandas string dtype columns."""
    df = pd.DataFrame(
        {
            "first_name": ["John", "Jane", "Bob", "Alice", "Charlie"],
            "middle_name": ["Michael", "Marie", "Lee", "Marie", "David"],
            "last_name": ["Smith", "Doe", "Johnson", "Williams", "Brown"],
            "dob": ["1990-01-15", "1992-03-20", "1985-07-10", "1988-11-25", "1995-05-30"],
            "zipcode": ["12345", "67890", "54321", "98765", "11111"],
        }
    )
    return df.astype("string")


class TestValidationHelpers:
    def test_validate_proportion_out_of_bounds_raises(self):
        with pytest.raises(AssertionError):
            utils._validate_proportion(1.5)

    def test_get_string_cols_returns_all_string_columns(self, sample_df):
        result = utils._get_string_cols(sample_df)
        assert set(result) == {"first_name", "middle_name", "last_name", "dob", "zipcode"}


class TestMissingnessNoise:
    def test_add_missingness_noise_modifies_rows(self, sample_df):
        np.random.seed(TEST_SEED)
        before = sample_df.copy()

        result = utils.add_missingness_noise(sample_df, proportion=1.0, target_cols=["first_name"])

        assert result is sample_df
        assert (result["first_name"] == "").sum() == len(result)
        assert not result.equals(before)

    def test_add_missingness_noise_invalid_proportion_raises(self, sample_df):
        with pytest.raises(AssertionError):
            utils.add_missingness_noise(sample_df, proportion=-0.1, target_cols=["first_name"])


class TestProximityTypos:
    def test_add_proximity_typos_changes_content(self, sample_df):
        np.random.seed(TEST_SEED)
        before = sample_df["first_name"].copy()

        result = utils.add_proximity_typos(sample_df, proportion=1.0, target_cols=["first_name"])

        assert result is sample_df
        assert (result["first_name"] != before).all()
        assert (result["first_name"].str.len() == before.str.len()).all()

    def test_add_proximity_typos_invalid_target_dtype_raises(self):
        df = pd.DataFrame({"first_name": ["John", "Jane"]})
        with pytest.raises(TypeError):
            utils.add_proximity_typos(df, proportion=0.5, target_cols=["first_name"])


class TestRemovalTypos:
    def test_add_removal_typos_reduces_length_by_one(self, sample_df):
        np.random.seed(TEST_SEED)
        before_lengths = sample_df["last_name"].str.len()

        result = utils.add_removal_typos(sample_df, proportion=1.0, target_cols=["last_name"])

        assert result is sample_df
        after_lengths = result["last_name"].str.len()
        assert ((before_lengths - after_lengths) == 1).all()


class TestTranspositionTypos:
    def test_add_transposition_typos_preserves_character_multiset(self, sample_df):
        np.random.seed(TEST_SEED)
        before = sample_df["middle_name"].copy()

        result = utils.add_transposition_typos(sample_df, proportion=1.0, target_cols=["middle_name"])

        assert result is sample_df
        for idx in result.index:
            assert sorted(result.loc[idx, "middle_name"]) == sorted(before.loc[idx])


class TestConcatenationNoise:
    def test_add_concatenation_noise_concatenates_and_blanks_second_col(self, sample_df):
        np.random.seed(TEST_SEED)
        before_first = sample_df["first_name"].copy()
        before_last = sample_df["last_name"].copy()

        result = utils.add_concatenation_noise(
            sample_df,
            proportion=1.0,
            cols_to_concat=[("first_name", "last_name")],
        )

        assert result is sample_df
        assert (result["last_name"] == "").all()
        for idx in result.index:
            assert result.loc[idx, "first_name"] == f"{before_first.loc[idx]}{before_last.loc[idx]}"


class TestReproducibility:
    def test_same_seed_same_result_for_proximity_typos(self, sample_df):
        df1 = sample_df.copy()
        df2 = sample_df.copy()

        np.random.seed(TEST_SEED)
        utils.add_proximity_typos(df1, proportion=0.8, target_cols=["first_name", "last_name"])

        np.random.seed(TEST_SEED)
        utils.add_proximity_typos(df2, proportion=0.8, target_cols=["first_name", "last_name"])

        pd.testing.assert_frame_equal(df1, df2)
