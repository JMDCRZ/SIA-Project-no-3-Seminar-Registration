const adminKey = document.getElementById("admin_key");
const cameraBtn = document.getElementById("camera-btn");
const manual = document.getElementById("manual");
const result = document.getElementById("result");
const spinner = document.getElementById("spinner");

const PAUSE_MS = 2000; // how long the result stays before the camera scans again

let scanner = null;
let busy = false; // true while a scan is being checked
let lastText = "";
let lastTime = 0;

// Remember the staff key for this browser tab only
adminKey.value = sessionStorage.getItem("adminKey") || "";
adminKey.addEventListener("input", () => sessionStorage.setItem("adminKey", adminKey.value));

function show(type, title, details) {
  result.className = type;
  result.innerHTML = "";
  const strong = document.createElement("strong");
  strong.textContent = title;
  result.appendChild(strong);
  result.appendChild(document.createTextNode(details || ""));
}

async function checkIn(text) {
  try {
    const response = await fetch("/api/checkin", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-Admin-Key": adminKey.value },
      body: JSON.stringify({ id: text }),
    });
    const data = await response.json();

    if (response.status === 401) {
      show("bad", "Wrong or missing staff key", "Type the staff key above and scan again.");
    } else if (data.status === "checked_in") {
      show("ok", "Checked In: " + data.full_name, data.organization + " (" + data.checked_in_at + ")");
    } else if (data.status === "already_checked_in") {
      show("warn", "Already checked in: " + data.full_name, data.organization + " (first scanned " + data.checked_in_at + ")");
    } else {
      show("bad", "Not accepted", data.error || "Something went wrong.");
    }
  } catch (err) {
    show("bad", "Could not reach the server", "Check the internet connection and try again.");
  }
}

// Called every time the camera reads a QR code
async function onCameraScan(text) {
  text = text.trim();
  if (busy) return;
  // Ignore the same code if it is still being held up right after a scan
  if (text === lastText && Date.now() - lastTime < 5000) return;

  busy = true;
  const current = scanner;
  try { current.pause(true); } catch (err) {} // freeze the picture
  spinner.hidden = false;

  await checkIn(text);

  spinner.hidden = true;
  lastText = text;
  lastTime = Date.now();

  // Keep the result on screen for a moment, then scan again by itself
  setTimeout(() => {
    if (scanner === current) {
      try { current.resume(); } catch (err) {}
    }
    busy = false;
  }, PAUSE_MS);
}

cameraBtn.addEventListener("click", async () => {
  if (scanner) {
    const old = scanner;
    scanner = null;
    busy = false;
    spinner.hidden = true;
    cameraBtn.textContent = "Start Camera Scanner";
    try { await old.stop(); old.clear(); } catch (err) {}
    return;
  }

  scanner = new Html5Qrcode("reader");
  try {
    await scanner.start({ facingMode: "environment" }, { fps: 10, qrbox: 250 }, onCameraScan);
    cameraBtn.textContent = "Stop Camera Scanner";
  } catch (err) {
    scanner = null;
    show("bad", "Could not open the camera", "Allow camera access, or use the box below instead.");
  }
});

// A USB barcode scanner types the code and presses Enter, just like a keyboard
manual.addEventListener("keydown", (event) => {
  if (event.key !== "Enter") return;
  event.preventDefault();
  const text = manual.value.trim();
  manual.value = "";
  if (text) checkIn(text);
});


const toggleAdminKey = document.getElementById("toggle-admin-key");

// Show the initial eye icon
lucide.createIcons();

toggleAdminKey.addEventListener("click", () => {
    const isHidden = adminKey.type === "password";

    adminKey.type = isHidden ? "text" : "password";

    toggleAdminKey.innerHTML = isHidden
        ? '<i data-lucide="eye-off"></i>'
        : '<i data-lucide="eye"></i>';

    lucide.createIcons();
});
