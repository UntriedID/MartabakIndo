export function mountFileUpload(form: HTMLFormElement) {
  const existingList = form.querySelector<HTMLElement>("[data-existing-file-list]");
  if (existingList) {
    const syncExistingMoveButtons = () => {
      const items = [...existingList.querySelectorAll<HTMLElement>("[data-existing-file-item]")];
      items.forEach((item, index) => {
        const up = item.querySelector<HTMLButtonElement>('[data-existing-move="up"]');
        const down = item.querySelector<HTMLButtonElement>('[data-existing-move="down"]');
        if (up) up.disabled = index === 0;
        if (down) down.disabled = index === items.length - 1;
      });
    };
    existingList.addEventListener("click", (event) => {
      const target = event.target;
      if (!(target instanceof Element)) return;
      const button = target.closest<HTMLButtonElement>("[data-existing-move]");
      if (!button) return;
      const item = button.closest<HTMLElement>("[data-existing-file-item]");
      if (!item) return;
      if (button.dataset.existingMove === "up" && item.previousElementSibling) {
        existingList.insertBefore(item, item.previousElementSibling);
      } else if (button.dataset.existingMove === "down" && item.nextElementSibling) {
        existingList.insertBefore(item.nextElementSibling, item);
      }
      syncExistingMoveButtons();
    });
    syncExistingMoveButtons();
  }

  const fileInput = form.querySelector<HTMLInputElement>("[data-file-input]");
  const fileList = form.querySelector("[data-file-list]");
  const dropZone = form.querySelector<HTMLElement>("[data-drop-zone]");
  let orderedFiles: File[] = [];
  let draggingFileIndex: number | null = null;
  function moveFile(from: number, to: number) {
    if (!fileInput) return;
    const [moving] = orderedFiles.splice(from, 1);
    orderedFiles.splice(to, 0, moving);
    const transfer = new DataTransfer();
    orderedFiles.forEach((selected) => transfer.items.add(selected));
    fileInput.files = transfer.files;
    showFiles(orderedFiles);
  }
  function showFiles(files: Iterable<File>) {
    if (!fileList) return;
    orderedFiles = [...files];
    fileList.replaceChildren();
    if (!orderedFiles.length) {
      const empty = document.createElement("li");
      empty.className = "py-2";
      empty.textContent = "Belum ada berkas dipilih";
      fileList.append(empty);
    }
    orderedFiles.forEach((file, index) => {
      const item = document.createElement("li");
      item.draggable = true;
      item.className = "flex items-center justify-between gap-3 py-2";
      item.dataset.fileIndex = String(index);
      item.addEventListener("dragstart", (event) => {
        draggingFileIndex = index;
        item.classList.add("is-reordering");
        if (event.dataTransfer) event.dataTransfer.effectAllowed = "move";
      });
      item.addEventListener("dragover", (event) => event.preventDefault());
      item.addEventListener("drop", (event) => {
        event.preventDefault();
        const targetIndex = Number(item.dataset.fileIndex);
        if (draggingFileIndex === null || draggingFileIndex === targetIndex) return;
        moveFile(draggingFileIndex, targetIndex);
      });
      item.addEventListener("dragend", () => {
        draggingFileIndex = null;
        item.classList.remove("is-reordering");
      });
      const label = document.createElement("span");
      label.className = "min-w-0 wrap-break-word";
      label.textContent = file.name + " · " + (file.size / 1024 / 1024).toFixed(1) + " MB";
      item.append(label);
      if (orderedFiles.length > 1) {
        const controls = document.createElement("span");
        controls.className = "flex shrink-0 gap-1";
        ["↑", "↓"].forEach((symbol, offset) => {
          const move = document.createElement("button");
          move.type = "button";
          move.className = "button button-small";
          move.textContent = symbol;
          move.setAttribute("aria-label", (offset === 0 ? "Naikkan " : "Turunkan ") + file.name);
          move.disabled = offset === 0 ? index === 0 : index === orderedFiles.length - 1;
          move.addEventListener("click", () => {
            const next = index + (offset === 0 ? -1 : 1);
            moveFile(index, next);
          });
          controls.append(move);
        });
        item.append(controls);
      }
      fileList.append(item);
    });
    dropZone?.classList.toggle("has-files", orderedFiles.length > 0);
  }
  fileInput?.addEventListener("change", () => showFiles(fileInput.files ?? []));
  for (const name of ["dragenter", "dragover", "dragleave", "drop"]) {
    dropZone?.addEventListener(name, (event) => {
      event.preventDefault();
      dropZone.classList.toggle("is-dragging", name === "dragenter" || name === "dragover");
    });
  }
  dropZone?.addEventListener("drop", (event) => {
    if (fileInput && event.dataTransfer?.files?.length) {
      fileInput.files = event.dataTransfer.files;
      showFiles(fileInput.files ?? []);
    }
  });

  form.addEventListener("submit", (event) => {
    if (event.defaultPrevented || !fileInput?.files?.length || !window.XMLHttpRequest) return;
    event.preventDefault();
    const progress = form.querySelector<HTMLElement>("[data-upload-progress]");
    const bar = form.querySelector<HTMLElement>("[data-progress-bar]");
    const networkError = form.querySelector<HTMLElement>("[data-upload-network-error]");
    if (networkError) networkError.hidden = true;
    if (bar) bar.style.width = "0%";
    if (progress) progress.hidden = false;
    const request = new XMLHttpRequest();
    request.open("POST", form.getAttribute("action") || window.location.href);
    request.upload.addEventListener("progress", (progressEvent) => {
      if (progressEvent.lengthComputable && bar) bar.style.width = Math.round((progressEvent.loaded / progressEvent.total) * 100) + "%";
    });
    const showError = () => {
      if (progress) progress.hidden = true;
      if (networkError) networkError.hidden = false;
    };
    request.addEventListener("load", () => {
      if (request.responseURL && request.responseURL !== window.location.href) {
        window.location.assign(request.responseURL);
      } else if (request.responseText && request.getResponseHeader("content-type")?.includes("text/html")) {
        document.open();
        document.write(request.responseText);
        document.close();
      } else {
        showError();
      }
    });
    request.addEventListener("error", showError);
    const payload = new FormData(form, event.submitter);
    request.send(payload);
  });
}
