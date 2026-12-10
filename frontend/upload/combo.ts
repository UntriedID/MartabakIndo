import { mountSearchSuggestions } from "../search-suggestions";

function mountSingleComboPicker(form: HTMLFormElement, picker: HTMLElement): void {
  const value = picker.querySelector<HTMLInputElement>("[data-combo-value]");
  const label = picker.querySelector<HTMLLabelElement>("[data-combo-label]");
  const ui = picker.querySelector<HTMLElement>("[data-combo-ui]");
  const field = picker.querySelector<HTMLElement>("[data-combo-field]");
  const input = picker.querySelector<HTMLInputElement>("[data-combo-query]");
  const chipSlot = picker.querySelector<HTMLElement>("[data-combo-chip]");
  if (!value || !label || !ui || !field || !input || !chipSlot) return;

  const allowCreate = picker.dataset.allowCreate === "1";
  const itemLabel = picker.dataset.itemLabel || "pilihan";
  const defaultPlaceholder = input.placeholder;
  let selected = "";

  const normalize = (text: string) => text.replace(/\s+/g, " ").trim();

  const syncValue = () => {
    const draft = normalize(input.value);
    value.value = selected || draft;
  };

  const renderChip = () => {
    if (!selected) {
      chipSlot.replaceChildren();
      input.placeholder = defaultPlaceholder;
      return;
    }
    const chip = document.createElement("span");
    chip.className = "badge rounded-pill bg-body-tertiary text-body border d-inline-flex align-items-center gap-1 tag-chip max-w-full";
    const text = document.createElement("span");
    text.className = "min-w-0 wrap-break-word";
    text.textContent = selected;
    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "tag-picker-remove";
    remove.textContent = "×";
    remove.setAttribute("aria-label", `Hapus ${itemLabel} ${selected}`);
    remove.addEventListener("click", () => {
      selected = "";
      renderChip();
      syncValue();
      input.focus();
      suggestions?.open("", 0);
    });
    chip.append(text, remove);
    chipSlot.replaceChildren(chip);
    input.placeholder = "";
  };

  const commit = (text: string) => {
    const cleaned = normalize(text);
    if (!cleaned) return;
    selected = cleaned;
    input.value = "";
    renderChip();
    syncValue();
  };

  const suggestions = mountSearchSuggestions<string>(picker, input, {
    label: (name) => name,
    select: commit,
    initialQuery: () => normalize(input.value),
    filter: (name) => name.toLowerCase() !== selected.toLowerCase(),
    createOption: allowCreate
      ? (query, matches) => {
        const cleaned = normalize(query);
        if (!cleaned) return null;
        const folded = cleaned.toLowerCase();
        const exists = matches.some((item) => item.toLowerCase() === folded)
          || selected.toLowerCase() === folded;
        if (exists) return null;
        return { value: cleaned, label: `+ Tambah “${cleaned}”` };
      }
      : undefined,
    loadingMessage: `Mencari ${itemLabel}…`,
    emptyMessage: allowCreate
      ? `Belum ada di daftar. Tekan Enter untuk menambahkan ${itemLabel} baru.`
      : `Tidak ada ${itemLabel} yang cocok.`,
  });
  if (!suggestions) return;

  const onInput = () => {
    const draft = normalize(input.value);
    if (draft && selected) {
      selected = "";
      renderChip();
    }
    syncValue();
    suggestions.open(draft, 180);
  };

  input.addEventListener("input", (event) => {
    if (!(event instanceof InputEvent) || !event.isComposing) onInput();
  });
  input.addEventListener("compositionend", onInput);
  input.addEventListener("keydown", (event) => {
    if (event.defaultPrevented || event.isComposing) return;
    if (event.key === "Backspace" && !input.value && selected) {
      selected = "";
      renderChip();
      syncValue();
      suggestions.open("", 0);
      return;
    }
    const draft = normalize(input.value);
    if (event.key === "Tab" && !event.shiftKey && !event.ctrlKey && !event.altKey && !event.metaKey) {
      if (suggestions.acceptSuggestion(Boolean(draft))) event.preventDefault();
      return;
    }
    if (event.key !== "Enter") return;
    if (draft) {
      event.preventDefault();
      commit(draft);
      suggestions.close();
    } else if (suggestions.isOpen()) {
      event.preventDefault();
    }
  });

  field.addEventListener("click", (event) => {
    if (event.target === field) input.focus();
  });

  const initial = normalize(value.value);
  if (initial) selected = initial;
  renderChip();
  syncValue();
  form.addEventListener("submit", syncValue, { capture: true });
  value.type = "hidden";
  label.htmlFor = input.id;
  ui.hidden = false;
}

export function mountComboPickers(form: HTMLFormElement): void {
  for (const picker of form.querySelectorAll<HTMLElement>("[data-combo-picker]")) {
    mountSingleComboPicker(form, picker);
  }
}
