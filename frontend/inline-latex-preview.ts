import { csrfToken } from "./form";

interface PreviewResponse {
  html?: string;
  has_math?: boolean;
}

const DEBOUNCE_MS = 180;

function attachPreview(field: HTMLInputElement | HTMLTextAreaElement, previewUrl: string) {
  const form = field.form;
  if (!form || field.dataset.latexPreviewBound === "1") return;
  field.dataset.latexPreviewBound = "1";

  const multiline = field.dataset.inlineLatexPreview === "multiline";
  const box = document.createElement("div");
  box.className = "latex-preview";
  box.hidden = true;
  box.setAttribute("aria-live", "polite");

  const label = document.createElement("div");
  label.className = "latex-preview__label";
  label.textContent = "Pratinjau LaTeX";

  const body = document.createElement("div");
  body.className = "latex-preview__body";

  box.append(label, body);

  const wordCount = field.id
    ? form.querySelector<HTMLElement>(`[data-word-count-for="${CSS.escape(field.id)}"]`)
    : null;
  const anchor: Element =
    wordCount && wordCount.parentElement && wordCount.parentElement !== field.parentElement
      ? wordCount.parentElement
      : wordCount ?? field;
  anchor.insertAdjacentElement("afterend", box);

  let timer: number | undefined;
  let controller: AbortController | undefined;
  let lastText = "";

  const reset = () => {
    controller?.abort();
    controller = undefined;
    lastText = "";
    box.hidden = true;
    body.replaceChildren();
  };

  const render = async () => {
    const text = field.value;
    if (!text.includes("$")) {
      reset();
      return;
    }
    if (text === lastText) return;
    lastText = text;

    controller?.abort();
    controller = new AbortController();

    const payload = new FormData();
    payload.append("csrfmiddlewaretoken", csrfToken(form));
    payload.append("text", text);
    payload.append("multiline", multiline ? "1" : "0");

    try {
      const response = await fetch(previewUrl, {
        method: "POST",
        body: payload,
        signal: controller.signal,
      });
      if (!response.ok) {
        box.hidden = true;
        return;
      }
      const data: PreviewResponse = await response.json();
      if (data.has_math && typeof data.html === "string") {
        body.innerHTML = data.html;
        box.hidden = false;
      } else {
        box.hidden = true;
        body.replaceChildren();
      }
    } catch (error) {
      if (error instanceof DOMException && error.name === "AbortError") return;
      box.hidden = true;
    }
  };

  const schedule = () => {
    window.clearTimeout(timer);
    if (!field.value.includes("$")) {
      reset();
      return;
    }
    timer = window.setTimeout(() => {
      void render();
    }, DEBOUNCE_MS);
  };

  field.addEventListener("input", schedule);
  if (field.value.includes("$")) {
    void render();
  }
}

export function mountInlineLatexPreviews(previewUrl: string) {
  const fields = document.querySelectorAll<HTMLInputElement | HTMLTextAreaElement>(
    "[data-inline-latex-preview]",
  );
  for (const field of fields) {
    attachPreview(field, previewUrl);
  }
}
