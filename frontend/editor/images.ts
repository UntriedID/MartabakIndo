import type { Schema } from "@milkdown/kit/prose/model";
import { csrfToken } from "../form";

export function configureImageUploads(form: HTMLFormElement, status: HTMLElement, url: string) {
  const uploadError = "Gambar gagal diunggah. Coba lagi.";
  let pending = 0;
  let errorMessage = "";

  async function upload(file: File): Promise<string> {
    if (pending++ === 0) {
      errorMessage = "";
      status.textContent = "Mengunggah gambar…";
    }
    try {
      const params = new FormData();
      params.set("image", file);
      const response = await fetch(url, {
        method: "POST",
        headers: { "X-CSRFToken": csrfToken(form) },
        body: params,
      });
      const result: { url?: string; message?: string } = await response.json().catch(() => ({}));
      if (response.status !== 201 || !result.url) {
        throw new Error(result.message || uploadError);
      }
      return result.url;
    } catch (error) {
      errorMessage = error instanceof Error ? error.message : uploadError;
      throw error;
    } finally {
      if (--pending === 0) status.textContent = errorMessage;
    }
  }

  async function insertFiles(files: FileList, schema: Schema) {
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
