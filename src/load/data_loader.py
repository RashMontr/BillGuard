# Load input files and normalize columns used later.
from pathlib import Path

import pandas as pd


def load_file(file_path):
    """
    Load a CSV or Excel file into a pandas DataFrame.

    Returns None when the path is missing or the file type is not supported,
    so callers can stop early instead of working with invalid input.
    """
    path = Path(file_path)

    print(f"\nReading file: {path}")

    if not path.exists():
        print("File does not exist.")
        return None

    if path.suffix.lower() == ".csv":
        df = pd.read_csv(path)
    elif path.suffix.lower() in [".xlsx", ".xls"]:
        df = pd.read_excel(path)
    else:
        print("Unsupported file format. Please use CSV or Excel.")
        return None

    print(f"Rows loaded: {len(df)}")
    print(f"Columns found: {list(df.columns)}")
    return df


def validate_required_columns(df, required_columns, dataset_name):
    """
    Confirm that a dataset contains expected columns.

    Stops early when source file structure is wrong.
    """
    missing_columns = []

    for column in required_columns:
        if column not in df.columns:
            missing_columns.append(column)

    if missing_columns:
        print(f"{dataset_name} is missing columns: {missing_columns}")
        return False

    print(f"{dataset_name} contains all required columns.")
    return True


def clean_text_columns(df):
    """
    Trim extra spaces from text columns.

    Helps avoid bad joins caused by hidden spaces.
    """
    object_columns = df.select_dtypes(include=["object"]).columns

    for column in object_columns:
        df[column] = df[column].astype(str).str.strip()

    if len(object_columns) > 0:
        print(f"Text columns cleaned: {list(object_columns)}")
    else:
        print("No text columns needed cleaning.")

    return df


def convert_number_columns(df, number_columns, dataset_name):
    """
    Convert selected columns to numeric values.

    Invalid values become NaN so bad input stays visible.
    """
    converted_columns = []

    for column in number_columns:
        if column in df.columns:
            df[column] = pd.to_numeric(df[column], errors="coerce")
            converted_columns.append(column)
        else:
            print(f"{dataset_name}: column '{column}' was not found, so it was skipped.")

    if converted_columns:
        print(f"Numeric columns converted: {converted_columns}")

    return df


def preview_dataset(df, dataset_name):
    """Show a small preview so the loaded data can be verified quickly."""
    print(f"{dataset_name} sample rows:")
    print(df.head(3).to_string(index=False))


def process_file(file_path, required_columns, number_columns, dataset_name):
    """
    Run full preparation flow for one input dataset.

    Keeps loading, validation, and cleanup in one place.
    """
    print(f"\n--- Processing {dataset_name} ---")

    df = load_file(file_path)
    if df is None:
        return None

    is_valid = validate_required_columns(df, required_columns, dataset_name)
    if not is_valid:
        return None

    df = clean_text_columns(df)
    df = convert_number_columns(df, number_columns, dataset_name)
    preview_dataset(df, dataset_name)

    print(f"{dataset_name} is ready to be used.")
    return df
