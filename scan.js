const adminKey = document.getElementById("admin_key");
const cameraBtn = document.getElementById("camera-btn");
const manual = document.getElementById("manual");
const result = document.getElementById("result");

let scanner = null;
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
  // The camera reads the same QR again and again, so ignore repeats for 3 seconds
  const now = Date.now();
  if (text === lastText && now - lastTime < 3000) return;
  lastText = text;
  lastTime = now;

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

cameraBtn.addEventListener("click", async () => {
  if (scanner) {
    await scanner.stop();
    scanner = null;
    cameraBtn.textContent = "Start Camera Scanner";
    return;
  }
  scanner = new Html5Qrcode("reader");
  try {
    await scanner.start(
      { facingMode: "environment" },
      { fps: 10, qrbox: 250 },
      (text) => checkIn(text.trim())
    );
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
