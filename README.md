# BillGuard

BillGuard is a billing-validation prototype built for the **AI Technical Test Pack** scenario.

It compares:

- `timesheet.csv`
- `contracts.csv`
- `billing.csv`

to detect invoice discrepancies before they are sent to a client.

The project combines:

- deterministic validation logic in Python
- an optional browser UI served with Netlify
- an optional AI explanation layer on top of the deterministic findings
- configurable client rule profiles for the bonus multi-client requirement

## Live app

- Netlify demo: [https://billguard-rashmontr.netlify.app](https://billguard-rashmontr.netlify.app)

---

## What the project does

For each employee/project row, BillGuard:

1. loads the source files
2. calculates expected billing from worked hours and contract rates
3. compares expected values against billed values
4. flags discrepancies such as:
   - rate mismatch
   - hours mismatch
   - overbilling
   - missing billing or timesheet records
   - contract limit violations
5. writes a clean output dataset with `OK` / `ERROR` status
6. optionally asks OpenAI to explain flagged rows and suggest corrective action

---

## Architecture

```mermaid
flowchart LR
    A["timesheet.csv"] --> D["Validation workflow"]
    B["contracts.csv"] --> D
    C["billing.csv"] --> D
    D --> E["Comparison dataset"]
    E --> F["Discrepancy detection"]
    F --> G["CSV / JSON output"]
    F --> H["Optional AI explanations"]
    H --> G
    G --> I["CLI output or Netlify UI"]
```

### Important design decision

**AI does not decide whether a row is correct.**

All validation is deterministic. AI is used only to:

- explain what was detected
- summarize the discrepancy in plain English
- suggest a corrective action

This keeps the solution auditable and reviewer-friendly.

---

## Repository structure

```text
BillGuard/
|- config/
|  `- client_profiles.json
|- data/
|  |- input/
|  |  |- billing.csv
|  |  |- contracts.csv
|  |  `- timesheet.csv
|  `- output/
|     `- .gitkeep
|- netlify/
|  `- functions/
|     `- validate-and-explain.mts
|- prompts/
|  |- batch_discrepancy_prompt.md
|  `- row_discrepancy_prompt.md
|- src/
|  |- compare/
|  |- config/
|  |- detect/
|  |- explain/
|  |- load/
|  |- output_results.py
|  `- workflow.py
|- tests/
|  `- test_validation_logic.py
|- ui/
|  |- static/
|  `- index.html
|- .env.example
|- main.py
|- netlify.toml
|- package.json
|- package-lock.json
`- requirements.txt
```

---

## Local setup

### Python workflow

Install Python dependencies:

```bash
pip install -r requirements.txt
```

Optional: enable AI explanations by creating a local env file:

```bash
copy .env.example .env.local
```

Then set:

```env
OPENAI_API_KEY=your_key_here
```

Run the validation flow without AI:

```bash
python main.py --skip-ai
```

Run the validation flow with AI:

```bash
python main.py
```

Run the workflow with a specific client rule profile:

```bash
python main.py --skip-ai --client flexible-retainer
```

### Netlify UI

Install Node dependencies:

```bash
npm install
```

Start the UI and serverless function locally:

```bash
npx netlify dev
```

Then open the local Netlify URL shown in the terminal.

---

## Available commands

```bash
npm run dev
npm run test:python
npm run validate:sample
```

---

## Tests

Regression coverage is included in:

- `tests/test_validation_logic.py`

The current tests cover:

- billing-only rows still inheriting contract rules
- default profile discrepancy detection
- configurable client profile tolerances without code changes

Run the test suite with:

```bash
npm run test:python
```

---

## Bonus requirement: multi-client support

Client-specific rule profiles live in:

- `config/client_profiles.json`

Each profile can control:

- rate tolerance
- hours tolerance
- amount tolerance
- whether to enforce worked-hours limits
- whether to enforce billed-hours limits

To support a new client, add a new profile to the JSON file and run the workflow with that profile name.

No validation code changes are required.

---

## Reviewer quick start

1. Run `python main.py --skip-ai`
2. Confirm that fresh output files are generated under `data/output/`
3. Run `npm run test:python`
4. If desired, run `npx netlify dev`
5. Upload the three sample files in the browser UI and review the output table

---

## Commit approach

This repository is being rebuilt with small, readable commits so the history is easy to review and does not rely on prefix-heavy commit naming.
