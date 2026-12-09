import { mountSearchSuggestions } from "../search-suggestions";

export function mountTagPicker(form: HTMLFormElement): void {
  const picker = form.querySelector<HTMLElement>("[data-tag-picker]");
  if (!picker) return;
  const value = picker.querySelector<HTMLInputElement>("[data-tag-value]");
  const label = picker.querySelector<HTMLLabelElement>("[data-tag-label]");
  const ui = picker.querySelector<HTMLElement>("[data-tag-ui]");
  const field = picker.querySelector<HTMLElement>("[data-tag-field]");
  const input = picker.querySelector<HTMLInputElement>("[data-tag-query]");
  const chips = picker.querySelector<HTMLElement>("[data-tag-chips]");
  if (!value || !label || !ui || !field || !input || !chips) return;

  const selected = new Map<string, string>();

  const addTag = (text: string) => {
    const name = text.trim().replace(/^#+/, "").trim();
    const key = name.toLowerCase();
    if (name && !selected.has(key)) selected.set(key, name);
  };

  const syncValue = () => {
    const tags = [...selected.values()];
    const draft = input.value.trim().replace(/^#+/, "").trim();
    if (draft && !selected.has(draft.toLowerCase())) tags.push(draft);
    value.value = tags.join(",");
  };

  const renderTags = () => {
    const items = Array.from(selected, ([key, name]) => {
      const chip = document.createElement("span");
      chip.className = "badge rounded-pill bg-body-tertiary text-body border d-inline-flex align-items-center gap-1 tag-chip max-w-full";
      const text = document.createElement("span");
      text.className = "min-w-0 wrap-break-word";
      text.textContent = `#${name}`;
      const remove = document.createElement("button");
      remove.type = "button";
      remove.className = "tag-picker-remove";
      remove.textContent = "×";
      remove.setAttribute("aria-label", `Hapus tag ${name}`);
      remove.addEventListener("click", () => {
        selected.delete(key);
        renderTags();
        syncValue();
        input.focus();
        suggestions?.close();
      });
      chip.append(text, remove);
      return chip;
    });
    chips.replaceChildren(...items);
  };

  const commitTag = (name: string) => {
    addTag(name);
    input.value = "";
    renderTags();
    syncValue();
  };

  const suggestions = mountSearchSuggestions<string>(picker, input, {
    label: (name) => name,
    select: commitTag,
    initialQuery: () => input.value.trim(),
    filter: (name) => !selected.has(name.toLowerCase()),
    loadingMessage: "Mencari tag…",
    emptyMessage: "Tidak ada saran tag yang cocok.",
  });
  if (!suggestions) return;

  const updateInput = () => {
    const parts = input.value.split(",");
    const hasCompletedTags = parts.length > 1;
    if (hasCompletedTags) {
      input.value = (parts.pop() ?? "").trimStart();
      parts.forEach(addTag);
      renderTags();
    }
    syncValue();
    if (hasCompletedTags && !input.value.trim()) suggestions.close();
    else suggestions.open(input.value.trim(), 200);
  };

  input.addEventListener("input", (event) => {
    if (!(event instanceof InputEvent) || !event.isComposing) updateInput();
  });
  input.addEventListener("compositionend", updateInput);
  input.addEventListener("keydown", (event) => {
    if (event.defaultPrevented || event.isComposing) return;
    if (event.key === "Backspace" && !input.value && selected.size > 0) {
      const lastKey = [...selected.keys()].at(-1);
      if (lastKey) {
        selected.delete(lastKey);
        renderTags();
        syncValue();
      }
      return;
    }
    const draft = input.value.trim();
    if (event.key === "Tab" && !event.shiftKey && !event.ctrlKey && !event.altKey && !event.metaKey) {
      if (suggestions.acceptSuggestion(Boolean(draft))) event.preventDefault();
      return;
    }
    if (event.key !== "Enter") return;
    if (draft) {
      event.preventDefault();
      commitTag(draft);
      suggestions.close();
    } else if (suggestions.isOpen()) {
      event.preventDefault();
    }
  });

  field.addEventListener("click", (event) => {
    if (event.target === field) input.focus();
  });

  value.value.split(",").forEach(addTag);
  renderTags();
  syncValue();
  form.addEventListener("submit", syncValue, { capture: true });
  value.type = "hidden";
  label.htmlFor = input.id;
  ui.hidden = false;
}
