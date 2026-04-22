# Detect billing issues from comparison data.
import pandas as pd

from src.config.client_rules import ClientRules, load_client_rules


def difference_exceeds_tolerance(value, tolerance):
    """Return True when an absolute difference is larger than allowed."""
    if pd.isna(value):
        return False

    return abs(value) > tolerance


def positive_difference_exceeds_tolerance(value, tolerance):
    """Return True when a positive delta is larger than allowed."""
    if pd.isna(value):
        return False

    return value > tolerance


def build_issue_list(row, client_rules: ClientRules):
    """Return list of issues found for one row."""
    issues = []

    if pd.isna(row["Rate_per_Hour"]) or pd.isna(row["Max_Hours_Per_Week"]):
        issues.append("Missing contract data")

    if pd.isna(row["Hours_Billed"]) and not pd.isna(row["Expected_Hours"]):
        issues.append("Missing billing record")

    if pd.isna(row["Expected_Hours"]) and not pd.isna(row["Hours_Billed"]):
        issues.append("Missing timesheet record")

    if (
        not pd.isna(row["Expected_Rate"])
        and not pd.isna(row["Rate_Charged"])
        and difference_exceeds_tolerance(
            row["Rate_Difference"], client_rules.rate_tolerance
        )
    ):
        issues.append("Rate mismatch")

    if (
        not pd.isna(row["Expected_Hours"])
        and not pd.isna(row["Hours_Billed"])
        and difference_exceeds_tolerance(
            row["Hours_Difference"], client_rules.hours_tolerance
        )
    ):
        issues.append("Hours mismatch")

    if (
        not pd.isna(row["Expected_Amount"])
        and not pd.isna(row["Billed_Amount"])
        and positive_difference_exceeds_tolerance(
            row["Amount_Difference"], client_rules.amount_tolerance
        )
    ):
        issues.append("Overbilling")

    if (
        client_rules.enforce_worked_hours_limit
        and not pd.isna(row["Max_Hours_Per_Week"])
        and not pd.isna(row["Expected_Hours"])
        and positive_difference_exceeds_tolerance(
            row["Expected_Hours"] - row["Max_Hours_Per_Week"],
            client_rules.hours_tolerance,
        )
    ):
        issues.append("Worked hours exceed contract limit")

    if (
        client_rules.enforce_billed_hours_limit
        and not pd.isna(row["Max_Hours_Per_Week"])
        and not pd.isna(row["Hours_Billed"])
        and positive_difference_exceeds_tolerance(
            row["Hours_Billed"] - row["Max_Hours_Per_Week"],
            client_rules.hours_tolerance,
        )
    ):
        issues.append("Billed hours exceed contract limit")

    return issues


def detect_discrepancies(comparison_df, client_rules: ClientRules | None = None):
    """
    Add issue details to comparison data.

    Returns same rows with detected issues for each record.
    """
    print("\nChecking for discrepancies...")
    client_rules = client_rules or load_client_rules()
    print(f"Using client profile: {client_rules.profile_name} ({client_rules.label})")
    print(
        "Rule tolerances: "
        f"hours={client_rules.hours_tolerance}, "
        f"rate={client_rules.rate_tolerance}, "
        f"amount={client_rules.amount_tolerance}"
    )

    result_df = comparison_df.copy()
    result_df["Detected_Issues"] = result_df.apply(
        lambda row: build_issue_list(row, client_rules),
        axis=1,
    )
    result_df["Issue_Count"] = result_df["Detected_Issues"].apply(len)
    result_df["Detected_Issues_Text"] = result_df["Detected_Issues"].apply(
        lambda issues: ", ".join(issues) if issues else "No issues found"
    )
    result_df["Client_Profile"] = client_rules.profile_name

    print(
        f"Rows with rate mismatch: "
        f"{result_df['Detected_Issues'].apply(lambda issues: 'Rate mismatch' in issues).sum()}"
    )
    print(
        f"Rows with hours mismatch: "
        f"{result_df['Detected_Issues'].apply(lambda issues: 'Hours mismatch' in issues).sum()}"
    )
    print(
        f"Rows with overbilling: "
        f"{result_df['Detected_Issues'].apply(lambda issues: 'Overbilling' in issues).sum()}"
    )
    print(
        f"Rows with contract limit issues: "
        f"{result_df['Detected_Issues'].apply(lambda issues: any('contract limit' in issue.lower() for issue in issues)).sum()}"
    )
    print(
        f"Rows with missing linked data: "
        f"{result_df['Detected_Issues'].apply(lambda issues: any('Missing' in issue for issue in issues)).sum()}"
    )

    print("\nDiscrepancy values:")
    print(
        result_df[
            [
                "Employee_ID",
                "Employee_Name",
                "Project",
                "Expected_Hours",
                "Hours_Billed",
                "Expected_Rate",
                "Rate_Charged",
                "Expected_Amount",
                "Billed_Amount",
                "Detected_Issues_Text",
            ]
        ].to_string(index=False)
    )

    return result_df
