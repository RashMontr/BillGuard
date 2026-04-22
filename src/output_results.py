# Build final output table and save it to CSV.
from pathlib import Path
import sys


def safe_terminal_print(text):
    """Print text without crashing on Windows terminals using limited encodings."""
    encoding = getattr(sys.stdout, "encoding", None) or "utf-8"
    safe_text = text.encode(encoding, errors="replace").decode(encoding, errors="replace")
    print(safe_text)


def build_output_dataset(discrepancy_df):
    """
    Build final output table used for reporting.

    Adds status flag and keeps main billing fields in one place.
    """
    output_df = discrepancy_df.copy()

    output_df["Status"] = output_df["Issue_Count"].apply(
        lambda count: "ERROR" if count > 0 else "OK"
    )

    output_columns = [
        "Employee_ID",
        "Employee_Name",
        "Project",
        "Hours_Worked",
        "Rate_per_Hour",
        "Max_Hours_Per_Week",
        "Expected_Hours",
        "Hours_Billed",
        "Hours_Difference",
        "Expected_Rate",
        "Rate_Charged",
        "Rate_Difference",
        "Expected_Amount",
        "Billed_Amount",
        "Amount_Difference",
        "Record_Source",
        "Client_Profile",
        "Issue_Count",
        "Detected_Issues_Text",
        "Status",
    ]

    if "AI_Explanation" in output_df.columns:
        output_columns.append("AI_Explanation")

    if "Suggested_Action" in output_df.columns:
        output_columns.append("Suggested_Action")

    output_df = output_df[output_columns]

    print("\nFinal output values:")
    safe_terminal_print(output_df.to_string(index=False))

    return output_df


def save_output_dataset(output_df, output_file):
    """Save final output table to CSV and JSON."""
    output_path = Path(output_file)
    json_path = output_path.with_suffix(".json")

    output_path.parent.mkdir(parents=True, exist_ok=True)

    output_df.to_csv(output_path, index=False)
    output_df.to_json(json_path, orient="records", indent=2, force_ascii=False)

    print(f"\nOutput file saved to: {output_path}")
    print(f"JSON file saved to: {json_path}")
    print(f"Rows with OK status: {(output_df['Status'] == 'OK').sum()}")
    print(f"Rows with ERROR status: {(output_df['Status'] == 'ERROR').sum()}")
