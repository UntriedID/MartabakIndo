interface SearchHit {
  title: string;
  url: string;
  kind: string;
}

export function mountGlobalSearch(template: HTMLTemplateElement): (trigger: HTMLAnchorElement) => void {
  const fragment = template.content.cloneNode(true) as DocumentFragment;
  const dialog = fragment.querySelector<HTMLDialogElement>("dialog");
  const input = fragment.querySelector<HTMLInputElement>("#search-dialog-query");
  const list = fragment.querySelector<HTMLUListElement>("#search-dialog-results");
  const status = fragment.querySelector<HTMLElement>("[data-search-status]");
  const footer = fragment.querySelector<HTMLElement>("[data-search-footer]");
  const api = dialog?.dataset.searchApi;
  if (!dialog || !input || !list || !status || !footer || !api) throw new Error("Pencarian belum tersedia");
  document.body.append(fragment);

  let opener: HTMLAnchorElement | undefined;
  let debounce: number | undefined;
  let pending: AbortController | undefined;

  const cancelSearch = () => {
    window.clearTimeout(debounce);
    pending?.abort();
  };

  const loadResults = async (query: string) => {
    pending = new AbortController();
    const { signal } = pending;
    const url = new URL(api, document.baseURI);
    url.searchParams.set("q", query);
    try {
      const response = await fetch(url, { signal, redirect: "error" });
      if (!response.ok) throw new Error("Pencarian gagal");
      const { results } = await response.json() as { results: SearchHit[] };
      if (signal.aborted) return;

      for (const result of results) {
        const item = document.createElement("li");
        const link = document.createElement("a");
        const title = document.createElement("span");
        const kind = document.createElement("span");
        link.href = result.url;
        link.className = "flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1 rounded-md px-2 py-3 text-ink no-underline hover:bg-surface focus-visible:bg-surface";
        title.className = "min-w-0 wrap-break-word font-semibold";
        kind.className = "text-sm text-muted";
        title.textContent = result.title;
        kind.textContent = result.kind;
        link.append(title, kind);
        item.append(link);
        list.append(item);
      }
      status.textContent = results.length ? `${results.length} hasil ditampilkan.` : "Tidak ada hasil yang cocok.";
      footer.hidden = results.length === 0;
    } catch {
      if (!signal.aborted) {
        status.textContent = "Pencarian langsung gagal. Coba buka halaman hasil.";
        footer.hidden = false;
      }
    }
  };

  const refresh = () => {
    cancelSearch();
    list.replaceChildren();
    footer.hidden = true;
    const query = input.value.trim();
    if (query.length < 2) {
      status.textContent = "Masukkan minimal dua karakter.";
      return;
    }
    status.textContent = "Mencari…";
    debounce = window.setTimeout(() => void loadResults(query), 220);
  };

  input.addEventListener("input", (event) => {
    if (!(event instanceof InputEvent) || !event.isComposing) refresh();
  });
  input.addEventListener("compositionend", refresh);
  dialog.addEventListener("click", (event) => {
    if (event.target === dialog) dialog.close();
  });
  dialog.addEventListener("close", () => {
    cancelSearch();
    opener?.focus();
  });
  dialog.addEventListener("keydown", (event) => {
    if (event.isComposing) return;
    if (event.key === "Escape") {
      event.preventDefault();
      dialog.close();
      return;
    }
    if (event.key !== "ArrowDown" && event.key !== "ArrowUp") return;
    const links = [...list.querySelectorAll<HTMLAnchorElement>("a")];
    const focused = links.findIndex((link) => link === document.activeElement);
    if (!links.length || (focused < 0 && document.activeElement !== input)) return;
    event.preventDefault();
    if (event.key === "ArrowDown") links[Math.min(focused + 1, links.length - 1)].focus();
    else if (focused === 0) input.focus();
    else (links[focused - 1] ?? links[links.length - 1]).focus();
  });

  return (trigger) => {
    if (dialog.open) return;
    opener = trigger;
    dialog.showModal();
    input.focus();
    refresh();
  };
}
