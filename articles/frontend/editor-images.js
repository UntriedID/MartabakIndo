export function configureImageUploads(form, status) {
  let pending = 0;
  let errorMessage;

  async function upload(file) {
    if (pending++ === 0) {
      errorMessage = "";
      status.textContent = "Mengunggah gambar…";
    }
    try {
      const params = new FormData();
      params.set("image", file);
      const response = await fetch(status.dataset.imageUploadUrl, {
        method: "POST",
        headers: { "X-CSRFToken": form.elements.csrfmiddlewaretoken.value },
        body: params,
      });
      const result = await response.json().catch(() => ({}));
      if (response.status !== 201 || !result.url) {
        throw new Error(result.message || "Gambar gagal diunggah. Coba lagi.");
      }
      return result.url;
    } catch (error) {
      errorMessage = error.message || "Gambar gagal diunggah. Coba lagi.";
      throw error;
    } finally {
      if (--pending === 0) status.textContent = errorMessage;
    }
  }

  async function insertFiles(files, schema) {
    const images = Array.from(files).filter((file) => file.type.startsWith("image/"));
    if (!images.length) {
      status.textContent = "Gunakan gambar JPEG, PNG, atau WebP.";
      return [];
    }
    const uploaded = await Promise.allSettled(images.map(async (file) => {
      const src = await upload(file);
      const alt = file.name.replace(/\.[^.]+$/, "").replace(/[-_]+/g, " ");
      return schema.nodes["image-block"].create({ src, alt });
    }));
    return uploaded.filter((result) => result.status === "fulfilled").map((result) => result.value);
  }

  return { upload, insertFiles, isUploading: () => pending > 0 };
}
