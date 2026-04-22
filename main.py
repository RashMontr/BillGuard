# Run project from root folder.
import argparse

from src.workflow import run_validation_workflow


def build_parser():
    """Create a small CLI for local runs and reviewer verification."""
    parser = argparse.ArgumentParser(
        description="Run the billing validation workflow with an optional client profile.",
    )
    parser.add_argument(
        "--timesheet",
        default="data/input/timesheet.csv",
        help="Path to the timesheet CSV or Excel file.",
    )
    parser.add_argument(
        "--contracts",
        default="data/input/contracts.csv",
        help="Path to the contracts CSV or Excel file.",
    )
    parser.add_argument(
        "--billing",
        default="data/input/billing.csv",
        help="Path to the billing CSV or Excel file.",
    )
    parser.add_argument(
        "--output",
        default="data/output/billing_validation_results.csv",
        help="Path for the generated CSV output file.",
    )
    parser.add_argument(
        "--client",
        default="default",
        help="Client rule profile from config/client_profiles.json.",
    )
    parser.add_argument(
        "--skip-ai",
        action="store_true",
        help="Skip AI explanations and keep the deterministic output only.",
    )
    return parser


def main():
    """Parse CLI arguments and run the validation workflow."""
    args = build_parser().parse_args()
    run_validation_workflow(
        timesheet_file=args.timesheet,
        contracts_file=args.contracts,
        billing_file=args.billing,
        output_file=args.output,
        client_profile=args.client,
        include_ai=not args.skip_ai,
    )


if __name__ == "__main__":
    main()
