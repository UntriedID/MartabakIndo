import { Crepe } from "@milkdown/crepe";
import { editorViewCtx, editorViewOptionsCtx } from "@milkdown/kit/core";
import { TextSelection } from "@milkdown/kit/prose/state";
import { uploadConfig } from "@milkdown/kit/plugin/upload";
import "@milkdown/crepe/theme/common/style.css";
import "@milkdown/crepe/theme/frame.css";

import { createDiagram } from "./diagram.js";

function renderDiagram(language, source) {
  if (language.toLowerCase() !== "mermaid" || !source.trim()) return null;
  try {
    return createDiagram(source);
  } catch {
    const message = document.createElement("p");
    message.className = "text-danger small";
    message.textContent = "Diagram belum bisa ditampilkan. Periksa sintaks Mermaid.";
    return message;
  }
}

function insertDiagram(view) {
  const { state } = view;
  const { $to } = state.selection;
  const position = $to.depth ? $to.after(1) : $to.pos;
  const source = state.schema.text("flowchart LR\n  A[Mulai] --> B[Selesai]");
  const block = state.schema.nodes.code_block.create({ language: "mermaid" }, source);
  const transaction = state.tr.insert(position, block);
  view.dispatch(transaction.setSelection(TextSelection.create(transaction.doc, position + 1)).scrollIntoView());
  view.focus();
}

function insertFootnote(view) {
  const { state } = view;
  const { $to } = state.selection;
  const { footnote_reference: reference, footnote_definition: definition, paragraph } = state.schema.nodes;
  const index = $to.index();
  if (!$to.parent.canReplaceWith(index, index, reference)) return;

  const usedLabels = new Set();
  state.doc.descendants((node) => {
    if (node.type === reference || node.type === definition) {
      usedLabels.add(node.attrs.label);
    }
  });
  let number = 1;
  while (usedLabels.has(String(number))) number += 1;
  const label = String(number);
  const placeholder = "Isi catatan kaki";
  const transaction = state.tr.insert($to.pos, reference.create({ label }));
  const end = transaction.doc.content.size;
  transaction.insert(end, definition.create({ label }, paragraph.create(null, state.schema.text(placeholder))));
  view.dispatch(transaction.setSelection(TextSelection.create(transaction.doc, end + 2, end + 2 + placeholder.length)).scrollIntoView());
  view.focus();
}

async function mountEditor(root) {
  const form = root.closest("form");
  const source = form.elements.content;
  const initial = source.value;
  const visual = root.querySelector("[data-editor-surface]");
  const fallback = root.querySelector("[data-source-tools]");
  const toolbar = root.querySelector("[data-visual-tools]");
  const editor = new Crepe({
    root: visual,
    defaultValue: initial,
    preserveSource: true,
    features: {
      [Crepe.Feature.TopBar]: true,
      [Crepe.Feature.ImageBlock]: false,
    },
    featureConfigs: {
      [Crepe.Feature.CodeMirror]: {
        renderPreview: renderDiagram,
        previewLabel: () => "Diagram",
      },
      [Crepe.Feature.Latex]: { katexOptions: { trust: false } },
    },
  });
  editor.editor.config((ctx) => {
    ctx.update(editorViewOptionsCtx, (options) => ({
      ...options,
      attributes: { "aria-labelledby": "article-content-label", "aria-multiline": "true", role: "textbox" },
    }));
    // The note form uploads PDFs. Keep pasted image files out of saved Markdown.
    ctx.update(uploadConfig.key, (options) => ({ ...options, uploader: async () => [] }));
  });

  try {
    await editor.create();
  } catch {
    visual.replaceChildren();
    return;
  }
  if (source.value !== initial) {
    await editor.destroy();
    return;
  }

  function sync(markdown) {
    if (source.value === markdown) return;
    source.value = markdown;
    source.dispatchEvent(new Event("input", { bubbles: true }));
  }
  editor.on((listener) => listener.markdownUpdated((_ctx, markdown) => sync(markdown)));
  // Save even a change made immediately before the form is submitted.
  form.addEventListener("submit", () => sync(editor.getMarkdown()), { capture: true });
  const view = editor.editor.action((ctx) => ctx.get(editorViewCtx));
  toolbar.querySelector("[data-insert-diagram]").addEventListener("click", () => insertDiagram(view));
  toolbar.querySelector("[data-insert-footnote]").addEventListener("click", () => insertFootnote(view));
  source.hidden = true;
  fallback.hidden = true;
  visual.hidden = false;
  toolbar.hidden = false;
}

const root = document.querySelector("[data-visual-editor]");
if (root) mountEditor(root);
