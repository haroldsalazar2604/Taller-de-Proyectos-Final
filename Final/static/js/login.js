document.addEventListener("DOMContentLoaded", () => {
  const form = document.querySelector(".auth-card form");
  if (!form) return;
  form.addEventListener("submit", (event) => {
    if (!form.reportValidity()) event.preventDefault();
  });
});
