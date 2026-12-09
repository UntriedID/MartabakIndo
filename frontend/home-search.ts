interface SearchHit {
  title: string;
  url: string;
  kind: string;
}

export function mountHomeSearch(container: HTMLElement): void {
  const api = container.dataset.searchApi;
  const input = container.querySelector<HTMLInputElement>("[data-home-search-input]");
  const menu = container.querySelector<HTMLElement>("[data-home-search-menu]");
  const list = container.querySelector<HTMLUListElement>("[data-home-search-results]");
  const status = container.querySelector<HTMLElement>("[data-home-search-status]");
  const footer = container.querySelector<HTMLElement>("[data-home-search-footer]");
  const allLink = container.querySelector<HTMLAnchorElement>("[data-home-search-all]");
  const baseSearchHref = allLink?.getAttribute("href");
  if (!api || !input || !menu || !list || !status || !footer || !allLink || !baseSearchHref) return;

  let debounce: number | undefined;
  let pending: AbortController | undefined;
  let lastQuery = "";

  const cancel = () => {
    window.clearTimeout(debounce);
    pending?.abort();
  };

  const close = () => {
    cancel();
    menu.hidden = true;
    input.setAttribute("aria-expanded", "false");
  };

  const open = () => {
    menu.hidden = false;
    input.setAttribute("aria-expanded", "true");
  };

  const updateAllLink = (query: string) => {
    const target = new URL(baseSearchHref, document.baseURI);
    target.searchParams.set("q", query);
    allLink.href = `${target.pathname}${target.search}`;
  };

  const renderHits = (results: SearchHit[], query: string) => {
    const items = results.map((result) => {
      const item = document.createElement("li");
      const link = document.createElement("a");
      const title = document.createElement("span");
      const kind = document.createElement("span");

      link.href = result.url;
      link.className = "home-search-hit";
      title.className = "home-search-hit__title";
      title.textContent = result.title;
      kind.className = "badge rounded-pill bg-body-tertiary text-body-secondary border home-search-hit__kind";
      kind.textContent = result.kind;

      link.append(title, kind);
      item.append(link);
      return item;
    });
    list.replaceChildren(...items);
    status.textContent = results.length
      ? `${results.length} hasil ditemukan dari catatan dan forum.`
      : `Tidak ada hasil yang cocok untuk “${query}”.`;
    status.classList.toggle("sr-only", results.length > 0);
    updateAllLink(query);
    footer.hidden = false;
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
      lastQuery = query;
      renderHits(results, query);
    } catch {
      if (!signal.aborted) {
        list.replaceChildren();
        status.classList.remove("sr-only");
        status.textContent = "Pencarian langsung gagal. Tekan Enter untuk melihat halaman hasil.";
        updateAllLink(query);
        footer.hidden = false;
      }
    }
  };

  const refresh = () => {
    cancel();
    const query = input.value.trim();
    if (query.length < 2) {
      lastQuery = "";
      list.replaceChildren();
      footer.hidden = true;
      close();
      return;
    }
    open();
    status.classList.remove("sr-only");
    status.textContent = "Mencari catatan dan forum…";
    footer.hidden = true;
    debounce = window.setTimeout(() => void loadResults(query), 180);
  };

  input.addEventListener("input", (event) => {
    if (!(event instanceof InputEvent) || !event.isComposing) refresh();
  });
  input.addEventListener("compositionend", refresh);
  input.addEventListener("focus", () => {
    const query = input.value.trim();
    if (query.length >= 2) {
      if (query === lastQuery && (list.childElementCount > 0 || !footer.hidden)) {
        open();
      } else {
        refresh();
      }
    }
  });

  container.addEventListener("keydown", (event) => {
    if (event.isComposing) return;
    if (event.key === "Escape" && !menu.hidden) {
      event.preventDefault();
      close();
      input.focus();
      return;
    }
    if (menu.hidden || (event.key !== "ArrowDown" && event.key !== "ArrowUp")) return;
    const links = [...menu.querySelectorAll<HTMLAnchorElement>("a")];
    if (!links.length) return;
    const focused = links.findIndex((link) => link === document.activeElement);
    if (focused < 0 && document.activeElement !== input) return;
    event.preventDefault();
    if (event.key === "ArrowDown") {
      links[Math.min(focused + 1, links.length - 1)].focus();
    } else if (focused <= 0) {
      input.focus();
    } else {
      links[focused - 1].focus();
    }
  });

  document.addEventListener("click", (event) => {
    if (!menu.hidden && event.target instanceof Node && !container.contains(event.target)) {
      close();
    }
  });
}
