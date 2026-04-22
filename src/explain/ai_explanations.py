# Generate optional AI explanations from detected billing issues.
import os
from pathlib import Path

import pandas as pd


def load_env_file(env_file=".env.local"):
    """Load key/value pairs from a local env file if it exists."""
    env_path = Path(env_file)

    if not env_path.exists():
        return

    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()

        if not line or line.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")

        if key and key not in os.environ:
            os.environ[key] = value


def build_explanation_prompt(row):
    """Build prompt with row facts only."""
    return f"""
You explain billing discrepancies.
Use only the facts provided below.
Do not invent missing data.
Do not change the issue list.
Keep the answer short and clear.

Return exactly in this format:
Explanation: <one short paragraph>
Corrective action: <one short paragraph>

Facts:
- Employee ID: {row.get("Employee_ID")}
- Employee name: {row.get("Employee_Name")}
- Project: {row.get("Project")}
- Expected hours: {row.get("Expected_Hours")}
- Hours billed: {row.get("Hours_Billed")}
- Hours difference: {row.get("Hours_Difference")}
- Expected rate: {row.get("Expected_Rate")}
- Rate charged: {row.get("Rate_Charged")}
- Rate difference: {row.get("Rate_Difference")}
- Expected amount: {row.get("Expected_Amount")}
- Billed amount: {row.get("Billed_Amount")}
- Amount difference: {row.get("Amount_Difference")}
- Record source: {row.get("Record_Source")}
- Detected issues: {row.get("Detected_Issues_Text")}
""".strip()


def parse_explanation_text(text):
    """Split model text into explanation and corrective action."""
    explanation = ""
    corrective_action = ""

    for line in text.splitlines():
        clean_line = line.strip()

        if clean_line.lower().startswith("explanation:"):
            explanation = clean_line.split(":", 1)[1].strip()
        elif clean_line.lower().startswith("corrective action:"):
            corrective_action = clean_line.split(":", 1)[1].strip()

    if not explanation:
        explanation = text.strip()

    return explanation, corrective_action


def add_ai_explanations(discrepancy_df, env_file=".env.local", model_name="gpt-5-mini"):
    """
    Add AI explanations for rows with detected issues.

    If API setup is missing, returns data unchanged except for empty AI columns.
    """
    result_df = discrepancy_df.copy()
    result_df["AI_Explanation"] = ""
    result_df["Suggested_Action"] = ""

    load_env_file(env_file)
    api_key = os.getenv("OPENAI_API_KEY")

    if not api_key:
        print("\nAI explanations skipped.")
        print("OPENAI_API_KEY was not found.")
        return result_df

    try:
        from openai import OpenAI
    except ImportError:
        print("\nAI explanations skipped.")
        print("OpenAI package is not installed.")
        return result_df

    client = OpenAI(api_key=api_key)
    flagged_rows = result_df[result_df["Issue_Count"] > 0]

    print(f"\nGenerating AI explanations for {len(flagged_rows)} rows...")

    for row_index, row in flagged_rows.iterrows():
        prompt = build_explanation_prompt(row)

        try:
            response = client.responses.create(
                model=model_name,
                input=prompt,
            )
            text = (response.output_text or "").strip()
            explanation, corrective_action = parse_explanation_text(text)
        except Exception as error:
            explanation = f"AI explanation could not be generated: {error}"
            corrective_action = ""

        result_df.at[row_index, "AI_Explanation"] = explanation
        result_df.at[row_index, "Suggested_Action"] = corrective_action

    print("AI explanations finished.")

    return result_df
