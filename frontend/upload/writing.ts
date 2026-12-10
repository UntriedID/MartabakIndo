import { createNoteEmbedPicker, mountLiveEmbedPreview } from "../editor/transclusion";

export function mountWritingTools(form: HTMLFormElement) {
  for (const counter of form.querySelectorAll<HTMLElement>("[data-word-count-for]")) {
    const field = document.getElementById(counter.dataset.wordCountFor ?? "");
    if (!(field instanceof HTMLTextAreaElement || field instanceof HTMLInputElement)) continue;
    const limit = Number(counter.dataset.wordLimit);
    const update = () => {
      const count = field.value.trim().split(/\s+/).filter(Boolean).length;
      if (!Number.isFinite(limit)) {
        counter.textContent = String(count);
        return;
      }
      const exceedsLimit = count > limit;
      counter.textContent = `${count}/${limit} kata${exceedsLimit ? " — batas terlampaui" : ""}`;
      counter.classList.toggle("form-error", exceedsLimit);
      counter.classList.toggle("text-muted", !exceedsLimit);
      if (exceedsLimit) field.setAttribute("aria-invalid", "true");
      else field.removeAttribute("aria-invalid");
    };
    field.addEventListener("input", update);
    update();
  }

  const focus = form.querySelector("[data-focus-toggle]");
  focus?.addEventListener("click", () => {
    const active = document.body.classList.toggle("is-focus-mode");
    focus.setAttribute("aria-pressed", String(active));
    focus.textContent = active ? "Keluar fokus" : "⛶ Fokus";
  });

  const field = form.querySelector<HTMLTextAreaElement>("textarea[name=content]");
  if (!field) return;
  const openEmbed = createNoteEmbedPicker(form);
  const liveEmbedPreview = mountLiveEmbedPreview(form);
  const visualSurface = form.querySelector<HTMLElement>("[data-editor-surface]");
  if (liveEmbedPreview) {
    const syncFallbackPreview = () => {
      if (visualSurface && !visualSurface.hidden) return;
      liveEmbedPreview.schedule(field.value);
    };
    field.addEventListener("input", syncFallbackPreview);
    syncFallbackPreview();
  }
  for (const button of form.querySelectorAll<HTMLButtonElement>("[data-source-tools] button")) {
    button.addEventListener("click", () => {
      const { wrap, prefix, block } = button.dataset;
      const { selectionStart, selectionEnd, value } = field;
      const start = value.lastIndexOf("\n", selectionStart - 1) + 1;
      if (wrap) {
        const selected = value.slice(selectionStart, selectionEnd) || "teks";
        field.setRangeText(wrap + selected + wrap, selectionStart, selectionEnd, "select");
      } else if (prefix) {
        field.setRangeText(prefix, start, start, "end");
      } else if (block) {
        const newline = value.indexOf("\n", selectionEnd);
        const end = newline === -1 ? value.length : newline;
        const body = value.slice(start, end);
        field.setRangeText(`${block}\n${body}\n${block}`, start, end);
        field.setSelectionRange(start + block.length + 1, end + block.length + 1);
      } else if (button.hasAttribute("data-insert-note-embed")) {
        if (!openEmbed) return;
        openEmbed((token) => {
          const insertText = `\n${token}\n`;
          field.setRangeText(insertText, field.selectionStart, field.selectionEnd, "end");
          field.focus();
          field.dispatchEvent(new Event("input", { bubbles: true }));
        });
        return;
      } else {
        return;
      }
      field.focus();
      field.dispatchEvent(new Event("input", { bubbles: true }));
    });
  }
}
