const timesheetFileInput = document.getElementById("timesheet-file");
const contractsFileInput = document.getElementById("contracts-file");
const billingFileInput = document.getElementById("billing-file");
const clientProfileInput = document.getElementById("client-profile");
const generateButton = document.getElementById("generate-button");
const downloadButton = document.getElementById("download-button");
const clearButton = document.getElementById("clear-button");
const totalCount = document.getElementById("total-count");
const okCount = document.getElementById("ok-count");
const errorCount = document.getElementById("error-count");
const emptyState = document.getElementById("empty-state");
const resultsTable = document.getElementById("results-table");
const resultsBody = document.getElementById("results-body");
const filterButtons = document.querySelectorAll(".filter-button");

let allRows = [];
let activeFilter = "ALL";
let latestCsvOutput = "";
const STORAGE_KEY = "billing-validation-session-v1";

function formatMoney(value) {
    if (value === null || value === undefined || value === "") {
        return "";
    }

    const number = Number(value);

    if (Number.isNaN(number)) {
        return value;
    }

    return number.toLocaleString("en-US", {
        minimumFractionDigits: 2,
        maximumFractionDigits: 2,
    });
}

function formatText(value, fallback = "—") {
    if (value === null || value === undefined || value === "") {
        return fallback;
    }

    return value;
}

function formatCellNumber(value) {
    const formatted = formatMoney(value);
    return formatted || "—";
}

function buildIssuesMarkup(value) {
    if (!value || value === "No issues found") {
        return `<span class="issue-empty">No issues found</span>`;
    }

    const issues = String(value)
        .split(",")
        .map((item) => item.trim())
        .filter(Boolean);

    return `
        <div class="issue-list">
            ${issues.map((issue) => `<span class="issue-pill">${issue}</span>`).join("")}
        </div>
    `;
}

function updateSummary(rows) {
    totalCount.textContent = rows.length;
    okCount.textContent = rows.filter((row) => row.Status === "OK").length;
    errorCount.textContent = rows.filter((row) => row.Status === "ERROR").length;
}

function buildPersistedState(rows, filterValue) {
    return {
        savedAt: new Date().toISOString(),
        filter: filterValue || activeFilter,
        clientProfile: clientProfileInput?.value || "default",
        rows,
    };
}

function saveSession(rows) {
    try {
        const state = buildPersistedState(rows, activeFilter);
        localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
    } catch {
        // keep running if localStorage is not available
    }
}

function clearSessionCache() {
    try {
        localStorage.removeItem(STORAGE_KEY);
    } catch {
        // keep running if localStorage is not available
    }
}

function hydrateSession() {
    let payload;

    try {
        payload = localStorage.getItem(STORAGE_KEY);
    } catch {
        return null;
    }
    if (!payload) {
        return null;
    }

    try {
        const state = JSON.parse(payload);
        if (!state || !Array.isArray(state.rows)) {
            return null;
        }

        return {
            rows: state.rows,
            filter: state.filter || "ALL",
            clientProfile: state.clientProfile || "default",
            savedAt: state.savedAt || "",
        };
    } catch {
        clearSessionCache();
        return null;
    }
}

function setFilterState(filterValue) {
    activeFilter = filterValue || "ALL";
    filterButtons.forEach((button) => {
        const selected = button.dataset.filter === activeFilter;
        button.classList.toggle("active", selected);
    });
}

function buildStatusBadge(status) {
    const badgeClass = status === "OK" ? "status-ok" : "status-error";
    return `<span class="status-badge ${badgeClass}">${status || ""}</span>`;
}

function buildCsv(rows) {
    const columns = [
        "Employee_ID",
        "Employee_Name",
        "Project",
        "Hours_Worked",
        "Rate_per_Hour",
        "Max_Hours_Per_Week",
        "Hours_Billed",
        "Rate_Charged",
        "Expected_Amount",
        "Billed_Amount",
        "Amount_Difference",
        "Issue_Count",
        "Record_Source",
        "Client_Profile",
        "Detected_Issues_Text",
        "Expected_Hours",
        "Hours_Difference",
        "Rate_Difference",
        "Status",
        "AI_Explanation",
        "Suggested_Action",
    ];

    const escapeValue = (value) => {
        if (value === null || value === undefined) {
            return "";
        }

        const text = String(value);

        if (text.includes(",") || text.includes('"') || text.includes("\n")) {
            return `"${text.replace(/"/g, '""')}"`;
        }

        return text;
    };

    const lines = [
        columns.join(","),
        ...rows.map((row) => columns.map((column) => escapeValue(row[column])).join(",")),
    ];

    return lines.join("\n");
}

function showError(message) {
    emptyState.classList.remove("hidden");
    emptyState.textContent = message;
    resultsTable.classList.add("hidden");
    generateButton.disabled = false;
    generateButton.textContent = "Generate Table";
}

function renderTable() {
    const filteredRows =
        activeFilter === "ALL"
            ? allRows
            : allRows.filter((row) => row.Status === activeFilter);

    resultsBody.innerHTML = "";

    if (filteredRows.length === 0) {
        resultsTable.classList.add("hidden");
        emptyState.classList.remove("hidden");
        emptyState.textContent = "No rows match the selected filter.";
        return;
    }

    filteredRows.forEach((row) => {
        const issues = formatText(row.Detected_Issues_Text, "No issues found");
        const explanation = formatText(row.AI_Explanation, "No AI note generated.");
        const action = formatText(row.Suggested_Action, "No action suggested.");
        const employeeId = formatText(row.Employee_ID, "");

        const tableRow = document.createElement("tr");
        tableRow.className = "result-row";
        tableRow.innerHTML = `
            <td>${buildStatusBadge(row.Status)}</td>
            <td>
                <div class="employee-cell">
                    <strong>${formatText(row.Employee_Name)}</strong>
                    <span>ID ${employeeId}</span>
                </div>
            </td>
            <td>${formatText(row.Project)}</td>
            <td>${formatCellNumber(row.Hours_Worked)}</td>
            <td>${formatCellNumber(row.Max_Hours_Per_Week)}</td>
            <td>${formatCellNumber(row.Rate_per_Hour)}</td>
            <td>${formatCellNumber(row.Hours_Billed)}</td>
            <td>${formatCellNumber(row.Rate_Charged)}</td>
            <td>${formatCellNumber(row.Expected_Hours)}</td>
            <td>${formatCellNumber(row.Hours_Difference)}</td>
            <td>${formatCellNumber(row.Rate_Difference)}</td>
            <td>${formatCellNumber(row.Expected_Amount)}</td>
            <td>${formatCellNumber(row.Billed_Amount)}</td>
            <td>${formatCellNumber(row.Amount_Difference)}</td>
            <td>${formatText(row.Record_Source)}</td>
            <td>${buildIssuesMarkup(issues)}</td>
            <td>${explanation}</td>
            <td>${action}</td>
        `;
        resultsBody.appendChild(tableRow);
    });

    emptyState.classList.add("hidden");
    resultsTable.classList.remove("hidden");
}

function loadRows(rows) {
    if (!Array.isArray(rows)) {
        showError("Could not build results.");
        return;
    }

    allRows = rows;
    latestCsvOutput = buildCsv(rows);
    updateSummary(rows);
    renderTable();
    saveSession(rows);
    downloadButton.classList.remove("hidden");
    generateButton.disabled = false;
    generateButton.textContent = "Generate Table";
}

function clearResults() {
    clearSessionCache();

    allRows = [];
    activeFilter = "ALL";
    latestCsvOutput = "";
    resultsBody.innerHTML = "";
    emptyState.classList.remove("hidden");
    emptyState.textContent = "Upload the three input files and click Generate table.";
    resultsTable.classList.add("hidden");
    downloadButton.classList.add("hidden");
    totalCount.textContent = "0";
    okCount.textContent = "0";
    errorCount.textContent = "0";
    setFilterState("ALL");

    [timesheetFileInput, contractsFileInput, billingFileInput].forEach((input) => {
        input.value = "";
        const target = document.querySelector(`[data-file-text="${input.id}"]`);
        if (target) {
            target.textContent = "No file selected yet";
        }
    });

    if (clientProfileInput) {
        clientProfileInput.value = "default";
    }

    generateButton.disabled = false;
    generateButton.textContent = "Generate Table";
}

function hydrateFromCache() {
    const session = hydrateSession();
    if (!session) {
        return;
    }

    allRows = session.rows;
    latestCsvOutput = buildCsv(allRows);
    if (clientProfileInput) {
        clientProfileInput.value = session.clientProfile;
    }
    setFilterState(session.filter);
    updateSummary(allRows);
    renderTable();
    downloadButton.classList.remove("hidden");
    generateButton.disabled = false;
    generateButton.textContent = "Generate Table";
}

async function generateResults() {
    const timesheetFile = timesheetFileInput.files[0];
    const contractsFile = contractsFileInput.files[0];
    const billingFile = billingFileInput.files[0];

    if (!timesheetFile || !contractsFile || !billingFile) {
        showError("Please upload timesheet, contracts, and billing files.");
        return;
    }

    const formData = new FormData();
    formData.append("timesheet", timesheetFile);
    formData.append("contracts", contractsFile);
    formData.append("billing", billingFile);
    formData.append("client_profile", clientProfileInput?.value || "default");

    generateButton.disabled = true;
    generateButton.textContent = "Generating Results...";
    emptyState.classList.remove("hidden");
    emptyState.textContent = "Generating results...";
    resultsTable.classList.add("hidden");
    downloadButton.classList.add("hidden");

    try {
        const response = await fetch("/api/validate-and-explain", {
            method: "POST",
            body: formData,
        });

        const payload = await response.json();

        if (!response.ok) {
            throw new Error(payload.error || "Could not generate results.");
        }

        loadRows(payload.rows || []);
    } catch (error) {
        showError(error.message || "Could not generate results.");
    }
}

generateButton.addEventListener("click", () => {
    generateResults();
});

downloadButton.addEventListener("click", () => {
    if (!latestCsvOutput) {
        return;
    }

    const blob = new Blob([latestCsvOutput], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "billing_validation_results.csv";
    link.click();
    URL.revokeObjectURL(url);
});

function updateFileLabel(input) {
    const target = document.querySelector(`[data-file-text="${input.id}"]`);

    if (!target) {
        return;
    }

    const file = input.files[0];
    target.textContent = file ? file.name : "No file selected yet";
}

[timesheetFileInput, contractsFileInput, billingFileInput].forEach((input) => {
    input.addEventListener("change", () => updateFileLabel(input));
});

filterButtons.forEach((button) => {
    button.addEventListener("click", () => {
        setFilterState(button.dataset.filter);
        renderTable();
        saveSession(allRows);
    });
});

clearButton.addEventListener("click", clearResults);

hydrateFromCache();
