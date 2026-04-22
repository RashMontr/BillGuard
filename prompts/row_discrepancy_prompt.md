# Row discrepancy explanation prompt

Use only the row facts provided by the validation workflow.

## Instructions

- Explain billing discrepancies
- Do not invent missing data
- Do not change the detected issue list
- Keep the response short and reviewer-friendly

## Required output format

```text
Explanation: <one short paragraph>
Corrective action: <one short paragraph>
```

## Facts passed to the model

- Employee ID
- Employee name
- Project
- Expected hours
- Hours billed
- Hours difference
- Expected rate
- Rate charged
- Rate difference
- Expected amount
- Billed amount
- Amount difference
- Record source
- Detected issues
