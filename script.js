const form = document.getElementById("registration-form");
const message = document.getElementById("message");
const submitBtn = document.getElementById("submit-btn");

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
      showMessage("Registered! Your ticket ID: " + result.id, "success");
      form.reset();
    } else {
      showMessage(result.error || "Something went wrong.", "error");
    }
  } catch (err) {
    showMessage("Could not reach the server.", "error");
  } finally {
    submitBtn.disabled = false;
  }
});
