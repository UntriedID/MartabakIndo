import { mountSearchSuggestions } from "./search-suggestions";

interface NoteMatch {
  public_id: string;
  title: string;
}

const picker = document.querySelector<HTMLElement>("[data-related-note-picker]");
if (picker) initNotePicker(picker);

function initNotePicker(picker: HTMLElement): void {
  const searchUi = picker.querySelector<HTMLElement>("[data-note-search-ui]");
  const search = picker.querySelector<HTMLInputElement>("[data-note-search]");
  const value = picker.querySelector<HTMLInputElement>("[data-note-value]");
  const clear = picker.querySelector<HTMLButtonElement>("[data-note-clear]");
  if (!searchUi || !search || !value || !clear) return;

  let selected = value.value ? { public_id: value.value, title: search.value } : undefined;
  const restoreTitle = () => { search.value = selected?.title ?? ""; };
  const selectNote = (note?: NoteMatch) => {
    selected = note;
    value.value = note?.public_id ?? "";
    clear.hidden = !note;
    restoreTitle();
  };

  const suggestions = mountSearchSuggestions<NoteMatch>(picker, search, {
    label: (note) => note.title,
    select: selectNote,
    initialQuery: () => {
      if (selected) search.select();
      return "";
    },
    loadingMessage: "Mencari catatan…",
    emptyMessage: "Tidak ada catatan yang cocok.",
  });
  if (!suggestions) return;

  search.addEventListener("input", () => suggestions.open(search.value.trim(), 200));
  search.addEventListener("blur", restoreTitle);
  search.addEventListener("keydown", (event) => {
    if (event.isComposing) return;
    if (event.key === "Escape" && event.defaultPrevented) restoreTitle();
    if (event.key === "Enter" && suggestions.isOpen()) event.preventDefault();
  });
  clear.addEventListener("click", () => {
    suggestions.close();
    selectNote();
    search.focus();
    suggestions.openSuggestions();
  });
  searchUi.hidden = false;
}
