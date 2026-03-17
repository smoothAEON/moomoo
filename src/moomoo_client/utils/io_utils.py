"""
File I/O utilities for moomoo_client.

Handles writing DataFrames to disk (CSV, Parquet) with consistent
directory creation and filename sanitization.
"""

import logging
import re
from pathlib import Path
from typing import Optional

import pandas as pd

log = logging.getLogger(__name__)


def _sanitize_filename(name: str) -> str:
    """Replace characters that are illegal in filenames with underscores."""
    return re.sub(r"[^\w\-.]", "_", name)


def save_dataframe(
    df: pd.DataFrame,
    output_dir: Path,
    filename: str,
    fmt: str = "csv",
    index: bool = False,
) -> Path:
    """
    Save a DataFrame to disk in the requested format.

    Creates the output directory if it does not exist.

    Parameters
    ----------
    df : pd.DataFrame
        Data to save.
    output_dir : Path
        Target directory.
    filename : str
        Base filename *without* extension.
    fmt : str
        ``"csv"`` or ``"parquet"``.
    index : bool
        Whether to write the DataFrame index.

    Returns
    -------
    Path
        Full path of the written file.

    Raises
    ------
    ValueError
        If *fmt* is not supported.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    safe_name = _sanitize_filename(filename)

    if fmt == "csv":
        path = output_dir / f"{safe_name}.csv"
        df.to_csv(path, index=index)
        log.info("Saved CSV → %s  (%d rows)", path, len(df))
        return path

    if fmt == "parquet":
        path = output_dir / f"{safe_name}.parquet"
        df.to_parquet(path, index=index, engine="pyarrow")
        log.info("Saved Parquet → %s  (%d rows)", path, len(df))
        return path

    raise ValueError(f"Unsupported output format: '{fmt}'. Use 'csv' or 'parquet'.")


def load_csv(path: Path) -> pd.DataFrame:
    """
    Load a CSV file into a DataFrame.

    Parameters
    ----------
    path : Path
        Path to the CSV file.

    Returns
    -------
    pd.DataFrame

    Raises
    ------
    FileNotFoundError
        If the file does not exist.
    """
    if not path.exists():
        raise FileNotFoundError(f"CSV file not found: {path}")
    df = pd.read_csv(path)
    log.debug("Loaded %d rows from %s", len(df), path)
    return df
