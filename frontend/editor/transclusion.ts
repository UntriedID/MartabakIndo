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
  level: number | string;
}

interface EmbedSectionsResponse {
  public_id: string;
  title: string;
  post_type: string;
  post_type_label: string;
  headings: EmbedHeading[];
}

interface EmbedContentPayload {
  public_id: string;
  title: string;
  post_type: string;
  post_type_label: string;
  headings: EmbedHeading[];
  selected_section: string;
  selected_section_title: string;
  body_html: string;
  preview_url: string;
  summary_html: string;
}

function cleanLabel(text: string): string {
  return text.replace(/[\r\n|\[\]]+/g, " ").replace(/\s+/g, " ").trim().slice(0, 140);
}

export function formatHeadingOptionLabel(heading: EmbedHeading): string {
  const level = Math.max(1, Math.min(6, Number(heading.level) || 2));
  const indent = level > 1 ? "\u00A0\u00A0".repeat(level - 1) : "";
  return `${indent}H${level} · ${heading.title}`;
}

export function formatTransclusionToken(
  publicId: string,
  noteTitle: string,
  sectionAnchor = "",
  sectionTitle = "",
  customLabel = "",
): string {
  const manual = cleanLabel(customLabel);
  const display = manual || (
    sectionTitle
      ? cleanLabel(`${noteTitle} — ${sectionTitle}`)
      : cleanLabel(noteTitle)
  );
  const target = sectionAnchor ? `note:${publicId}#${sectionAnchor}` : `note:${publicId}`;
  return display ? `![[${target}|${display}]]` : `![[${target}]]`;
}

function renderMermaidInside(container: HTMLElement): void {
  const blocks = container.querySelectorAll("pre > code.language-mermaid");
  if (!blocks.length) return;
  void import("../diagram").then(({ createDiagram }) => {
    for (const block of blocks) {
      try {
        block.parentElement?.replaceWith(createDiagram(block.textContent ?? ""));
      } catch {
        // Keep Mermaid source readable if diagram rendering fails.
      }
    }
  }).catch(() => {});
}

function renderEmbedContentPreview(container: HTMLElement, payload: EmbedContentPayload): void {
  if (payload.body_html) {
    container.innerHTML = payload.body_html;
    renderMermaidInside(container);
    return;
  }
  if (payload.preview_url) {
    const fragment = document.createDocumentFragment();
    if (payload.summary_html) {
      const summary = document.createElement("p");
      summary.className = "text-xs text-muted mb-2";
      summary.innerHTML = payload.summary_html;
      fragment.append(summary);
    }
    const wrapper = document.createElement("div");
    wrapper.className = "pdf-viewer pdf-viewer--picker border rounded overflow-hidden bg-surface";
    const frame = document.createElement("iframe");
    frame.className = "block w-full border-0";
    frame.src = payload.preview_url;
    frame.title = `Pratinjau PDF ${payload.title}`;
    wrapper.append(frame);
    fragment.append(wrapper);
    container.replaceChildren(fragment);
    return;
  }
  if (payload.summary_html) {
    const paragraph = document.createElement("p");
    paragraph.className = "mb-0 text-sm";
    paragraph.innerHTML = payload.summary_html;
    container.replaceChildren(paragraph);
    return;
  }
  const empty = document.createElement("p");
  empty.className = "mb-0 text-xs text-muted";
  empty.textContent = "Catatan atau bagian ini belum memiliki isi untuk dipratinjau.";
  container.replaceChildren(empty);
}

export function createNoteEmbedPicker(root: HTMLElement): ((onInsert: (token: string) => void) => void) | null {
  const config = root.querySelector<HTMLElement>("[data-embed-search-url]");
  const template = root.querySelector<HTMLTemplateElement>("[data-embed-picker-template]");
  const searchUrl = config?.dataset.embedSearchUrl;
  const sectionsTemplate = config?.dataset.embedSectionsTemplate;
  const contentTemplate = config?.dataset.embedContentTemplate ?? "";
  const hostId = config?.dataset.embedHostId ?? "";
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
    const labelInput = created.querySelector<HTMLInputElement>("[data-embed-picker-label]");
    const previewWrap = created.querySelector<HTMLElement>("[data-embed-picker-preview-wrap]");
    const previewStatus = created.querySelector<HTMLElement>("[data-embed-picker-preview-status]");
    const previewBody = created.querySelector<HTMLElement>("[data-embed-picker-preview]");
    const syntaxPreview = created.querySelector<HTMLElement>("[data-embed-picker-syntax]");
    const confirmBtn = created.querySelector<HTMLButtonElement>("[data-embed-picker-confirm]");
    const resetBtns = Array.from(created.querySelectorAll<HTMLButtonElement>("[data-embed-picker-reset]"));

    let debounce: number | undefined;
    let searchAbort: AbortController | undefined;
    let sectionAbort: AbortController | undefined;
    let previewAbort: AbortController | undefined;
    let chosen: EmbedSectionsResponse | null = null;

    const updateSyntax = () => {
      if (!chosen || !syntaxPreview) return;
      const anchor = sectionSelect?.value ?? "";
      const heading = chosen.headings.find((item) => item.anchor === anchor);
      syntaxPreview.textContent = formatTransclusionToken(
        chosen.public_id,
        chosen.title,
        anchor,
        heading?.title ?? "",
        labelInput?.value ?? "",
      );
    };

    const loadContentPreview = async (publicId: string, anchor: string) => {
      if (!contentTemplate || !previewBody || !previewWrap) return;
      previewAbort?.abort();
      previewAbort = new AbortController();
      const { signal } = previewAbort;
      const endpoint = contentTemplate.replace("00000000-0000-0000-0000-000000000000", publicId);
      const url = new URL(endpoint, document.baseURI);
      if (anchor) url.searchParams.set("bagian", anchor);
      previewWrap.hidden = false;
      if (previewStatus) previewStatus.textContent = "Memuat pratinjau…";
      try {
        const response = await fetch(url, { signal, redirect: "error" });
        if (!response.ok) throw new Error("Pratinjau gagal dimuat");
        const payload = await response.json() as EmbedContentPayload;
        if (signal.aborted) return;
        renderEmbedContentPreview(previewBody, payload);
        if (previewStatus) {
          previewStatus.textContent = payload.selected_section_title
            ? `Heading: ${payload.selected_section_title}`
            : "Seluruh catatan";
        }
      } catch {
        if (signal.aborted) return;
        if (previewStatus) previewStatus.textContent = "Pratinjau gagal dimuat";
        const err = document.createElement("p");
        err.className = "mb-0 text-xs text-muted";
        err.textContent = "Pratinjau isi catatan tidak dapat dimuat saat ini.";
        previewBody.replaceChildren(err);
      }
    };

    const showSelection = (data: EmbedSectionsResponse) => {
      chosen = data;
      if (selectedTitle) selectedTitle.textContent = `${data.title} (${data.post_type_label})`;
      if (labelInput) labelInput.value = "";
      if (sectionWrap && sectionSelect) {
        const options = [new Option("Seluruh catatan", "")];
        for (const heading of data.headings) {
          options.push(new Option(formatHeadingOptionLabel(heading), heading.anchor));
        }
        sectionSelect.replaceChildren(...options);
        sectionSelect.value = "";
        sectionWrap.hidden = data.headings.length === 0;
      }
      if (resultsList) resultsList.hidden = true;
      if (selectedBox) selectedBox.hidden = false;
      updateSyntax();
      void loadContentPreview(data.public_id, "");
    };

    const loadSections = async (hit: EmbedSearchHit) => {
      sectionAbort?.abort();
      sectionAbort = new AbortController();
      const { signal } = sectionAbort;
      const endpoint = sectionsTemplate.replace("00000000-0000-0000-0000-000000000000", hit.public_id);
      if (status) status.textContent = "Memuat daftar heading catatan…";
      try {
        const response = await fetch(new URL(endpoint, document.baseURI), { signal, redirect: "error" });
        if (!response.ok) throw new Error("Gagal memuat bagian");
        const data = await response.json() as EmbedSectionsResponse;
        if (signal.aborted) return;
        showSelection(data);
        if (status) {
          status.textContent = data.headings.length
            ? "Pilih seluruh catatan atau heading tertentu, cek pratinjau, lalu klik Sisipkan."
            : "Pratinjau siap. Klik Sisipkan untuk menaruh ke tulisan.";
        }
      } catch {
        if (!signal.aborted && status) status.textContent = "Daftar heading catatan gagal dimuat.";
      }
    };

    const runSearch = async (query: string) => {
      searchAbort?.abort();
      searchAbort = new AbortController();
      const { signal } = searchAbort;
      const url = new URL(searchUrl, document.baseURI);
      if (query) url.searchParams.set("q", query);
      if (hostId) url.searchParams.set("exclude", hostId);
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
      previewAbort?.abort();
      if (selectedBox) selectedBox.hidden = true;
      debounce = window.setTimeout(() => void runSearch(queryInput.value.trim()), 180);
    });

    sectionSelect?.addEventListener("change", () => {
      updateSyntax();
      if (chosen) void loadContentPreview(chosen.public_id, sectionSelect.value);
    });

    labelInput?.addEventListener("input", updateSyntax);

    confirmBtn?.addEventListener("click", () => {
      if (!chosen || !currentCallback) return;
      const anchor = sectionSelect?.value ?? "";
      const heading = chosen.headings.find((item) => item.anchor === anchor);
      const token = formatTransclusionToken(
        chosen.public_id,
        chosen.title,
        anchor,
        heading?.title ?? "",
        labelInput?.value ?? "",
      );
      const cb = currentCallback;
      currentCallback = null;
      created.close();
      cb(token);
    });

    for (const resetBtn of resetBtns) {
      resetBtn.addEventListener("click", () => {
        chosen = null;
        previewAbort?.abort();
        if (selectedBox) selectedBox.hidden = true;
        if (resultsList && resultsList.childElementCount > 0) resultsList.hidden = false;
        queryInput?.focus();
      });
    }

    created.addEventListener("click", (event) => {
      if (event.target === created) created.close();
    });

    created.addEventListener("close", () => {
      window.clearTimeout(debounce);
      searchAbort?.abort();
      sectionAbort?.abort();
      previewAbort?.abort();
    });

    (created as HTMLDialogElement & { __openFresh?: () => void }).__openFresh = () => {
      chosen = null;
      previewAbort?.abort();
      if (selectedBox) selectedBox.hidden = true;
      if (previewBody) previewBody.replaceChildren();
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
