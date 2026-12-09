export function mountWizard(form: HTMLFormElement) {
  const pages = [...form.querySelectorAll<HTMLElement>("[data-wizard-page]")];
  const presetTags = form.querySelector<HTMLInputElement>("[data-preset-tags]");
  form.querySelectorAll<HTMLButtonElement>("[data-tag-preset]").forEach((button) => {
    button.addEventListener("click", () => {
      if (!presetTags) return;
      const tags = presetTags.value.split(",").map((tag) => tag.trim()).filter(Boolean);
      const newTag = button.dataset.tagPreset;
      if (!newTag) return;
      if (!tags.some((tag) => tag.toLowerCase() === newTag.toLowerCase())) tags.push(newTag);
      presetTags.value = tags.join(", ");
      presetTags.focus();
    });
  });
  const indicators = [...document.querySelectorAll<HTMLElement>("[data-step-indicator]")];
  let currentStep = 1;

  function setStep(step: number, scroll = true) {
    currentStep = Math.min(pages.length, Math.max(1, step));
    pages.forEach((page) => {
      const active = Number(page.dataset.wizardPage) === currentStep;
      page.hidden = !active;
      page.classList.toggle("is-active", active);
    });
    indicators.forEach((item) => {
      const number = Number(item.dataset.stepIndicator);
      item.classList.toggle("is-active", number === currentStep);
      item.classList.toggle("is-done", number < currentStep);
      item.classList.toggle("text-bg-primary", number === currentStep);
      item.classList.toggle("text-bg-secondary", number !== currentStep);
      if (number === currentStep) {
        item.setAttribute("aria-current", "step");
      } else {
        item.removeAttribute("aria-current");
      }
    });
    if (scroll) form.scrollIntoView({ behavior: "auto", block: "start" });
  }

  function selectedType() {
    return form.querySelector<HTMLInputElement>('input[name="post_type"]:checked')?.value || "";
  }
  function updateContentSections() {
    const type = selectedType();
    const fileSection = form.querySelector<HTMLElement>("[data-file-section]");
    const articleSection = form.querySelector<HTMLElement>("[data-article-section]");
    if (fileSection) fileSection.hidden = type !== "pdf";
    if (articleSection) articleSection.hidden = type !== "article";
  }
  form.querySelectorAll('input[name="post_type"]').forEach((input) => {
    input.addEventListener("change", updateContentSections);
  });
  updateContentSections();

  form.querySelectorAll("[data-step-next]").forEach((button) => {
    button.addEventListener("click", () => {
      if (currentStep === 1 && !selectedType()) {
        form.querySelector<HTMLInputElement>('input[name="post_type"]')?.focus();
        return;
      }
      setStep(currentStep + 1);
    });
  });
  form.querySelectorAll("[data-step-back]").forEach((button) => button.addEventListener("click", () => setStep(currentStep - 1)));

  form.dataset.enhanced = "";
  const errorPage = pages.find((page) => page.querySelector(".text-danger"));
  const hasErrors = form.querySelector(".form-error-summary");
  setStep(errorPage ? Number(errorPage.dataset.wizardPage) : hasErrors ? 3 : 1, Boolean(hasErrors));
}
