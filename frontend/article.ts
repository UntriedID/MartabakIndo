import "./reader";

const viewForm = document.querySelector<HTMLFormElement>("[data-record-view]");
if (viewForm) {
  fetch(viewForm.action, { method: "POST", body: new FormData(viewForm) }).catch(() => {});
}

const commentForm = document.querySelector<HTMLFormElement>("#comment-form");
if (commentForm) {
  const parent = commentForm.querySelector<HTMLInputElement>("[data-comment-parent]");
  const indicator = commentForm.querySelector<HTMLElement>("[data-reply-indicator]");
  const heading = commentForm.querySelector<HTMLInputElement>("[data-comment-heading]");
  const headingContext = commentForm.querySelector<HTMLElement>("[data-heading-context]");
  function setReply(id: string) {
    if (parent) parent.value = id;
    if (indicator) indicator.hidden = !id;
    if (heading) heading.disabled = Boolean(id);
    if (headingContext) headingContext.hidden = Boolean(id);
  }
  for (const button of document.querySelectorAll<HTMLButtonElement>("[data-comment-reply]")) {
    button.addEventListener("click", () => {
      setReply(button.dataset.commentReply ?? "");
      commentForm.scrollIntoView({ behavior: "auto" });
      commentForm.querySelector("textarea")?.focus();
    });
  }
  commentForm.querySelector("[data-cancel-reply]")?.addEventListener("click", () => setReply(""));
}

const button = document.querySelector<HTMLButtonElement>("[data-copy-link]");
button?.addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(button.dataset.link ?? location.href);
    const original = button.textContent;
    button.textContent = "Tautan tersalin ✓";
    window.setTimeout(() => { button.textContent = original; }, 1600);
  } catch {
    button.textContent = "Salin alamat dari bilah browser";
  }
});

const ratingForm = document.querySelector<HTMLFormElement>("[data-rating-form]");
if (ratingForm) {
  const ratingChoices = [...ratingForm.querySelectorAll('input[name="value"]')];
  const ratingStatus = ratingForm.querySelector("[data-rating-status]");
  let savingRating = false;
  ratingChoices.forEach((choice) => choice.addEventListener("change", () => {
    if (savingRating) return;
    savingRating = true;
    if (ratingStatus) {
      ratingStatus.textContent = "Menyimpan rating...";
    }
    if (typeof ratingForm.requestSubmit === "function") ratingForm.requestSubmit();
    else ratingForm.submit();
  }));
}
