const form = document.getElementById("registration-form");
const message = document.getElementById("message");
const submitBtn = document.getElementById("submit-btn");
const ticket = document.getElementById("ticket");
const qrImage = document.getElementById("qr-image");
const ticketId = document.getElementById("ticket-id");
const downloadBtn = document.getElementById("download-btn");
const newBtn = document.getElementById("new-btn");
const recoverSection = document.getElementById("recover");
const recoverToggle = document.getElementById("recover-toggle");
const recoverForm = document.getElementById("recover-form");
const recoverMessage = document.getElementById("recover-message");
const heading = document.querySelector(".card > h1");
const subtitle = document.querySelector(".card > .subtitle");

// Show the QR code + download button instead of the forms
function showTicket(result) {
  qrImage.src = result.qr_url;
  downloadBtn.href = result.qr_url + "?download=1";
  ticketId.textContent = "Ticket ID: " + result.id;
  form.hidden = true;
  recoverSection.hidden = true;
  heading.hidden = true;
  subtitle.hidden = true;
  ticket.hidden = false;
}

function showMessage(text, type) {
  message.textContent = text;
  message.className = type;
}

function validate(data) {
  const errors = [];
  if (!data.full_name) errors.push("full_name");
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(data.email)) errors.push("email");
  if (!data.organization) errors.push("organization");
  if (!/^[0-9+\-\s()]{7,15}$/.test(data.contact_number)) errors.push("contact_number");
  return errors;
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();

  const data = {
    full_name: form.full_name.value.trim(),
    email: form.email.value.trim(),
    organization: form.organization.value.trim(),
    contact_number: form.contact_number.value.trim(),
  };

  // Clear old error highlights, then validate
  form.querySelectorAll("input").forEach((i) => i.classList.remove("invalid"));
  const errors = validate(data);
  if (errors.length) {
    errors.forEach((name) => form[name].classList.add("invalid"));
    showMessage("Please check the highlighted fields.", "error");
    return;
  }

  submitBtn.disabled = true;
  showMessage("Submitting...", "");

  try {
    const response = await fetch("/api/register", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
    const result = await response.json();

    if (response.ok) {
      form.reset();
      showMessage("", "");
      showTicket(result);
    } else {
      showMessage(result.error || "Something went wrong.", "error");
    }
  } catch (err) {
    showMessage("Could not reach the server.", "error");
  } finally {
    submitBtn.disabled = false;
  }
});

newBtn.addEventListener("click", () => {
  ticket.hidden = true;
  qrImage.removeAttribute("src");
  form.hidden = false;
  recoverSection.hidden = false;
  heading.hidden = false;
  subtitle.hidden = false;
});

recoverToggle.addEventListener("click", () => {
  recoverForm.hidden = !recoverForm.hidden;
});

recoverForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  recoverMessage.textContent = "Looking up...";
  recoverMessage.className = "";

  try {
    const response = await fetch("/api/recover", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        email: document.getElementById("recover_email").value.trim(),
        contact_number: document.getElementById("recover_contact").value.trim(),
      }),
    });
    const result = await response.json();

    if (response.ok) {
      recoverForm.reset();
      recoverMessage.textContent = "";
      showTicket(result);
    } else {
      recoverMessage.textContent = result.error || "Something went wrong.";
      recoverMessage.className = "error";
    }
  } catch (err) {
    recoverMessage.textContent = "Could not reach the server.";
    recoverMessage.className = "error";
  }
});
