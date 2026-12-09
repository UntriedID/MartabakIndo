import { csrfToken } from "../form";

export function mountAutosave(form: HTMLFormElement) {
  const url = form.dataset.autosaveUrl;
  const status = form.querySelector("[data-autosave-status]");
  if (!url || !status) return;
  const editRevision = form.querySelector<HTMLInputElement>("[data-edit-revision]");

  const fields = form.querySelectorAll<HTMLInputElement | HTMLTextAreaElement>("[data-autosave-field]");
  let timer: number;
  // Each write uses the revision returned by the previous one.
  let previousSave = Promise.resolve();
  const save = async () => {
    const params = new URLSearchParams({ revision: form.dataset.revision ?? "" });
    for (const field of fields) params.set(field.dataset.autosaveField ?? field.name, field.value);
    if (!params.get("title")?.trim()) {
      status.textContent = "Isi judul untuk menyimpan otomatis.";
      return;
    }
    status.textContent = "Menyimpan draf...";
    try {
      const response = await fetch(url, {
        method: "POST",
        headers: { "X-CSRFToken": csrfToken(form) },
        body: params,
      });
      const result: { saved: boolean; revision?: string; message?: string } = await response.json();
      if (response.ok && result.saved && result.revision) {
        form.dataset.revision = result.revision;
        if (editRevision) editRevision.value = result.revision;
        status.textContent = "Draf tersimpan otomatis.";
      } else {
        status.textContent = result.message ?? "Autosave belum tersambung. Tekan Simpan draf.";
      }
    } catch {
      status.textContent = "Autosave belum tersambung. Tekan Simpan draf.";
    }
  };
  for (const field of fields) {
    field.addEventListener("input", () => {
      window.clearTimeout(timer);
      timer = window.setTimeout(() => { previousSave = previousSave.then(save); }, 900);
    });
  }
}
