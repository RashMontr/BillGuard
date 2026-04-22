"""Regression coverage for billing comparison and discrepancy detection."""

import unittest

import pandas as pd

from src.compare.billing_comparison import compare_billing
from src.config.client_rules import load_client_rules
from src.detect.discrepancy_detection import detect_discrepancies


def build_dataframe(rows):
    """Small helper that keeps test fixtures easy to read."""
    return pd.DataFrame(rows)


class BillingValidationTests(unittest.TestCase):
    """Cover the rubric-critical business logic with deterministic checks."""

    def test_compare_billing_keeps_contract_rules_for_billing_only_rows(self):
        timesheet_df = build_dataframe(
            [
                {
                    "Employee_ID": 101,
                    "Employee_Name": "Alice",
                    "Project": "A",
                    "Hours_Worked": 40,
                }
            ]
        )
        contracts_df = build_dataframe(
            [{"Project": "A", "Rate_per_Hour": 20, "Max_Hours_Per_Week": 40}]
        )
        billing_df = build_dataframe(
            [
                {"Employee_ID": 101, "Project": "A", "Hours_Billed": 40, "Rate_Charged": 20},
                {"Employee_ID": 999, "Project": "A", "Hours_Billed": 45, "Rate_Charged": 20},
            ]
        )

        comparison_df = compare_billing(timesheet_df, contracts_df, billing_df)
        billing_only_row = comparison_df.loc[
            (comparison_df["Employee_ID"] == 999) & (comparison_df["Project"] == "A")
        ].iloc[0]

        self.assertEqual(billing_only_row["Record_Source"], "Billing only")
        self.assertEqual(billing_only_row["Rate_per_Hour"], 20)
        self.assertEqual(billing_only_row["Expected_Rate"], 20)
        self.assertEqual(billing_only_row["Max_Hours_Per_Week"], 40)

        detected_df = detect_discrepancies(
            comparison_df,
            client_rules=load_client_rules("default"),
        )
        billing_only_detected = detected_df.loc[
            (detected_df["Employee_ID"] == 999) & (detected_df["Project"] == "A")
        ].iloc[0]

        self.assertIn("Missing timesheet record", billing_only_detected["Detected_Issues"])
        self.assertIn(
            "Billed hours exceed contract limit",
            billing_only_detected["Detected_Issues"],
        )
        self.assertNotIn("Missing contract data", billing_only_detected["Detected_Issues"])

    def test_default_profile_flags_expected_sample_discrepancies(self):
        timesheet_df = build_dataframe(
            [
                {
                    "Employee_ID": 101,
                    "Employee_Name": "Alice",
                    "Project": "A",
                    "Hours_Worked": 40,
                },
                {
                    "Employee_ID": 102,
                    "Employee_Name": "Bob",
                    "Project": "A",
                    "Hours_Worked": 38,
                },
                {
                    "Employee_ID": 103,
                    "Employee_Name": "Charlie",
                    "Project": "B",
                    "Hours_Worked": 45,
                },
            ]
        )
        contracts_df = build_dataframe(
            [
                {"Project": "A", "Rate_per_Hour": 20, "Max_Hours_Per_Week": 40},
                {"Project": "B", "Rate_per_Hour": 25, "Max_Hours_Per_Week": 40},
            ]
        )
        billing_df = build_dataframe(
            [
                {"Employee_ID": 101, "Project": "A", "Hours_Billed": 40, "Rate_Charged": 20},
                {"Employee_ID": 102, "Project": "A", "Hours_Billed": 40, "Rate_Charged": 22},
                {"Employee_ID": 103, "Project": "B", "Hours_Billed": 50, "Rate_Charged": 25},
            ]
        )

        comparison_df = compare_billing(timesheet_df, contracts_df, billing_df)
        detected_df = detect_discrepancies(
            comparison_df,
            client_rules=load_client_rules("default"),
        )

        bob_row = detected_df.loc[detected_df["Employee_ID"] == 102].iloc[0]
        charlie_row = detected_df.loc[detected_df["Employee_ID"] == 103].iloc[0]

        self.assertEqual(bob_row["Issue_Count"], 3)
        self.assertIn("Rate mismatch", bob_row["Detected_Issues"])
        self.assertIn("Hours mismatch", bob_row["Detected_Issues"])
        self.assertIn("Overbilling", bob_row["Detected_Issues"])

        self.assertEqual(charlie_row["Issue_Count"], 4)
        self.assertIn(
            "Worked hours exceed contract limit",
            charlie_row["Detected_Issues"],
        )
        self.assertIn(
            "Billed hours exceed contract limit",
            charlie_row["Detected_Issues"],
        )

    def test_flexible_profile_applies_tolerances_without_code_changes(self):
        timesheet_df = build_dataframe(
            [
                {
                    "Employee_ID": 201,
                    "Employee_Name": "Flex Client",
                    "Project": "R",
                    "Hours_Worked": 41,
                }
            ]
        )
        contracts_df = build_dataframe(
            [{"Project": "R", "Rate_per_Hour": 20, "Max_Hours_Per_Week": 40}]
        )
        billing_df = build_dataframe(
            [{"Employee_ID": 201, "Project": "R", "Hours_Billed": 41, "Rate_Charged": 20}]
        )

        comparison_df = compare_billing(timesheet_df, contracts_df, billing_df)

        default_detected = detect_discrepancies(
            comparison_df,
            client_rules=load_client_rules("default"),
        )
        flexible_detected = detect_discrepancies(
            comparison_df,
            client_rules=load_client_rules("flexible-retainer"),
        )

        default_row = default_detected.iloc[0]
        flexible_row = flexible_detected.iloc[0]

        self.assertIn(
            "Worked hours exceed contract limit",
            default_row["Detected_Issues"],
        )
        self.assertIn(
            "Billed hours exceed contract limit",
            default_row["Detected_Issues"],
        )
        self.assertEqual(flexible_row["Issue_Count"], 0)
        self.assertEqual(flexible_row["Detected_Issues_Text"], "No issues found")


if __name__ == "__main__":
    unittest.main()
