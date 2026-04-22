import type { Config, Context } from "@netlify/functions";
import OpenAI from "openai";
import clientProfilesConfig from "../../config/client_profiles.json";

type DataRow = Record<string, string | number | null>;
type ClientProfileRecord = {
  label?: string;
  description?: string;
  rate_tolerance?: number;
  hours_tolerance?: number;
  amount_tolerance?: number;
  enforce_worked_hours_limit?: boolean;
  enforce_billed_hours_limit?: boolean;
};
type ClientRules = {
  profile_name: string;
  label: string;
  description: string;
  rate_tolerance: number;
  hours_tolerance: number;
  amount_tolerance: number;
  enforce_worked_hours_limit: boolean;
  enforce_billed_hours_limit: boolean;
};

const MAX_FILE_SIZE_BYTES = 2 * 1024 * 1024;
const CLIENT_PROFILES = clientProfilesConfig as {
  default_profile?: string;
  profiles?: Record<string, ClientProfileRecord>;
};

function jsonResponse(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: {
      "content-type": "application/json",
    },
  });
}

function normalizeValue(value: string | undefined) {
  return String(value ?? "").trim();
}

function toNumber(value: string | number | null | undefined) {
  const text = normalizeValue(String(value ?? ""));

  if (text === "") {
    return null;
  }

  const number = Number(text);
  return Number.isNaN(number) ? null : number;
}

function parseCsvLine(line: string) {
  const values: string[] = [];
  let current = "";
  let insideQuotes = false;

  for (let i = 0; i < line.length; i += 1) {
    const char = line[i];
    const nextChar = line[i + 1];

    if (char === '"') {
      if (insideQuotes && nextChar === '"') {
        current += '"';
        i += 1;
      } else {
        insideQuotes = !insideQuotes;
      }
    } else if (char === "," && !insideQuotes) {
      values.push(current);
      current = "";
    } else {
      current += char;
    }
  }

  values.push(current);
  return values.map((value) => value.trim());
}

function parseCsv(text: string) {
  const lines = text
    .replace(/\r\n/g, "\n")
    .replace(/\r/g, "\n")
    .split("\n")
    .filter((line) => line.trim() !== "");

  if (lines.length === 0) {
    return [];
  }

  const headers = parseCsvLine(lines[0]);

  return lines.slice(1).map((line) => {
    const values = parseCsvLine(line);
    const row: DataRow = {};

    headers.forEach((header, index) => {
      row[header] = values[index] ?? "";
    });

    return row;
  });
}

function validateColumns(rows: DataRow[], requiredColumns: string[], datasetName: string) {
  if (rows.length === 0) {
    throw new Error(`${datasetName} file is empty.`);
  }

  const missingColumns = requiredColumns.filter((column) => !(column in rows[0]));

  if (missingColumns.length > 0) {
    throw new Error(`${datasetName} is missing columns: ${missingColumns.join(", ")}`);
  }
}

function prepareRows(rows: DataRow[], numberColumns: string[]) {
  return rows.map((row) => {
    const cleanRow: DataRow = {};

    Object.entries(row).forEach(([key, value]) => {
      cleanRow[key] = normalizeValue(String(value ?? ""));
    });

    numberColumns.forEach((column) => {
      cleanRow[column] = toNumber(cleanRow[column]);
    });

    return cleanRow;
  });
}

function loadClientRules(profileName?: string | null): ClientRules {
  const profiles = CLIENT_PROFILES.profiles ?? {};
  const selectedProfile =
    normalizeValue(profileName ?? "") || normalizeValue(CLIENT_PROFILES.default_profile) || "default";
  const profile = profiles[selectedProfile];

  if (!profile) {
    const availableProfiles = Object.keys(profiles).sort().join(", ");
    throw new Error(
      `Unknown client profile '${selectedProfile}'. Available profiles: ${availableProfiles}`,
    );
  }

  return {
    profile_name: selectedProfile,
    label: String(profile.label ?? selectedProfile),
    description: String(profile.description ?? "").trim(),
    rate_tolerance: Number(profile.rate_tolerance ?? 0),
    hours_tolerance: Number(profile.hours_tolerance ?? 0),
    amount_tolerance: Number(profile.amount_tolerance ?? 0),
    enforce_worked_hours_limit: Boolean(profile.enforce_worked_hours_limit ?? true),
    enforce_billed_hours_limit: Boolean(profile.enforce_billed_hours_limit ?? true),
  };
}

function exceedsTolerance(value: string | number | null | undefined, tolerance: number) {
  const number = toNumber(value);

  if (number === null) {
    return false;
  }

  return Math.abs(number) > tolerance;
}

function exceedsPositiveTolerance(value: string | number | null | undefined, tolerance: number) {
  const number = toNumber(value);

  if (number === null) {
    return false;
  }

  return number > tolerance;
}

function buildIssueList(row: DataRow, clientRules: ClientRules) {
  const issues: string[] = [];

  if (row.Rate_per_Hour === null || row.Max_Hours_Per_Week === null) {
    issues.push("Missing contract data");
  }

  if (row.Hours_Billed === null && row.Expected_Hours !== null) {
    issues.push("Missing billing record");
  }

  if (row.Expected_Hours === null && row.Hours_Billed !== null) {
    issues.push("Missing timesheet record");
  }

  if (
    row.Expected_Rate !== null &&
    row.Rate_Charged !== null &&
    exceedsTolerance(row.Rate_Difference, clientRules.rate_tolerance)
  ) {
    issues.push("Rate mismatch");
  }

  if (
    row.Expected_Hours !== null &&
    row.Hours_Billed !== null &&
    exceedsTolerance(row.Hours_Difference, clientRules.hours_tolerance)
  ) {
    issues.push("Hours mismatch");
  }

  if (
    row.Expected_Amount !== null &&
    row.Billed_Amount !== null &&
    exceedsPositiveTolerance(row.Amount_Difference, clientRules.amount_tolerance)
  ) {
    issues.push("Overbilling");
  }

  if (
    clientRules.enforce_worked_hours_limit &&
    row.Max_Hours_Per_Week !== null &&
    row.Expected_Hours !== null &&
    exceedsPositiveTolerance(
      Number(row.Expected_Hours) - Number(row.Max_Hours_Per_Week),
      clientRules.hours_tolerance,
    )
  ) {
    issues.push("Worked hours exceed contract limit");
  }

  if (
    clientRules.enforce_billed_hours_limit &&
    row.Max_Hours_Per_Week !== null &&
    row.Hours_Billed !== null &&
    exceedsPositiveTolerance(
      Number(row.Hours_Billed) - Number(row.Max_Hours_Per_Week),
      clientRules.hours_tolerance,
    )
  ) {
    issues.push("Billed hours exceed contract limit");
  }

  return issues;
}

function buildOutputRows(
  timesheetRows: DataRow[],
  contractRows: DataRow[],
  billingRows: DataRow[],
  clientRules: ClientRules,
) {
  const contractsByProject = new Map(contractRows.map((row) => [String(row.Project), row]));
  const billingByKey = new Map(
    billingRows.map((row) => [`${row.Employee_ID}__${row.Project}`, row]),
  );

  const outputRows = timesheetRows.map((timesheetRow) => {
    const contractRow = contractsByProject.get(String(timesheetRow.Project)) ?? {};
    const billingKey = `${timesheetRow.Employee_ID}__${timesheetRow.Project}`;
    const billingRow = billingByKey.get(billingKey) ?? {};

    const expectedHours = timesheetRow.Hours_Worked ?? null;
    const expectedRate = contractRow.Rate_per_Hour ?? null;
    const expectedAmount =
      expectedHours !== null && expectedRate !== null
        ? Number(expectedHours) * Number(expectedRate)
        : null;

    const hoursBilled = billingRow.Hours_Billed ?? null;
    const rateCharged = billingRow.Rate_Charged ?? null;
    const billedAmount =
      hoursBilled !== null && rateCharged !== null
        ? Number(hoursBilled) * Number(rateCharged)
        : null;

    const row: DataRow = {
      Employee_ID: timesheetRow.Employee_ID,
      Employee_Name: timesheetRow.Employee_Name,
      Project: timesheetRow.Project,
      Hours_Worked: expectedHours,
      Rate_per_Hour: expectedRate,
      Max_Hours_Per_Week: contractRow.Max_Hours_Per_Week ?? null,
      Expected_Hours: expectedHours,
      Hours_Billed: hoursBilled,
      Hours_Difference:
        hoursBilled !== null && expectedHours !== null
          ? Number(hoursBilled) - Number(expectedHours)
          : null,
      Expected_Rate: expectedRate,
      Rate_Charged: rateCharged,
      Rate_Difference:
        rateCharged !== null && expectedRate !== null
          ? Number(rateCharged) - Number(expectedRate)
          : null,
      Expected_Amount: expectedAmount,
      Billed_Amount: billedAmount,
      Amount_Difference:
        billedAmount !== null && expectedAmount !== null
          ? Number(billedAmount) - Number(expectedAmount)
          : null,
      Record_Source: billingByKey.has(billingKey)
        ? "Matched in both files"
        : "Timesheet and contract only",
    };

    const issues = buildIssueList(row, clientRules);
    row.Issue_Count = issues.length;
    row.Detected_Issues_Text = issues.length > 0 ? issues.join(", ") : "No issues found";
    row.Status = issues.length > 0 ? "ERROR" : "OK";
    row.Client_Profile = clientRules.profile_name;
    row.AI_Explanation = "";
    row.Suggested_Action = "";

    return row;
  });

  billingRows.forEach((billingRow) => {
    const existsInOutput = outputRows.some(
      (row) => row.Employee_ID === billingRow.Employee_ID && row.Project === billingRow.Project,
    );

    if (existsInOutput) {
      return;
    }

    const contractRow = contractsByProject.get(String(billingRow.Project)) ?? {};

    const billedAmount =
      billingRow.Hours_Billed !== null && billingRow.Rate_Charged !== null
        ? Number(billingRow.Hours_Billed) * Number(billingRow.Rate_Charged)
        : null;

    const row: DataRow = {
      Employee_ID: billingRow.Employee_ID,
      Employee_Name: "",
      Project: billingRow.Project,
      Hours_Worked: null,
      Rate_per_Hour: contractRow.Rate_per_Hour ?? null,
      Max_Hours_Per_Week: contractRow.Max_Hours_Per_Week ?? null,
      Expected_Hours: null,
      Hours_Billed: billingRow.Hours_Billed,
      Hours_Difference: null,
      Expected_Rate: contractRow.Rate_per_Hour ?? null,
      Rate_Charged: billingRow.Rate_Charged,
      Rate_Difference:
        billingRow.Rate_Charged !== null && contractRow.Rate_per_Hour !== null
          ? Number(billingRow.Rate_Charged) - Number(contractRow.Rate_per_Hour)
          : null,
      Expected_Amount: null,
      Billed_Amount: billedAmount,
      Amount_Difference: null,
      Record_Source: "Billing only",
    };

    const issues = buildIssueList(row, clientRules);
    row.Issue_Count = issues.length;
    row.Detected_Issues_Text = issues.length > 0 ? issues.join(", ") : "No issues found";
    row.Status = issues.length > 0 ? "ERROR" : "OK";
    row.Client_Profile = clientRules.profile_name;
    row.AI_Explanation = "";
    row.Suggested_Action = "";

    outputRows.push(row);
  });

  return outputRows;
}

function getRuntimeEnv(name: string) {
  const processValue = process.env[name];

  if (processValue) {
    return processValue;
  }

  const netlifyValue =
    globalThis.Netlify &&
    "env" in globalThis.Netlify &&
    typeof globalThis.Netlify.env?.get === "function"
      ? globalThis.Netlify.env.get(name)
      : undefined;

  return netlifyValue;
}

function stripCodeFence(text: string) {
  return text
    .trim()
    .replace(/^```json\s*/i, "")
    .replace(/^```\s*/i, "")
    .replace(/\s*```$/i, "")
    .trim();
}

function buildBatchExplanationPrompt(rows: DataRow[]) {
  const rowFacts = rows.map((row) => ({
    employee_id: row.Employee_ID,
    employee_name: row.Employee_Name,
    project: row.Project,
    expected_hours: row.Expected_Hours,
    hours_billed: row.Hours_Billed,
    hours_difference: row.Hours_Difference,
    expected_rate: row.Expected_Rate,
    rate_charged: row.Rate_Charged,
    rate_difference: row.Rate_Difference,
    expected_amount: row.Expected_Amount,
    billed_amount: row.Billed_Amount,
    amount_difference: row.Amount_Difference,
    record_source: row.Record_Source,
    detected_issues: row.Detected_Issues_Text,
  }));

  return `
You explain billing discrepancies.
Use only facts provided.
Do not invent missing data.
Return JSON only.

Return this exact shape:
[
  {
    "employee_id": 101,
    "project": "A",
    "explanation": "short explanation",
    "corrective_action": "short corrective action"
  }
]

Create one object for each row below.

Rows:
${JSON.stringify(rowFacts, null, 2)}
  `.trim();
}

async function addAiExplanations(rows: DataRow[]) {
  const apiKey = getRuntimeEnv("OPENAI_API_KEY");

  if (!apiKey) {
    return rows;
  }

  const client = new OpenAI({ apiKey });
  const flaggedRows = rows.filter((row) => Number(row.Issue_Count) > 0);

  if (flaggedRows.length === 0) {
    return rows;
  }

  try {
    const response = await client.responses.create({
      model: "gpt-5-nano",
      input: buildBatchExplanationPrompt(flaggedRows),
      reasoning: { effort: "minimal" },
      max_output_tokens: 700,
    });

    const text = stripCodeFence(response.output_text ?? "");
    const parsedRows = JSON.parse(text);

    if (!Array.isArray(parsedRows)) {
      return rows;
    }

    for (const row of flaggedRows) {
      const match = parsedRows.find(
        (item) =>
          String(item.employee_id) === String(row.Employee_ID) &&
          String(item.project) === String(row.Project),
      );

      if (!match) {
        continue;
      }

      row.AI_Explanation = String(match.explanation ?? "").trim();
      row.Suggested_Action = String(match.corrective_action ?? "").trim();
    }
  } catch {
    return rows;
  }

  return rows;
}

async function getRequiredFile(formData: FormData, fieldName: string) {
  const file = formData.get(fieldName);

  if (!(file instanceof File)) {
    throw new Error(`Missing file: ${fieldName}`);
  }

  if (file.size > MAX_FILE_SIZE_BYTES) {
    throw new Error(`${fieldName} file is too large.`);
  }

  return file;
}

export default async (req: Request, _context: Context) => {
  if (req.method !== "POST") {
    return jsonResponse({ error: "Method not allowed." }, 405);
  }

  try {
    const formData = await req.formData();
    const timesheetFile = await getRequiredFile(formData, "timesheet");
    const contractsFile = await getRequiredFile(formData, "contracts");
    const billingFile = await getRequiredFile(formData, "billing");
    const clientRules = loadClientRules(String(formData.get("client_profile") ?? ""));

    const rawTimesheetRows = parseCsv(await timesheetFile.text());
    const rawContractRows = parseCsv(await contractsFile.text());
    const rawBillingRows = parseCsv(await billingFile.text());

    validateColumns(
      rawTimesheetRows,
      ["Employee_ID", "Employee_Name", "Project", "Hours_Worked"],
      "Timesheet file",
    );
    validateColumns(
      rawContractRows,
      ["Project", "Rate_per_Hour", "Max_Hours_Per_Week"],
      "Contracts file",
    );
    validateColumns(
      rawBillingRows,
      ["Employee_ID", "Project", "Hours_Billed", "Rate_Charged"],
      "Billing file",
    );

    const timesheetRows = prepareRows(rawTimesheetRows, ["Employee_ID", "Hours_Worked"]);
    const contractRows = prepareRows(rawContractRows, ["Rate_per_Hour", "Max_Hours_Per_Week"]);
    const billingRows = prepareRows(rawBillingRows, [
      "Employee_ID",
      "Hours_Billed",
      "Rate_Charged",
    ]);

    const rows = await addAiExplanations(
      buildOutputRows(timesheetRows, contractRows, billingRows, clientRules),
    );

    const summary = {
      total: rows.length,
      ok: rows.filter((row) => row.Status === "OK").length,
      error: rows.filter((row) => row.Status === "ERROR").length,
      ai: rows.filter((row) => String(row.AI_Explanation ?? "").trim() !== "").length,
    };

    return jsonResponse({ rows, summary, client_profile: clientRules.profile_name });
  } catch (error) {
    return jsonResponse(
      {
        error: error instanceof Error ? error.message : "Could not process files.",
      },
      400,
    );
  }
};

export const config: Config = {
  path: "/api/validate-and-explain",
};
