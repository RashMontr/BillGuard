# Run full billing validation workflow.
from pathlib import Path

from src.compare.billing_comparison import build_expected_billing, compare_billing
from src.config.client_rules import load_client_rules
from src.detect.discrepancy_detection import detect_discrepancies
from src.explain.ai_explanations import add_ai_explanations
from src.load.data_loader import process_file
from src.output_results import build_output_dataset, save_output_dataset


PROJECT_ROOT = Path(__file__).resolve().parent.parent


def add_empty_ai_columns(discrepancy_df):
    """Keep output shape stable when AI is skipped intentionally."""
    result_df = discrepancy_df.copy()
    result_df["AI_Explanation"] = ""
    result_df["Suggested_Action"] = ""
    return result_df


def run_validation_workflow(
    timesheet_file=None,
    contracts_file=None,
    billing_file=None,
    output_file=None,
    client_profile="default",
    include_ai=True,
):
    """Run loading, comparison, detection, and output generation."""
    print("Starting script...")
    print("Loading input data...")

    timesheet_file = Path(timesheet_file or PROJECT_ROOT / "data" / "input" / "timesheet.csv")
    contracts_file = Path(contracts_file or PROJECT_ROOT / "data" / "input" / "contracts.csv")
    billing_file = Path(billing_file or PROJECT_ROOT / "data" / "input" / "billing.csv")
    output_file = Path(
        output_file or PROJECT_ROOT / "data" / "output" / "billing_validation_results.csv"
    )
    client_rules = load_client_rules(client_profile)

    timesheet_required = ["Employee_ID", "Employee_Name", "Project", "Hours_Worked"]
    contracts_required = ["Project", "Rate_per_Hour", "Max_Hours_Per_Week"]
    billing_required = ["Employee_ID", "Project", "Hours_Billed", "Rate_Charged"]

    timesheet_numbers = ["Employee_ID", "Hours_Worked"]
    contracts_numbers = ["Rate_per_Hour", "Max_Hours_Per_Week"]
    billing_numbers = ["Employee_ID", "Hours_Billed", "Rate_Charged"]

    timesheet_df = process_file(
        timesheet_file,
        timesheet_required,
        timesheet_numbers,
        "Timesheet data",
    )

    contracts_df = process_file(
        contracts_file,
        contracts_required,
        contracts_numbers,
        "Contracts data",
    )

    billing_df = process_file(
        billing_file,
        billing_required,
        billing_numbers,
        "Billing data",
    )

    print("\nFiles loaded:")
    print(f"Timesheet: {timesheet_df is not None}")
    print(f"Contracts: {contracts_df is not None}")
    print(f"Billing: {billing_df is not None}")

    if timesheet_df is None or contracts_df is None or billing_df is None:
        print("\nCould not load input data.")
        print("Fix file or column errors and run script again.")
        return

    print("\nData loaded successfully.")
    print("All input files were loaded, checked, cleaned, and displayed.")
    print(f"Client profile selected: {client_rules.profile_name} ({client_rules.label})")

    build_expected_billing(timesheet_df, contracts_df)
    comparison_df = compare_billing(timesheet_df, contracts_df, billing_df)

    print("\nComparison results:")
    print(f"Rows compared: {len(comparison_df)}")
    print(
        f"Rows with an amount difference: "
        f"{(comparison_df['Amount_Difference'] != 0).sum()}"
    )
    print("Comparison data is ready.")

    discrepancy_df = detect_discrepancies(comparison_df, client_rules=client_rules)

    print("\nDiscrepancy results:")
    print(f"Rows with at least one issue: {(discrepancy_df['Issue_Count'] > 0).sum()}")
    print("Discrepancy data is ready.")

    if include_ai:
        explained_df = add_ai_explanations(discrepancy_df)
    else:
        print("\nAI explanations skipped by user request.")
        explained_df = add_empty_ai_columns(discrepancy_df)

    print("\nAI results:")
    print(f"Rows with AI explanations: {(explained_df['AI_Explanation'] != '').sum()}")
    print("AI data is ready.")

    output_df = build_output_dataset(explained_df)
    save_output_dataset(output_df, output_file)

    print("\nWorkflow finished.")
    return output_df
