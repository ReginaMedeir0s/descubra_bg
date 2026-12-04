document.querySelectorAll("form.cadastro-form").forEach((form) => {
  form.addEventListener("submit", (event) => {
    if (!form.reportValidity()) event.preventDefault();
  });
});
