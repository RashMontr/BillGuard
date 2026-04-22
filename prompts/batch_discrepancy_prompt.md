# Batch discrepancy explanation prompt

The Netlify function uses a batch prompt so several flagged rows can be explained in one AI request.

## Instructions

- Explain billing discrepancies
- Use only the facts provided
- Do not invent missing data
- Return JSON only

## Expected output shape

```json
[
  {
    "employee_id": 101,
    "project": "A",
    "explanation": "short explanation",
    "corrective_action": "short corrective action"
  }
]
```

## Row facts passed to the model

- employee_id
- employee_name
- project
- expected_hours
- hours_billed
- hours_difference
- expected_rate
- rate_charged
- rate_difference
- expected_amount
- billed_amount
- amount_difference
- record_source
- detected_issues
