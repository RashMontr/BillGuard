# Build expected billing values and compare them with billed values.

import pandas as pd


def build_expected_billing(timesheet_df, contracts_df):
    """
    Combine worked hours with contract rules and calculate expected billing values.

    Returns expected hours, rate, and amount for each employee/project row.
    """
    print("\nBuilding expected billing values...")

    expected_df = pd.merge(timesheet_df, contracts_df, on="Project", how="left")

    expected_df["Expected_Hours"] = expected_df["Hours_Worked"]
    expected_df["Expected_Rate"] = expected_df["Rate_per_Hour"]
    expected_df["Expected_Amount"] = (
        expected_df["Expected_Hours"] * expected_df["Expected_Rate"]
    )

    print(f"Rows after contract merge: {len(expected_df)}")
    print("Expected billing values:")
    print(
        expected_df[
            [
                "Employee_ID",
                "Employee_Name",
                "Project",
                "Expected_Hours",
                "Expected_Rate",
                "Expected_Amount",
            ]
        ].head(5).to_string(index=False)
    )

    return expected_df


def compare_billing(timesheet_df, contracts_df, billing_df):
    """
    Compare expected billing values with billed values.

    Keeps contract details available even for billing-only rows so reviewers can
    still see the governing rate and weekly limit when timesheet data is missing.
    """
    print("\nMerging expected values with billed values...")

    comparison_df = pd.merge(
        timesheet_df,
        billing_df,
        on=["Employee_ID", "Project"],
        how="outer",
        indicator=True,
    )

    comparison_df = pd.merge(
        comparison_df,
        contracts_df,
        on="Project",
        how="left",
    )

    comparison_df["Expected_Hours"] = comparison_df["Hours_Worked"]
    comparison_df["Expected_Rate"] = comparison_df["Rate_per_Hour"]
    comparison_df["Expected_Amount"] = (
        comparison_df["Expected_Hours"] * comparison_df["Expected_Rate"]
    )

    comparison_df["Hours_Difference"] = (
        comparison_df["Hours_Billed"] - comparison_df["Expected_Hours"]
    )
    comparison_df["Rate_Difference"] = (
        comparison_df["Rate_Charged"] - comparison_df["Expected_Rate"]
    )
    comparison_df["Billed_Amount"] = (
        comparison_df["Hours_Billed"] * comparison_df["Rate_Charged"]
    )
    comparison_df["Amount_Difference"] = (
        comparison_df["Billed_Amount"] - comparison_df["Expected_Amount"]
    )
    comparison_df["Record_Source"] = comparison_df["_merge"].map(
        {
            "left_only": "Timesheet and contract only",
            "right_only": "Billing only",
            "both": "Matched in both files",
        }
    )
    comparison_df = comparison_df.drop(columns="_merge")
    comparison_df["Employee_Name"] = comparison_df["Employee_Name"].fillna("")

    print(f"Rows after billing merge: {len(comparison_df)}")
    print("Comparison values:")
    print(
        comparison_df[
            [
                "Employee_ID",
                "Employee_Name",
                "Project",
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
            ]
        ].head(5).to_string(index=False)
    )

    return comparison_df
