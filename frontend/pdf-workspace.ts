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

interface EmbedFile {
  public_id: string;
  name: string;
  preview_url: string;
}

interface EmbedPayload {
  public_id: string;
  title: string;
  title_html: string;
  url: string;
  author: string;
  post_type: string;
  post_type_label: string;
  course: string;
  summary_html: string;
  headings: EmbedHeading[];
  selected_section: string;
  selected_section_title: string;
  body_html: string;
  preview_url: string;
  files: EmbedFile[];
  embed_page: number;
}

function replacePdfIframe(frame: HTMLIFrameElement, target: string): HTMLIFrameElement {
  const next = document.createElement("iframe");
  next.className = frame.className;
  next.title = frame.title;
  for (const [key, value] of Object.entries(frame.dataset)) {
    if (value !== undefined) next.dataset[key] = value;
  }
  next.src = target;
  frame.replaceWith(next);
  return next;
}

export function mountNoteWorkspace(root: HTMLElement): void {
  const noteType = root.dataset.noteType ?? "pdf";
  const sidePanel = root.querySelector<HTMLElement>("[data-workspace-side]");
  const splitToggle = document.querySelector<HTMLAnchorElement>("[data-side-by-side-toggle]");

  let iframe = root.querySelector<HTMLIFrameElement>("[data-pdf-iframe]");
  const fileSelect = root.querySelector<HTMLSelectElement>("[data-pdf-file-select]");
  const pageJumpForm = root.querySelector<HTMLFormElement>("[data-pdf-page-jump]");
  const pageInput = root.querySelector<HTMLInputElement>("[data-pdf-page-input]");
  const openNewLink = root.querySelector<HTMLAnchorElement>("[data-pdf-open-new]");
  const composerFileField = root.querySelector<HTMLSelectElement | HTMLInputElement>("[data-pdf-composer] [name='note_file']");
  const composerPageField = root.querySelector<HTMLInputElement>("[data-pdf-composer] [name='pdf_page']");

  const tabs = Array.from(root.querySelectorAll<HTMLButtonElement>("[data-workspace-tab]"));
  const panels = Array.from(root.querySelectorAll<HTMLElement>("[data-workspace-panel]"));

  const filterButtons = Array.from(root.querySelectorAll<HTMLButtonElement>("[data-filter-pdf-page]"));
  const threadItems = Array.from(root.querySelectorAll<HTMLElement>("[data-pdf-thread]"));
  const emptyFilterNote = root.querySelector<HTMLElement>("[data-pdf-filter-empty]");

  const embedSearchInput = root.querySelector<HTMLInputElement>("[data-embed-search-input]");
  const embedSearchStatus = root.querySelector<HTMLElement>("[data-embed-search-status]");
  const embedSearchResults = root.querySelector<HTMLUListElement>("[data-embed-search-results]");
  const embedContainer = root.querySelector<HTMLElement>("[data-embed-container]");
  const embedType = root.querySelector<HTMLElement>("[data-embed-type]");
  const embedMeta = root.querySelector<HTMLElement>("[data-embed-meta]");
  const embedLink = root.querySelector<HTMLAnchorElement>("[data-embed-link]");
  const embedSectionWrap = root.querySelector<HTMLElement>("[data-embed-section-wrap]");
  const embedSectionSelect = root.querySelector<HTMLSelectElement>("[data-embed-section-select]");
  const embedPdfControls = root.querySelector<HTMLElement>("[data-embed-pdf-controls]");
  const embedPdfFileSelect = root.querySelector<HTMLSelectElement>("[data-embed-pdf-file]");
  const embedPdfJumpForm = root.querySelector<HTMLFormElement>("[data-embed-pdf-jump]");
  const embedPdfPageInput = root.querySelector<HTMLInputElement>("[data-embed-pdf-page]");
  const embedBody = root.querySelector<HTMLElement>("[data-embed-body]");
  const embedClear = root.querySelector<HTMLButtonElement>("[data-embed-clear]");

  const noteId = root.dataset.noteId ?? "";
  const embedSearchUrl = root.dataset.embedSearchUrl ?? "";
  const embedContentTemplate = root.dataset.embedContentTemplate ?? "";
  let currentFileId = root.dataset.initialFile ?? "";
  let currentPage = Math.max(1, Number.parseInt(root.dataset.initialPage ?? "1", 10) || 1);
  let currentEmbedId = root.dataset.initialEmbed ?? "";
  let currentEmbedSection = root.dataset.initialEmbedSection ?? "";
  let currentEmbedPage = Math.max(1, Number.parseInt(root.dataset.initialEmbedPage ?? "1", 10) || 1);
  let isSplitOpen = noteType === "pdf" || root.classList.contains("is-split");

  const updateUrlState = () => {
    const url = new URL(location.href);
    if (noteType === "pdf") {
      if (currentFileId) url.searchParams.set("file", currentFileId);
      else url.searchParams.delete("file");
      if (currentPage > 1) url.searchParams.set("page", String(currentPage));
      else url.searchParams.delete("page");
    } else {
      if (isSplitOpen && !currentEmbedId) url.searchParams.set("side", "1");
      else url.searchParams.delete("side");
    }

    if (currentEmbedId) {
      url.searchParams.set("embed", currentEmbedId);
      if (currentEmbedSection) url.searchParams.set("bagian", currentEmbedSection);
      else url.searchParams.delete("bagian");
      if (currentEmbedPage > 1) url.searchParams.set("embed_page", String(currentEmbedPage));
      else url.searchParams.delete("embed_page");
    } else {
      url.searchParams.delete("embed");
      url.searchParams.delete("bagian");
      url.searchParams.delete("embed_page");
    }
    history.replaceState(null, "", `${url.pathname}${url.search}${url.hash}`);
  };

  const setSplitOpen = (open: boolean) => {
    if (noteType === "pdf") return;
    isSplitOpen = open;
    root.classList.toggle("is-split", open);
    if (sidePanel) sidePanel.hidden = !open;
    if (splitToggle) {
      splitToggle.setAttribute("aria-expanded", String(open));
      splitToggle.textContent = open ? "Tutup tampilan berdampingan" : "Tampilan berdampingan";
    }
    updateUrlState();
  };

  splitToggle?.addEventListener("click", (event) => {
    if (event.defaultPrevented || event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) {
      return;
    }
    event.preventDefault();
    setSplitOpen(!isSplitOpen);
    if (isSplitOpen && !currentEmbedId) {
      embedSearchInput?.focus();
    }
  });

  const getBasePreviewUrl = (fileId?: string): string => {
    if (fileSelect && fileId) {
      const option = Array.from(fileSelect.options).find((item) => item.value === fileId);
      if (option?.dataset.previewUrl) return option.dataset.previewUrl;
    }
    if (fileSelect?.selectedOptions[0]?.dataset.previewUrl) {
      return fileSelect.selectedOptions[0].dataset.previewUrl;
    }
    return iframe?.dataset.baseUrl ?? "";
  };

  const navigatePdf = (page: number, fileId?: string) => {
    const safePage = Math.max(1, Math.min(10000, Math.floor(page) || 1));
    currentPage = safePage;
    if (fileId) {
      currentFileId = fileId;
      if (fileSelect && fileSelect.value !== fileId) fileSelect.value = fileId;
      if (composerFileField) composerFileField.value = fileId;
    }
    if (pageInput) pageInput.value = String(safePage);
    if (composerPageField) composerPageField.value = String(safePage);

    const base = getBasePreviewUrl(currentFileId);
    if (base && iframe) {
      const target = `${base}#page=${safePage}`;
      iframe.dataset.baseUrl = base;
      iframe = replacePdfIframe(iframe, target);
      if (openNewLink) openNewLink.href = target;
    }
    updateUrlState();
  };

  const setActiveTab = (name: string) => {
    for (const tab of tabs) {
      const active = tab.dataset.workspaceTab === name;
      tab.classList.toggle("is-active", active);
      tab.setAttribute("aria-selected", String(active));
    }
    for (const panel of panels) {
      panel.hidden = panel.dataset.workspacePanel !== name;
    }
  };

  for (const tab of tabs) {
    tab.addEventListener("click", () => {
      const target = tab.dataset.workspaceTab;
      if (target) setActiveTab(target);
    });
  }

  fileSelect?.addEventListener("change", () => {
    navigatePdf(1, fileSelect.value);
  });

  pageJumpForm?.addEventListener("submit", (event) => {
    event.preventDefault();
    const next = Number.parseInt(pageInput?.value ?? "1", 10);
    if (!Number.isNaN(next) && next >= 1) navigatePdf(next);
  });

  const applyPageFilter = (selected: string) => {
    for (const button of filterButtons) {
      const active = button.dataset.filterPdfPage === selected;
      button.classList.toggle("is-selected", active);
      button.setAttribute("aria-pressed", String(active));
    }
    let visible = 0;
    for (const item of threadItems) {
      const matches = selected === "all" || item.dataset.pdfPage === selected;
      item.hidden = !matches;
      if (matches) visible += 1;
    }
    if (emptyFilterNote) emptyFilterNote.hidden = visible > 0 || threadItems.length === 0;
    if (selected !== "all") {
      const parsed = Number.parseInt(selected, 10);
      if (!Number.isNaN(parsed)) navigatePdf(parsed);
    }
  };

  for (const button of filterButtons) {
    button.addEventListener("click", () => {
      applyPageFilter(button.dataset.filterPdfPage ?? "all");
    });
  }

  for (const jumpButton of root.querySelectorAll<HTMLButtonElement>("[data-jump-pdf-page]")) {
    jumpButton.addEventListener("click", () => {
      const page = Number.parseInt(jumpButton.dataset.jumpPdfPage ?? "1", 10);
      const fileId = jumpButton.dataset.jumpPdfFile || undefined;
      if (!Number.isNaN(page)) navigatePdf(page, fileId);
    });
  }

  const navigateEmbeddedPdf = (page: number, previewBase?: string) => {
    const safePage = Math.max(1, Math.min(10000, Math.floor(page) || 1));
    currentEmbedPage = safePage;
    if (embedPdfPageInput) embedPdfPageInput.value = String(safePage);
    const frame = embedBody?.querySelector<HTMLIFrameElement>("[data-embed-pdf-iframe]");
    const base = previewBase || embedPdfFileSelect?.value || frame?.dataset.baseUrl || "";
    if (frame && base) {
      frame.dataset.baseUrl = base;
      replacePdfIframe(frame, `${base}#page=${safePage}`);
    }
    updateUrlState();
  };

  embedPdfFileSelect?.addEventListener("change", () => {
    navigateEmbeddedPdf(1, embedPdfFileSelect.value);
  });

  embedPdfJumpForm?.addEventListener("submit", (event) => {
    event.preventDefault();
    const next = Number.parseInt(embedPdfPageInput?.value ?? "1", 10);
    if (!Number.isNaN(next) && next >= 1) navigateEmbeddedPdf(next);
  });

  const enhanceEmbeddedMermaid = () => {
    if (!embedBody) return;
    const blocks = embedBody.querySelectorAll("pre > code.language-mermaid");
    if (!blocks.length) return;
    import("./diagram").then(({ createDiagram }) => {
      for (const block of blocks) {
        try {
          block.parentElement?.replaceWith(createDiagram(block.textContent ?? ""));
        } catch {
          // Keep source readable if diagram rendering fails.
        }
      }
    }).catch(() => {});
  };
  enhanceEmbeddedMermaid();

  let searchDebounce: number | undefined;
  let searchAbort: AbortController | undefined;
  let contentAbort: AbortController | undefined;

  const renderEmbedPayload = (payload: EmbedPayload) => {
    if (!embedContainer || !embedBody) return;
    currentEmbedId = payload.public_id;
    currentEmbedSection = payload.selected_section;
    currentEmbedPage = payload.embed_page || 1;

    if (embedType) embedType.textContent = payload.post_type_label;
    if (embedMeta) {
      embedMeta.textContent = payload.course ? `${payload.author} · ${payload.course}` : payload.author;
    }
    if (embedLink) {
      embedLink.href = payload.selected_section ? `${payload.url}#${payload.selected_section}` : payload.url;
      embedLink.innerHTML = payload.title_html;
    }
    if (embedSectionWrap && embedSectionSelect) {
      if (payload.headings.length > 0) {
        const options = [new Option("Seluruh catatan", "")];
        for (const heading of payload.headings) {
          const level = Math.max(1, Math.min(6, Number(heading.level) || 2));
          const indent = level > 1 ? "\u00A0\u00A0".repeat(level - 1) : "";
          options.push(new Option(`${indent}H${level} · ${heading.title}`, heading.anchor));
        }
        embedSectionSelect.replaceChildren(...options);
        embedSectionSelect.value = payload.selected_section;
        embedSectionWrap.hidden = false;
      } else {
        embedSectionSelect.replaceChildren(new Option("Seluruh catatan", ""));
        embedSectionWrap.hidden = true;
      }
    }

    if (embedPdfControls) {
      const hasPdf = Boolean(payload.preview_url);
      embedPdfControls.hidden = !hasPdf;
      if (embedPdfFileSelect) {
        const fileOptions = (payload.files || []).map((file) => new Option(file.name, file.preview_url));
        embedPdfFileSelect.replaceChildren(...fileOptions);
        embedPdfFileSelect.hidden = fileOptions.length <= 1;
      }
      if (embedPdfPageInput) {
        embedPdfPageInput.value = String(currentEmbedPage);
      }
    }

    if (payload.body_html) {
      embedBody.innerHTML = payload.body_html;
      enhanceEmbeddedMermaid();
    } else if (payload.preview_url) {
      const wrapper = document.createElement("div");
      wrapper.className = "pdf-viewer pdf-viewer--embed border rounded overflow-hidden bg-surface";
      const frame = document.createElement("iframe");
      frame.className = "block w-full border-0";
      frame.dataset.embedPdfIframe = "";
      frame.dataset.baseUrl = payload.preview_url;
      frame.src = `${payload.preview_url}#page=${currentEmbedPage}`;
      frame.title = `Pratinjau PDF ${payload.title}`;
      wrapper.append(frame);
      embedBody.replaceChildren(wrapper);
    } else if (payload.summary_html) {
      const paragraph = document.createElement("p");
      paragraph.className = "mb-0";
      paragraph.innerHTML = payload.summary_html;
      embedBody.replaceChildren(paragraph);
    } else {
      const empty = document.createElement("p");
      empty.className = "text-secondary small mb-0";
      empty.textContent = "Catatan ini belum memiliki ringkasan atau isi teks.";
      embedBody.replaceChildren(empty);
    }

    embedContainer.hidden = false;
    updateUrlState();
  };

  const loadEmbeddedNote = async (targetId: string, section = "") => {
    if (!embedContentTemplate) return;
    contentAbort?.abort();
    contentAbort = new AbortController();
    const { signal } = contentAbort;
    const endpoint = embedContentTemplate.replace("00000000-0000-0000-0000-000000000000", targetId);
    const url = new URL(endpoint, document.baseURI);
    if (section) url.searchParams.set("bagian", section);

    if (embedSearchStatus) embedSearchStatus.textContent = "Memuat catatan…";
    try {
      const response = await fetch(url, { signal, redirect: "error" });
      if (!response.ok) throw new Error("Gagal memuat catatan");
      const payload = await response.json() as EmbedPayload;
      if (signal.aborted) return;
      renderEmbedPayload(payload);
      if (embedSearchStatus) {
        embedSearchStatus.textContent = payload.selected_section_title
          ? `Menampilkan bagian “${payload.selected_section_title}”.`
          : `Menampilkan “${payload.title}”.`;
      }
      if (embedSearchResults) embedSearchResults.hidden = true;
    } catch {
      if (!signal.aborted && embedSearchStatus) {
        embedSearchStatus.textContent = "Catatan tidak dapat dimuat.";
      }
    }
  };

  const runEmbedSearch = async (query: string) => {
    if (!embedSearchUrl || !embedSearchResults || !embedSearchStatus) return;
    searchAbort?.abort();
    searchAbort = new AbortController();
    const { signal } = searchAbort;
    const url = new URL(embedSearchUrl, document.baseURI);
    if (query) url.searchParams.set("q", query);
    if (noteId) url.searchParams.set("exclude", noteId);

    embedSearchStatus.textContent = "Mencari catatan…";
    try {
      const response = await fetch(url, { signal, redirect: "error" });
      if (!response.ok) throw new Error("Pencarian gagal");
      const { results } = await response.json() as { results: EmbedSearchHit[] };
      if (signal.aborted) return;

      const items = results.map((hit) => {
        const li = document.createElement("li");
        const button = document.createElement("button");
        button.type = "button";
        button.className = "pdf-embed-result-btn";
        const title = document.createElement("span");
        title.className = "min-w-0 fw-medium";
        title.textContent = hit.title;
        const badge = document.createElement("span");
        badge.className = "badge rounded-pill bg-body-tertiary text-body-secondary border flex-shrink-0";
        badge.textContent = hit.post_type_label;
        button.append(title, badge);
        button.addEventListener("click", () => {
          void loadEmbeddedNote(hit.public_id, "");
        });
        li.append(button);
        return li;
      });
      embedSearchResults.replaceChildren(...items);
      embedSearchResults.hidden = items.length === 0;
      embedSearchStatus.textContent = items.length
        ? `${items.length} catatan tersedia. Pilih untuk menyematkan.`
        : "Tidak ada catatan publik yang cocok.";
    } catch {
      if (!signal.aborted) {
        embedSearchStatus.textContent = "Pencarian catatan gagal.";
      }
    }
  };

  embedSearchInput?.addEventListener("focus", () => {
    if (embedSearchResults && embedSearchResults.childElementCount === 0) {
      void runEmbedSearch(embedSearchInput.value.trim());
    } else if (embedSearchResults && embedSearchResults.childElementCount > 0) {
      embedSearchResults.hidden = false;
    }
  });

  embedSearchInput?.addEventListener("input", () => {
    window.clearTimeout(searchDebounce);
    const query = embedSearchInput.value.trim();
    searchDebounce = window.setTimeout(() => void runEmbedSearch(query), 200);
  });

  embedSectionSelect?.addEventListener("change", () => {
    if (!currentEmbedId) return;
    void loadEmbeddedNote(currentEmbedId, embedSectionSelect.value);
  });

  embedClear?.addEventListener("click", () => {
    currentEmbedId = "";
    currentEmbedSection = "";
    currentEmbedPage = 1;
    if (embedContainer) embedContainer.hidden = true;
    if (embedPdfControls) embedPdfControls.hidden = true;
    if (embedBody) embedBody.replaceChildren();
    if (embedSearchStatus) {
      embedSearchStatus.textContent = "Pilih catatan publik (artikel atau PDF) untuk membuka isi atau bagian tertentu berdampingan.";
    }
    updateUrlState();
  });
}
