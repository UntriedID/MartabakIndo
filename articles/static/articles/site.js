(() => {
  const pages = [...document.querySelectorAll("[data-wizard-page]")];
  const presetTags = document.querySelector("[data-preset-tags]");
  document.querySelectorAll("[data-tag-preset]").forEach((button) => {
    button.addEventListener("click", () => {
      if (!presetTags) return;
      const tags = presetTags.value.split(",").map((tag) => tag.trim()).filter(Boolean);
      const newTag = button.dataset.tagPreset;
      if (!tags.some((tag) => tag.toLowerCase() === newTag.toLowerCase())) tags.push(newTag);
      presetTags.value = tags.join(", ");
      presetTags.focus();
    });
  });
  const indicators = [...document.querySelectorAll("[data-step-indicator]")];
  const uploadForm = document.querySelector("[data-upload-form]");
  let currentStep = 1;

  function setStep(step, scroll = true) {
    currentStep = Math.min(3, Math.max(1, step));
    pages.forEach((page) => {
      const active = Number(page.dataset.wizardPage) === currentStep;
      page.hidden = !active;
      page.classList.toggle("is-active", active);
    });
    indicators.forEach((item) => {
      const number = Number(item.dataset.stepIndicator);
      item.classList.toggle("is-active", number === currentStep);
      item.classList.toggle("is-done", number < currentStep);
      item.classList.toggle("text-bg-primary", number === currentStep);
      item.classList.toggle("text-bg-secondary", number !== currentStep);
      if (number === currentStep) {
        item.setAttribute("aria-current", "step");
      } else {
        item.removeAttribute("aria-current");
      }
    });
    if (scroll) uploadForm?.scrollIntoView({ behavior: "auto", block: "start" });
  }

  function selectedType() {
    return uploadForm?.querySelector('input[name="post_type"]:checked')?.value || "";
  }
  function updateContentSections() {
    const type = selectedType();
    const fileSection = document.querySelector("[data-file-section]");
    const articleSection = document.querySelector("[data-article-section]");
    if (fileSection) fileSection.hidden = type !== "pdf";
    if (articleSection) articleSection.hidden = type !== "article";
    const hint = document.querySelector("[data-file-hint]");
    if (hint) hint.textContent = "PDF maksimal 50 MB per file";
  }
  uploadForm?.querySelectorAll('input[name="post_type"]').forEach((input) => {
    input.addEventListener("change", () => {
      uploadForm.querySelectorAll(".type-choice").forEach((card) => card.classList.remove("is-selected"));
      input.closest(".type-choice")?.classList.add("is-selected");
      updateContentSections();
    });
  });
  updateContentSections();

  document.querySelectorAll("[data-step-next]").forEach((button) => {
    button.addEventListener("click", () => {
      if (currentStep === 1 && !selectedType()) {
        uploadForm?.querySelector('input[name="post_type"]')?.focus();
        return;
      }
      setStep(currentStep + 1);
    });
  });
  document.querySelectorAll("[data-step-back]").forEach((button) => button.addEventListener("click", () => setStep(currentStep - 1)));
  if (uploadForm) {
    uploadForm.dataset.enhanced = "";
    const errorPage = pages.find((page) => page.querySelector(".text-danger"));
    const hasErrors = uploadForm.querySelector(".form-error-summary");
    setStep(errorPage ? Number(errorPage.dataset.wizardPage) : hasErrors ? 3 : 1, Boolean(hasErrors));
  }

  const fileInput = document.querySelector("[data-file-input]");
  const fileList = document.querySelector("[data-file-list]");
  const dropZone = document.querySelector("[data-drop-zone]");
  let orderedFiles = [];
  let draggingFileIndex = null;
  function syncOrderedFiles() {
    if (!fileInput) return;
    const transfer = new DataTransfer();
    orderedFiles.forEach((selected) => transfer.items.add(selected));
    fileInput.files = transfer.files;
  }
  function showFiles(files) {
    if (!fileList) return;
    orderedFiles = [...files];
    fileList.replaceChildren();
    if (!orderedFiles.length) {
      const empty = document.createElement("li");
      empty.textContent = "Belum ada berkas dipilih";
      fileList.append(empty);
    }
    orderedFiles.forEach((file, index) => {
      const item = document.createElement("li");
      item.draggable = true;
      item.dataset.fileIndex = String(index);
      item.addEventListener("dragstart", (event) => {
        draggingFileIndex = index;
        item.classList.add("is-reordering");
        event.dataTransfer.effectAllowed = "move";
      });
      item.addEventListener("dragover", (event) => event.preventDefault());
      item.addEventListener("drop", (event) => {
        event.preventDefault();
        const targetIndex = Number(item.dataset.fileIndex);
        if (draggingFileIndex === null || draggingFileIndex === targetIndex) return;
        const [moving] = orderedFiles.splice(draggingFileIndex, 1);
        orderedFiles.splice(targetIndex, 0, moving);
        syncOrderedFiles();
        showFiles(orderedFiles);
      });
      item.addEventListener("dragend", () => {
        draggingFileIndex = null;
        item.classList.remove("is-reordering");
      });
      const label = document.createElement("span");
      label.textContent = file.name + " · " + (file.size / 1024 / 1024).toFixed(1) + " MB";
      item.append(label);
      if (orderedFiles.length > 1) {
        const controls = document.createElement("span");
        controls.className = "d-flex flex-shrink-0 gap-1";
        ["↑", "↓"].forEach((symbol, offset) => {
          const move = document.createElement("button");
          move.type = "button";
          move.textContent = symbol;
          move.setAttribute("aria-label", (offset === 0 ? "Naikkan " : "Turunkan ") + file.name);
          move.disabled = offset === 0 ? index === 0 : index === orderedFiles.length - 1;
          move.addEventListener("click", () => {
            const next = index + (offset === 0 ? -1 : 1);
            [orderedFiles[index], orderedFiles[next]] = [orderedFiles[next], orderedFiles[index]];
            syncOrderedFiles();
            showFiles(orderedFiles);
          });
          controls.append(move);
        });
        item.append(controls);
      }
      fileList.append(item);
    });
    dropZone?.classList.toggle("has-files", files.length > 0);
  }
  fileInput?.addEventListener("change", () => showFiles(fileInput.files));
  ["dragenter", "dragover"].forEach((name) => dropZone?.addEventListener(name, (event) => { event.preventDefault(); dropZone.classList.add("is-dragging"); }));
  ["dragleave", "drop"].forEach((name) => dropZone?.addEventListener(name, (event) => { event.preventDefault(); dropZone.classList.remove("is-dragging"); }));
  dropZone?.addEventListener("drop", (event) => {
    if (fileInput && event.dataTransfer?.files?.length) {
      fileInput.files = event.dataTransfer.files;
      showFiles(fileInput.files);
    }
  });

  const wordCount = document.querySelector("[data-word-count]");
  const articleField = document.querySelector("[data-article-section] textarea");
  const countWords = (value) => value.trim().split(/\s+/).filter(Boolean).length;
  function updateWords() {
    if (wordCount && articleField) wordCount.textContent = countWords(articleField.value);
  }
  articleField?.addEventListener("input", updateWords);
  updateWords();
  document.querySelectorAll("[data-word-count-for]").forEach((counter) => {
    const field = document.getElementById(counter.dataset.wordCountFor);
    const limit = Number(counter.dataset.wordLimit);
    if (!field || !Number.isFinite(limit)) return;
    const updateCount = () => {
      const count = countWords(field.value);
      const exceedsLimit = count > limit;
      counter.textContent = exceedsLimit
        ? `${count}/${limit} kata — batas terlampaui`
        : `${count}/${limit} kata`;
      counter.classList.toggle("text-danger", exceedsLimit);
      counter.classList.toggle("text-secondary", !exceedsLimit);
      if (exceedsLimit) field.setAttribute("aria-invalid", "true");
      else field.removeAttribute("aria-invalid");
    };
    field.addEventListener("input", updateCount);
    updateCount();
  });

  const csrf = uploadForm?.elements.csrfmiddlewaretoken?.value;
  const previewButton = uploadForm?.querySelector("[data-markdown-preview]");
  const previewOutput = uploadForm?.querySelector("[data-markdown-output]");
  previewButton?.addEventListener("click", async () => {
    previewButton.disabled = true;
    previewButton.setAttribute("aria-expanded", "true");
    previewOutput.hidden = false;
    previewOutput.textContent = "Menyiapkan pratinjau…";
    try {
      const response = await fetch(uploadForm.dataset.previewUrl, {
        method: "POST",
        headers: { "X-CSRFToken": csrf },
        body: new URLSearchParams({ content: articleField.value, format: uploadForm.dataset.contentFormat }),
      });
      if (!response.ok || response.redirected) throw new Error("Pratinjau gagal");
      // The server returns the same sanitized fragment used on the reading page.
      previewOutput.innerHTML = await response.text();
      if (!previewOutput.textContent.trim() && !previewOutput.children.length) {
        previewOutput.textContent = "Belum ada isi untuk ditampilkan.";
      }
    } catch {
      previewOutput.textContent = "Pratinjau gagal. Periksa panjang artikel dan koneksi, lalu coba lagi.";
    } finally {
      previewButton.disabled = false;
    }
  });

  const viewForm = document.querySelector("[data-record-view]");
  if (viewForm) {
    fetch(viewForm.action, { method: "POST", body: new FormData(viewForm) }).catch(() => {});
  }

  if (uploadForm?.dataset.autosaveUrl) {
    const status = document.querySelector("[data-autosave-status]");
    let autosaveTimer;
    let pendingSave = Promise.resolve();
    const saveDraft = async () => {
      const params = new URLSearchParams();
      params.set("revision", uploadForm.dataset.revision);
      uploadForm.querySelectorAll("[data-autosave-field]").forEach((field) => {
        params.set(field.dataset.autosaveField, field.value);
      });
      if (!params.get("title")?.trim()) {
        if (status) status.textContent = "Isi judul untuk menyimpan otomatis.";
        return;
      }
      if (status) status.textContent = "Menyimpan draf...";
      try {
        const response = await fetch(uploadForm.dataset.autosaveUrl, {
          method: "POST",
          credentials: "same-origin",
          headers: { "X-CSRFToken": csrf, "Content-Type": "application/x-www-form-urlencoded;charset=UTF-8" },
          body: params.toString(),
        });
        const result = await response.json();
        if (result.saved) uploadForm.dataset.revision = result.revision;
        if (status) status.textContent = result.saved ? "Draf tersimpan otomatis." : result.message;
      } catch {
        if (status) status.textContent = "Autosave belum tersambung. Tekan Simpan draf.";
      }
    };
    uploadForm.querySelectorAll("[data-autosave-field]").forEach((field) => {
      field.addEventListener("input", () => {
        window.clearTimeout(autosaveTimer);
        autosaveTimer = window.setTimeout(() => { pendingSave = pendingSave.then(saveDraft); }, 900);
      });
    });
  }
  document.querySelectorAll("[data-wrap]").forEach((button) => button.addEventListener("click", () => {
    if (!articleField) return;
    const marker = button.dataset.wrap;
    const start = articleField.selectionStart;
    const end = articleField.selectionEnd;
    const selected = articleField.value.slice(start, end) || "teks";
    articleField.setRangeText(marker + selected + marker, start, end, "select");
    articleField.focus();
    articleField.dispatchEvent(new Event("input"));
  }));
  document.querySelectorAll("[data-prefix]").forEach((button) => button.addEventListener("click", () => {
    if (!articleField) return;
    const start = articleField.selectionStart;
    const lineStart = articleField.value.lastIndexOf("\n", start - 1) + 1;
    articleField.setRangeText(button.dataset.prefix, lineStart, lineStart, "end");
    articleField.focus();
    articleField.dispatchEvent(new Event("input"));
  }));
  document.querySelectorAll("[data-block]").forEach((button) => button.addEventListener("click", () => {
    const { selectionStart, selectionEnd, value } = articleField;
    const fence = button.dataset.block;
    const start = value.lastIndexOf("\n", selectionStart - 1) + 1;
    const endOfLine = value.indexOf("\n", selectionEnd);
    const end = endOfLine === -1 ? value.length : endOfLine;
    const body = value.slice(start, end);
    articleField.setRangeText(fence + "\n" + body + "\n" + fence, start, end, "end");
    articleField.focus();
    articleField.setSelectionRange(start + fence.length + 1, start + fence.length + 1 + body.length);
    articleField.dispatchEvent(new Event("input"));
  }));

  const semesterSelect = document.querySelector("[data-semester]");
  const courseSelect = document.querySelector("[data-course]");
  function filterCourses() {
    if (!semesterSelect || !courseSelect) return;
    const number = semesterSelect.options[semesterSelect.selectedIndex]?.text.match(/\d+/)?.[0] || "";
    [...courseSelect.options].forEach((option) => {
      if (!option.value) return;
      const match = option.text.match(/Semester\s+(\d+)/i);
      const visible = !number || !match || match[1] === number;
      option.hidden = !visible;
      option.disabled = !visible;
      if (!visible && option.selected) courseSelect.value = "";
    });
  }
  semesterSelect?.addEventListener("change", filterCourses);
  filterCourses();

  document.querySelectorAll("[data-comment-reply]").forEach((button) => button.addEventListener("click", () => {
    const parent = document.querySelector("[data-comment-parent]");
    const indicator = document.querySelector("[data-reply-indicator]");
    if (parent) parent.value = button.dataset.commentReply;
    if (indicator) indicator.hidden = false;
    document.querySelector("#comment-form")?.scrollIntoView({ behavior: "auto" });
    document.querySelector("#comment-form textarea")?.focus();
  }));
  document.querySelector("[data-cancel-reply]")?.addEventListener("click", () => {
    const parent = document.querySelector("[data-comment-parent]");
    const indicator = document.querySelector("[data-reply-indicator]");
    if (parent) parent.value = "";
    if (indicator) indicator.hidden = true;
  });

  document.querySelector("[data-copy-link]")?.addEventListener("click", async (event) => {
    const button = event.currentTarget;
    try {
      await navigator.clipboard.writeText(button.dataset.link);
      const original = button.textContent;
      button.textContent = "Tautan tersalin ✓";
      window.setTimeout(() => { button.textContent = original; }, 1600);
    } catch {
      button.textContent = "Salin alamat dari bilah browser";
    }
  });

  document.querySelector("[data-focus-toggle]")?.addEventListener("click", (event) => {
    const active = document.body.classList.toggle("is-focus-mode");
    event.currentTarget.setAttribute("aria-pressed", active);
    event.currentTarget.textContent = active ? "Keluar fokus" : "⛶ Fokus";
  });

  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (!reducedMotion && "IntersectionObserver" in window) {
    const revealObserver = new IntersectionObserver((entries, observer) => {
      entries.forEach((entry) => {
        if (!entry.isIntersecting) return;
        entry.target.classList.add("is-visible");
        observer.unobserve(entry.target);
      });
    }, { threshold: 0.12, rootMargin: "0px 0px -32px 0px" });
    document.querySelectorAll("[data-reveal]").forEach((item, index) => {
      item.classList.add("reveal-pending");
      item.style.setProperty("--reveal-delay", `${Math.min(index % 5, 4) * 65}ms`);
      revealObserver.observe(item);
    });
  }

  const ratingForm = document.querySelector("[data-rating-form]");
  if (ratingForm) {
    const ratingChoices = [...ratingForm.querySelectorAll('input[name="value"]')];
    const ratingStatus = ratingForm.querySelector("[data-rating-status]");
    let savingRating = false;
    ratingChoices.forEach((choice) => choice.addEventListener("change", () => {
      if (savingRating) return;
      savingRating = true;
      if (ratingStatus) {
        ratingStatus.textContent = "Menyimpan rating...";
        ratingStatus.classList.remove("text-success", "text-danger");
        ratingStatus.classList.add("text-secondary");
      }
      if (typeof ratingForm.requestSubmit === "function") ratingForm.requestSubmit();
      else ratingForm.submit();
    }));
  }

  uploadForm?.addEventListener("submit", (event) => {
    if (!fileInput?.files?.length || !window.XMLHttpRequest) return;
    event.preventDefault();
    const progress = document.querySelector("[data-upload-progress]");
    const bar = document.querySelector("[data-progress-bar]");
    const networkError = document.querySelector("[data-upload-network-error]");
    if (networkError) networkError.hidden = true;
    if (bar) bar.style.width = "0%";
    if (progress) progress.hidden = false;
    const request = new XMLHttpRequest();
    request.open("POST", uploadForm.getAttribute("action") || window.location.href);
    request.upload.addEventListener("progress", (progressEvent) => {
      if (progressEvent.lengthComputable && bar) bar.style.width = Math.round((progressEvent.loaded / progressEvent.total) * 100) + "%";
    });
    request.addEventListener("load", () => {
      if (request.responseURL && request.responseURL !== window.location.href) {
        window.location.assign(request.responseURL);
      } else if (request.responseText && request.getResponseHeader("content-type")?.includes("text/html")) {
        document.open();
        document.write(request.responseText);
        document.close();
      } else {
        if (progress) progress.hidden = true;
        if (networkError) networkError.hidden = false;
      }
    });
    request.addEventListener("error", () => {
      if (progress) progress.hidden = true;
      if (networkError) networkError.hidden = false;
    });
    const payload = new FormData(uploadForm);
    if (event.submitter?.name) payload.append(event.submitter.name, event.submitter.value);
    request.send(payload);
  });
})();
