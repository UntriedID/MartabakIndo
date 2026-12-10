interface EmbedSearchHit {
  public_id: string;
  title: string;
  post_type: string;
  post_type_label: string;
  course: string;
}

interface EmbedHeading {
  anchor: string;
  title: string;
  level: number;
}

interface EmbedSectionsResponse {
  public_id: string;
  title: string;
  post_type: string;
  post_type_label: string;
  headings: EmbedHeading[];
}

function cleanLabel(text: string): string {
  return text.replace(/[\r\n|\[\]]+/g, " ").replace(/\s+/g, " ").trim().slice(0, 140);
}

export function formatTransclusionToken(
  publicId: string,
  noteTitle: string,
  sectionAnchor = "",
  sectionTitle = "",
): string {
  const display = sectionTitle
    ? cleanLabel(`${noteTitle} — ${sectionTitle}`)
    : cleanLabel(noteTitle);
  const target = sectionAnchor ? `note:${publicId}#${sectionAnchor}` : `note:${publicId}`;
  return display ? `![[${target}|${display}]]` : `![[${target}]]`;
}

export function createNoteEmbedPicker(root: HTMLElement): ((onInsert: (token: string) => void) => void) | null {
  const config = root.querySelector<HTMLElement>("[data-embed-search-url]");
  const template = root.querySelector<HTMLTemplateElement>("[data-embed-picker-template]");
  const searchUrl = config?.dataset.embedSearchUrl;
  const sectionsTemplate = config?.dataset.embedSectionsTemplate;
  if (
    !searchUrl
    || !sectionsTemplate
    || !template
    || typeof HTMLDialogElement === "undefined"
    || typeof HTMLDialogElement.prototype.showModal !== "function"
  ) {
    return null;
  }

  let dialog: HTMLDialogElement | null = null;
  let currentCallback: ((token: string) => void) | null = null;

  const ensureDialog = (): HTMLDialogElement => {
    if (dialog) return dialog;
    const fragment = template.content.cloneNode(true) as DocumentFragment;
    const created = fragment.querySelector<HTMLDialogElement>("dialog");
    if (!created) throw new Error("Dialog sematkan catatan tidak ditemukan");
    document.body.append(fragment);
    dialog = created;

    const queryInput = created.querySelector<HTMLInputElement>("[data-embed-picker-query]");
    const status = created.querySelector<HTMLElement>("[data-embed-picker-status]");
    const resultsList = created.querySelector<HTMLUListElement>("[data-embed-picker-results]");
    const selectedBox = created.querySelector<HTMLElement>("[data-embed-picker-selected]");
    const selectedTitle = created.querySelector<HTMLElement>("[data-embed-picker-selected-title]");
    const sectionWrap = created.querySelector<HTMLElement>("[data-embed-picker-section-wrap]");
    const sectionSelect = created.querySelector<HTMLSelectElement>("[data-embed-picker-section]");
    const syntaxPreview = created.querySelector<HTMLElement>("[data-embed-picker-syntax]");
    const confirmBtn = created.querySelector<HTMLButtonElement>("[data-embed-picker-confirm]");
    const resetBtn = created.querySelector<HTMLButtonElement>("[data-embed-picker-reset]");

    let debounce: number | undefined;
    let searchAbort: AbortController | undefined;
    let sectionAbort: AbortController | undefined;
    let chosen: EmbedSectionsResponse | null = null;

    const updatePreview = () => {
      if (!chosen || !syntaxPreview) return;
      const anchor = sectionSelect?.value ?? "";
      const heading = chosen.headings.find((item) => item.anchor === anchor);
      syntaxPreview.textContent = formatTransclusionToken(
        chosen.public_id,
        chosen.title,
        anchor,
        heading?.title ?? "",
      );
    };

    const showSelection = (data: EmbedSectionsResponse) => {
      chosen = data;
      if (selectedTitle) selectedTitle.textContent = `${data.title} (${data.post_type_label})`;
      if (sectionWrap && sectionSelect) {
        const options = [new Option("Seluruh catatan", "")];
        for (const heading of data.headings) {
          const indent = heading.level > 2 ? `${"— ".repeat(Math.min(heading.level - 2, 3))}` : "";
          options.push(new Option(`${indent}${heading.title}`, heading.anchor));
        }
        sectionSelect.replaceChildren(...options);
        sectionSelect.value = "";
        sectionWrap.hidden = data.headings.length === 0;
      }
      if (resultsList) resultsList.hidden = true;
      if (selectedBox) selectedBox.hidden = false;
      updatePreview();
    };

    const loadSections = async (hit: EmbedSearchHit) => {
      sectionAbort?.abort();
      sectionAbort = new AbortController();
      const { signal } = sectionAbort;
      const endpoint = sectionsTemplate.replace("00000000-0000-0000-0000-000000000000", hit.public_id);
      if (status) status.textContent = "Memuat daftar bagian catatan…";
      try {
        const response = await fetch(new URL(endpoint, document.baseURI), { signal, redirect: "error" });
        if (!response.ok) throw new Error("Gagal memuat bagian");
        const data = await response.json() as EmbedSectionsResponse;
        if (signal.aborted) return;
        showSelection(data);
        if (status) {
          status.textContent = data.headings.length
            ? "Pilih seluruh catatan atau salah satu bagian judul, lalu klik Sisipkan."
            : "Siap disematkan. Klik Sisipkan untuk menaruh ke artikel.";
        }
      } catch {
        if (!signal.aborted && status) status.textContent = "Bagian catatan gagal dimuat.";
      }
    };

    const runSearch = async (query: string) => {
      searchAbort?.abort();
      searchAbort = new AbortController();
      const { signal } = searchAbort;
      const url = new URL(searchUrl, document.baseURI);
      if (query) url.searchParams.set("q", query);
      if (status) status.textContent = "Mencari catatan publik…";
      try {
        const response = await fetch(url, { signal, redirect: "error" });
        if (!response.ok) throw new Error("Pencarian gagal");
        const { results } = await response.json() as { results: EmbedSearchHit[] };
        if (signal.aborted) return;
        const items = results.map((hit) => {
          const li = document.createElement("li");
          const btn = document.createElement("button");
          btn.type = "button";
          btn.className = "flex w-full items-center justify-between gap-3 border-0 bg-transparent px-3 py-2 text-left text-sm text-ink hover:bg-surface";
          const title = document.createElement("span");
          title.className = "min-w-0 font-semibold";
          title.textContent = hit.title;
          const kind = document.createElement("span");
          kind.className = "shrink-0 text-xs text-muted";
          kind.textContent = hit.course ? `${hit.post_type_label} · ${hit.course}` : hit.post_type_label;
          btn.append(title, kind);
          btn.addEventListener("click", () => void loadSections(hit));
          li.append(btn);
          return li;
        });
        resultsList?.replaceChildren(...items);
        if (resultsList) resultsList.hidden = items.length === 0;
        if (status) {
          status.textContent = items.length
            ? `${items.length} catatan tersedia. Pilih salah satu.`
            : "Tidak ada catatan publik yang cocok.";
        }
      } catch {
        if (!signal.aborted && status) status.textContent = "Pencarian catatan gagal.";
      }
    };

    queryInput?.addEventListener("input", () => {
      window.clearTimeout(debounce);
      chosen = null;
      if (selectedBox) selectedBox.hidden = true;
      debounce = window.setTimeout(() => void runSearch(queryInput.value.trim()), 180);
    });

    sectionSelect?.addEventListener("change", updatePreview);

    confirmBtn?.addEventListener("click", () => {
      if (!chosen || !currentCallback) return;
      const anchor = sectionSelect?.value ?? "";
      const heading = chosen.headings.find((item) => item.anchor === anchor);
      const token = formatTransclusionToken(
        chosen.public_id,
        chosen.title,
        anchor,
        heading?.title ?? "",
      );
      const cb = currentCallback;
      currentCallback = null;
      created.close();
      cb(token);
    });

    resetBtn?.addEventListener("click", () => {
      chosen = null;
      if (selectedBox) selectedBox.hidden = true;
      if (resultsList && resultsList.childElementCount > 0) resultsList.hidden = false;
      queryInput?.focus();
    });

    created.addEventListener("click", (event) => {
      if (event.target === created) created.close();
    });

    created.addEventListener("close", () => {
      window.clearTimeout(debounce);
      searchAbort?.abort();
      sectionAbort?.abort();
    });

    (created as HTMLDialogElement & { __openFresh?: () => void }).__openFresh = () => {
      chosen = null;
      if (selectedBox) selectedBox.hidden = true;
      if (queryInput) queryInput.value = "";
      void runSearch("");
      queryInput?.focus();
    };

    return created;
  };

  return (onInsert) => {
    const dlg = ensureDialog() as HTMLDialogElement & { __openFresh?: () => void };
    currentCallback = onInsert;
    if (!dlg.open) dlg.showModal();
    dlg.__openFresh?.();
  };
}
