const adminKeyInput = document.getElementById("admin-key");
const loadBtn = document.getElementById("load-btn");
const refreshBtn = document.getElementById("refresh-btn");
const message = document.getElementById("attendees-message");
const summary = document.getElementById("attendees-summary");
const tableWrap = document.getElementById("table-wrap");
const tbody = document.getElementById("attendees-body");

adminKeyInput.value = sessionStorage.getItem("adminKey") || "";
adminKeyInput.addEventListener("input", () => {
  sessionStorage.setItem("adminKey", adminKeyInput.value);
});

function setMessage(text, type) {
  message.textContent = text || "";
  message.className = type || "";
}

function fmt(value) {
  return value == null || value === "" ? "-" : String(value);
}

function render(rows) {
  tbody.innerHTML = "";
  rows.forEach((row, i) => {
    const tr = document.createElement("tr");
    const checked = Number(row.checked_in) === 1;
    const cells = [
      String(i + 1),
      fmt(row.full_name),
      fmt(row.email),
      fmt(row.organization),
      fmt(row.contact_number),
      checked ? `Yes (${fmt(row.checked_in_at)})` : "No",
      fmt(row.registered_at),
    ];
    cells.forEach((text, idx) => {
      const td = document.createElement("td");
      td.textContent = text;
      if (idx === 5) td.className = checked ? "status-yes" : "status-no";
      tr.appendChild(td);
    });
    tbody.appendChild(tr);
  });

  const checkedCount = rows.filter((r) => Number(r.checked_in) === 1).length;
  summary.hidden = false;
  summary.textContent = `Total: ${rows.length} | Checked in: ${checkedCount} | Not checked in: ${rows.length - checkedCount}`;
  tableWrap.hidden = rows.length === 0;
  if (rows.length === 0) setMessage("No attendees registered yet.", "");
}

async function loadAttendees() {
  const key = adminKeyInput.value.trim();
  if (!key) {
    setMessage("Staff key is required.", "error");
    return;
  }

  loadBtn.disabled = true;
  refreshBtn.disabled = true;
  setMessage("Loading...", "");
  try {
    const res = await fetch("/api/attendees?key=" + encodeURIComponent(key));
    const data = await res.json();
    if (!res.ok) {
      setMessage(data.error || "Failed to load attendees.", "error");
      summary.hidden = true;
      tableWrap.hidden = true;
      tbody.innerHTML = "";
      return;
    }
    setMessage("", "");
    render(Array.isArray(data) ? data : []);
  } catch (err) {
    setMessage("Could not reach the server.", "error");
  } finally {
    loadBtn.disabled = false;
    refreshBtn.disabled = false;
  }
}

loadBtn.addEventListener("click", loadAttendees);
refreshBtn.addEventListener("click", loadAttendees);
adminKeyInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter") loadAttendees();
});

if (adminKeyInput.value) loadAttendees();
