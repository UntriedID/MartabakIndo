interface SearchOptions<Result> {
  label: (result: Result) => string;
  select: (result: Result) => void;
  initialQuery: () => string;
  filter?: (result: Result) => boolean;
  createOption?: (query: string, matches: Result[]) => { value: Result; label: string } | null;
  loadingMessage: string;
  emptyMessage: string;
}

export function mountSearchSuggestions<Result>(
  picker: HTMLElement,
  input: HTMLInputElement,
  options: SearchOptions<Result>,
) {
  const { searchUrl } = picker.dataset;
  const menu = picker.querySelector<HTMLElement>("[data-search-menu]");
  const list = picker.querySelector<HTMLUListElement>("[data-search-results]");
  const status = picker.querySelector<HTMLElement>("[data-search-status]");
  if (!searchUrl || !menu || !list || !status) return;

  let debounce: number | undefined;
  let pending: AbortController | undefined;
  let items: HTMLLIElement[] = [];
  let activeIndex = -1;
  let queuedDirection = 0;

  const reset = () => {
    window.clearTimeout(debounce);
    pending?.abort();
    queuedDirection = 0;
    activeIndex = -1;
    items = [];
    input.removeAttribute("aria-activedescendant");
    list.replaceChildren();
  };

  const isOpen = () => !menu.hidden;
  const close = () => {
    reset();
    menu.hidden = true;
    input.setAttribute("aria-expanded", "false");
  };

  const acceptSuggestion = (allowFirst = false) => {
    const item = items[activeIndex] ?? (allowFirst ? items[0] : undefined);
    if (!item) return false;
    item.click();
    return true;
  };

  const moveActive = (direction: number) => {
    if (!items.length) {
      queuedDirection = direction;
      return;
    }
    items[activeIndex]?.setAttribute("aria-selected", "false");
    const last = items.length - 1;
    const next = activeIndex < 0 && direction < 0 ? last : activeIndex + direction;
    activeIndex = Math.max(0, Math.min(last, next));
    const item = items[activeIndex];
    item.setAttribute("aria-selected", "true");
    input.setAttribute("aria-activedescendant", item.id);
    item.scrollIntoView({ block: "nearest" });
  };

  const load = async (query: string) => {
    pending = new AbortController();
    const { signal } = pending;
    const url = new URL(searchUrl, document.baseURI);
    if (query) url.searchParams.set("q", query);

    try {
      const response = await fetch(url, { signal, redirect: "error" });
      if (!response.ok) throw new Error("Pencarian gagal");
      const { results } = await response.json() as { results: Result[] };
      if (signal.aborted) return;

      const matches = options.filter ? results.filter(options.filter) : results;
      const entries: Array<{ value: Result; label: string; isCreate?: boolean }> = matches.map((match) => ({
        value: match,
        label: options.label(match),
      }));
      const created = options.createOption?.(query, matches);
      if (created) entries.push({ ...created, isCreate: true });

      items = entries.map((entry, index) => {
        const item = document.createElement("li");
        item.id = `${list.id}-${index}`;
        item.className = entry.isCreate
          ? "cursor-pointer wrap-break-word px-3 py-2 text-sm font-medium text-ink hover:bg-surface aria-selected:bg-surface"
          : "cursor-pointer wrap-break-word px-3 py-2 text-sm hover:bg-surface aria-selected:bg-surface";
        item.setAttribute("role", "option");
        item.setAttribute("aria-selected", "false");
        item.textContent = entry.label;
        item.addEventListener("mousedown", (event) => event.preventDefault());
        item.addEventListener("click", () => {
          close();
          options.select(entry.value);
        });
        return item;
      });
      list.replaceChildren(...items);
      status.textContent = items.length ? `${items.length} pilihan tersedia.` : options.emptyMessage;
      status.classList.toggle("sr-only", items.length > 0);
      if (queuedDirection && items.length) moveActive(queuedDirection);
    } catch {
      if (!signal.aborted) status.textContent = "Pencarian gagal. Coba ubah kata kunci atau muat ulang halaman.";
    }
  };

  const open = (query: string, delay = 0) => {
    reset();
    menu.hidden = false;
    input.setAttribute("aria-expanded", "true");
    status.classList.remove("sr-only");
    status.textContent = options.loadingMessage;
    debounce = window.setTimeout(() => void load(query), delay);
  };

  const openSuggestions = () => {
    if (!isOpen()) open(options.initialQuery());
  };

  input.addEventListener("focus", openSuggestions);
  input.addEventListener("click", openSuggestions);
  input.addEventListener("blur", close);
  input.addEventListener("keydown", (event) => {
    if (event.isComposing) return;
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      openSuggestions();
      moveActive(event.key === "ArrowDown" ? 1 : -1);
    } else if (event.key === "Escape" && isOpen()) {
      event.preventDefault();
      close();
    } else if (event.key === "Enter" && acceptSuggestion()) {
      event.preventDefault();
    }
  });

  return { open, close, isOpen, openSuggestions, acceptSuggestion };
}
