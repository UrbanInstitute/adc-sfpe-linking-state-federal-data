"""Benchmark dataset scaling and baseline computational requirements.

This script does two things:
1) Generates scaled copies of FEBRL 4a and FEBRL 4b at target size.
2) Benchmarks simulation scenarios with simple performance metrics.

Scenario options: non_hashed, hashed, hashed_comp_indiv
Sample call:
    python 05_benchmark_computational_requirements.py \
    --size 500000 \
    --scenario non_hashed
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import subprocess
import sys
import time
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable

import pandas as pd
from splink import splink_datasets

from utils.preprocess import apply_preprocessing
from utils.utils_pprl import apply_hashing_vectorized

from importlib.util import spec_from_file_location, module_from_spec

try:
    import resource
except ImportError:  # Windows
    resource = None


module_path = Path(__file__).with_name("03_prep-simulation-data.py")
spec = spec_from_file_location("prep_sim_data", module_path)
prep_mod = module_from_spec(spec)
spec.loader.exec_module(prep_mod)

# functions
prep_simulation_data = prep_mod.prep_simulation_data
_load_febrl_dataset = prep_mod._load_febrl_dataset

# variables
OUTPUT_DIR = prep_mod.OUTPUT_DIR
COL_MAPPING = prep_mod.COL_MAPPING
COLS_TO_HASH = prep_mod.COLS_TO_HASH

DEFAULT_SCENARIO = "non_hashed"


@dataclass
class BenchmarkResult:
    dataset_size: int
    scenario: str
    wall_time_sec: float
    child_peak_rss_mb: float
    child_cpu_user_sec: float
    child_cpu_sys_sec: float
    child_cpu_usage_pct: float
    child_cpu_usage_host_pct: float
    rows_per_sec: float
    metadata_json: str


def parse_args() -> argparse.Namespace:
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    default_results_path = Path("results") / f"benchmark_results_{timestamp}.csv"
    parser = argparse.ArgumentParser(
        description="Scale datasets and benchmark baseline runtime/memory requirements."
    )
    parser.add_argument(
        "--size",
        type=int,
        default=None,
        help=(
            "Optional single row target, e.g. 500000. "
            "If omitted, do not replicate data."
        ),
    )
    parser.add_argument(
        "--results-path",
        type=Path,
        default=default_results_path,
        help="Path for benchmark summary CSV.",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Random seed for deterministic sampling when trimming to target N.",
    )
    parser.add_argument(
        "--scenario",
        type=str,
        default=DEFAULT_SCENARIO,
        help="Simulation scenario passed through to 04_splink-linkage.py.",
    )
    return parser.parse_args()


def replicate_to_target_rows(df: pd.DataFrame, target_n: int, seed: int) -> pd.DataFrame:
    """
    Replicates the dataframe by target_n many times.
    If target_n is not divisible by len(df), replicate the df by the
    quotient, then randomly sample the df by the number of times of the remainder.
    """
    if target_n <= 0:
        raise ValueError("target_n must be positive")

    base_n = len(df)
    full_repeats, remainder = divmod(target_n, base_n)

    parts: list[pd.DataFrame] = [df] * full_repeats
    if remainder:
        parts.append(df.sample(n=remainder, random_state=seed, replace=False))

    scaled = pd.concat(parts, ignore_index=True)
    return scaled


def write_dataset(df: pd.DataFrame, path: Path | str, label: str) -> None:
    path = Path(path) if isinstance(path, str) else path
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)
    print(f"{label} data saved to: {path}")
    return


def run_splink(scenario: str) -> dict[str, object]:
    """
    Run 04_splink-linkage.py as a subprocess.
    """
    script_path = Path(__file__).with_name("04_splink-linkage.py")
    command = [sys.executable, str(script_path), "--scenario", scenario]
    print(f"Running Splink workflow: {' '.join(command)}")

    child_metrics = _run_subprocess_with_metrics(
        command=command,
        cwd=Path(__file__).resolve().parent,
    )

    if child_metrics["returncode"] != 0:
        raise subprocess.CalledProcessError(child_metrics["returncode"], command)

    return {
        "scenario": scenario,
        "command": command,
        "returncode": child_metrics["returncode"],
        "child_peak_rss_bytes": child_metrics["peak_rss_bytes"],
        "child_cpu_user_sec": child_metrics["cpu_user_sec"],
        "child_cpu_sys_sec": child_metrics["cpu_sys_sec"],
    }


def _rss_bytes_from_ru_maxrss(ru_maxrss: int) -> int:
    # macOS reports bytes; Linux reports kilobytes.
    if platform.system() == "Darwin":
        return int(ru_maxrss)
    return int(ru_maxrss) * 1024


def _child_usage_snapshot():
    if resource is None:
        raise RuntimeError("resource module is unavailable on this platform")
    return resource.getrusage(resource.RUSAGE_CHILDREN)


def _run_subprocess_with_metrics(command: list[str], cwd: Path) -> dict[str, float | int]:
    """Run subprocess and collect child metrics.
    Uses psutil on Windows and resource on macOS/Linux.
    """
    if os.name == "nt":
        try:
            import psutil
        except ImportError as exc:
            raise RuntimeError(
                "Windows benchmarking requires psutil."
            ) from exc

        process = psutil.Popen(command, cwd=str(cwd))
        peak_rss_bytes = 0
        cpu_user_sec = 0.0
        cpu_sys_sec = 0.0

        while process.poll() is None:
            try:
                mem = process.memory_info()
                peak_rss_bytes = max(peak_rss_bytes, int(mem.rss))
                cpu_times = process.cpu_times()
                cpu_user_sec = float(cpu_times.user)
                cpu_sys_sec = float(cpu_times.system)
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
            time.sleep(0.05)

        returncode = int(process.returncode)

        return {
            "returncode": int(returncode),
            "peak_rss_bytes": int(max(0, peak_rss_bytes)),
            "cpu_user_sec": cpu_user_sec,
            "cpu_sys_sec": cpu_sys_sec,
        }

    child_before = _child_usage_snapshot()
    process = subprocess.Popen(command, cwd=cwd)
    returncode = process.wait()
    child_after = _child_usage_snapshot()

    peak_rss_bytes = _rss_bytes_from_ru_maxrss(child_after.ru_maxrss)
    cpu_user_sec = float(child_after.ru_utime - child_before.ru_utime)
    cpu_sys_sec = float(child_after.ru_stime - child_before.ru_stime)

    return {
        "returncode": int(returncode),
        "peak_rss_bytes": int(max(0, peak_rss_bytes)),
        "cpu_user_sec": cpu_user_sec,
        "cpu_sys_sec": cpu_sys_sec,
    }


def benchmark_callable(
    fn: Callable[[], dict[str, object]],
    dataset_size: int,
    scenario: str,
    total_rows_processed: int,
) -> BenchmarkResult:
    cpu_count = max(1, os.cpu_count() or 1)
    t_start = time.perf_counter()

    run_metadata = fn()

    t_end = time.perf_counter()

    wall_time_sec = t_end - t_start
    child_peak_rss_bytes = int(run_metadata.get("child_peak_rss_bytes", 0) or 0)
    user_cpu_delta = float(run_metadata.get("child_cpu_user_sec", 0.0) or 0.0)
    sys_cpu_delta = float(run_metadata.get("child_cpu_sys_sec", 0.0) or 0.0)
    total_cpu_delta = user_cpu_delta + sys_cpu_delta
    child_cpu_usage_pct = (total_cpu_delta / wall_time_sec) * 100 if wall_time_sec > 0 else 0.0
    host_pct = (total_cpu_delta / (wall_time_sec * cpu_count)) * 100 if wall_time_sec > 0 else 0.0
    child_cpu_usage_host_pct = min(100.0, host_pct)

    metadata = {
        **run_metadata,
        "total_rows_processed": total_rows_processed,
        "wall_time_sec": wall_time_sec,
        "child_cpu_user_sec": user_cpu_delta,
        "child_cpu_sys_sec": sys_cpu_delta,
        "child_cpu_usage_pct": child_cpu_usage_pct,
        "child_cpu_usage_host_pct": child_cpu_usage_host_pct,
        "logical_cpu_count": cpu_count,
    }


    rows_per_sec = (total_rows_processed / wall_time_sec) if wall_time_sec > 0 else 0.0

    return BenchmarkResult(
        dataset_size=dataset_size,
        scenario=scenario,
        wall_time_sec=wall_time_sec,
        child_peak_rss_mb=child_peak_rss_bytes / (1024 * 1024),
        child_cpu_user_sec=user_cpu_delta,
        child_cpu_sys_sec=sys_cpu_delta,
        child_cpu_usage_pct=child_cpu_usage_pct,
        child_cpu_usage_host_pct=child_cpu_usage_host_pct,
        rows_per_sec=rows_per_sec,
        metadata_json=json.dumps(metadata, sort_keys=True),
    )

def preprocess_data(df_a_scaled: pd.DataFrame, df_b_scaled: pd.DataFrame, scenario: str):
    """
    Calls data preprocessing methods from utils
    """
    df_prep_a = apply_preprocessing(df_a_scaled, COLS_TO_HASH)
    df_prep_b = apply_preprocessing(df_b_scaled, COLS_TO_HASH)

    if scenario.startswith("hashed"):
        print("Applying hashing to specified columns...")
        df_out_a = apply_hashing_vectorized(df_prep_a, COLS_TO_HASH)
        df_out_b = apply_hashing_vectorized(df_prep_b, COLS_TO_HASH)
        subdir, label = "hashed", f"Hashed"
        filename_a = f"febrl4a_hashed.csv"
        filename_b = f"febrl4b_hashed.csv"
    else:
        df_out_a, df_out_b = df_prep_a, df_prep_b
        subdir, label = "preprocessed", f"Preprocessed"
        filename_a = f"febrl4a_preprocessed.csv"
        filename_b = f"febrl4b_preprocessed.csv"

    return df_out_a, df_out_b, {
        "filename_a": filename_a,
        "filename_b": filename_b,
        "subdir": subdir,
        "label": label 
    }


def main() -> None:
    args = parse_args()
    benchmark_rows: list[BenchmarkResult] = []

    df_a = _load_febrl_dataset(splink_datasets.febrl4a)
    df_b = _load_febrl_dataset(splink_datasets.febrl4b)

    if args.size is not None and args.size <= 0:
        raise ValueError("--size must be positive")

    n_rows = args.size if args.size is not None else len(df_a)
    if args.size is not None:
        print(f"\nScaling datasets to N={n_rows:,} rows...")
        df_a_scaled = replicate_to_target_rows(df_a, n_rows, seed=args.seed)
        df_b_scaled = replicate_to_target_rows(df_b, n_rows, seed=args.seed)
    else:
        print(
            "\nNo --size provided; using loaded datasets without replication "
            f"(A={len(df_a):,}, B={len(df_b):,})."
        )
        df_a_scaled = df_a.copy()
        df_b_scaled = df_b.copy()

    df_out_a, df_out_b, data_details = preprocess_data(df_a_scaled, df_b_scaled, args.scenario)
    output_dir = Path(OUTPUT_DIR) / data_details["subdir"]
    output_dir.mkdir(parents=True, exist_ok=True)

    write_dataset(df_out_a, output_dir / data_details["filename_a"], data_details.get("label"))
    write_dataset(df_out_b, output_dir / data_details["filename_b"], data_details.get("label"))

    total_rows_processed = len(df_out_a) + len(df_out_b)

    result = benchmark_callable(
        fn=lambda: run_splink(args.scenario),
        dataset_size=n_rows,
        scenario=args.scenario,
        total_rows_processed=total_rows_processed,
    )
    benchmark_rows.append(result)

    print(
        "Benchmark complete:\n",
        f"scenario={result.scenario}\n",
        f"wall_time_sec={result.wall_time_sec:.4f}s\n",
        f"child_peak_rss={result.child_peak_rss_mb:.2f}MB\n",
        f"child_cpu_user={result.child_cpu_user_sec:.4f}s\n",
        f"child_cpu_sys={result.child_cpu_sys_sec:.4f}s\n",
        f"child_cpu_usage={result.child_cpu_usage_pct:.2f}%\n",
        f"child_cpu_usage_host={result.child_cpu_usage_host_pct:.2f}%\n",
        f"rows_per_sec={result.rows_per_sec:,.0f}",
    )

    results_df = pd.DataFrame([asdict(r) for r in benchmark_rows]).sort_values("dataset_size")
    args.results_path.parent.mkdir(parents=True, exist_ok=True)
    results_df.to_csv(args.results_path, index=False)
    print(f"Saved benchmark summary to: {args.results_path}")


if __name__ == "__main__":
    main()
