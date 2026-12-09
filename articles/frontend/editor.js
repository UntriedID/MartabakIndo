import { Crepe } from "@milkdown/crepe";
import { commandsCtx, editorViewCtx, editorViewOptionsCtx } from "@milkdown/kit/core";
import { clearTextInCurrentBlockCommand } from "@milkdown/kit/preset/commonmark";
import { TextSelection } from "@milkdown/kit/prose/state";
import { uploadConfig } from "@milkdown/kit/plugin/upload";
import "@milkdown/crepe/theme/common/style.css";
import "@milkdown/crepe/theme/frame.css";

import { configureImageUploads } from "./editor-images.js";

let drawDiagram;
let pendingPreviewCount = 0;

function diagramPreview(source) {
  try {
    return drawDiagram(source);
  } catch {
    const message = document.createElement("p");
    message.className = "text-danger small";
    message.textContent = drawDiagram
      ? "Diagram belum bisa ditampilkan. Periksa sintaks Mermaid."
      : "Perender diagram gagal dimuat.";
    return message;
  }
}

function renderDiagram(language, source, applyPreview) {
  if (language.toLowerCase() !== "mermaid" || !source.trim()) return null;
  if (drawDiagram) return diagramPreview(source);

  const loading = document.createElement("div");
  loading.id = `pending-diagram-${++pendingPreviewCount}`;
  loading.textContent = "Menyiapkan diagram…";
  const update = () => requestAnimationFrame(() => {
    // Crepe sanitizes the returned HTML. An outdated preview no longer has this marker.
    if (document.getElementById(loading.id)) applyPreview(diagramPreview(source));
  });
  import("./diagram.js").then(({ createDiagram }) => {
    drawDiagram = createDiagram;
    update();
  }, update);
  return loading;
}

function insertDiagram(view) {
  const { state } = view;
  const { $to } = state.selection;
  const source = state.schema.text("flowchart LR\n  A[Mulai] --> B[Selesai]");
  const block = state.schema.nodes.code_block.create({ language: "mermaid" }, source);
  const replaceEmptyParagraph = $to.depth === 1
    && $to.parent.type === state.schema.nodes.paragraph
    && !$to.parent.content.size;
  const end = $to.depth ? $to.after(1) : $to.pos;
  const position = replaceEmptyParagraph ? $to.before(1) : end;
  const transaction = state.tr.replaceWith(position, end, block);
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

const insertActions = [
  {
    key: "footnote",
    label: "Catatan kaki",
    icon: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M4 5h16M4 10h10M4 19h7m6-6 2-2v9m-2 0h4"/></svg>',
    run: insertFootnote,
  },
  {
    key: "mermaid",
    label: "Diagram Mermaid",
    icon: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><rect x="3" y="9" width="6" height="6" rx="1"/><rect x="15" y="9" width="6" height="6" rx="1"/><path d="M9 12h6m-3-3 3 3-3 3"/></svg>',
    run: insertDiagram,
  },
];

function updateTableOfContents(toc, view) {
  const entries = [];
  const doc = view.state.doc;
  doc.descendants((node, position) => {
    if (node.type.name !== "heading" || !node.textContent.trim()) return;
    const item = document.createElement("li");
    item.dataset.headingLevel = String(node.attrs.level);
    const button = document.createElement("button");
    button.type = "button";
    button.className = "btn btn-link p-0 text-start";
    button.textContent = node.textContent;
    button.addEventListener("click", () => {
      if (view.state.doc !== doc) {
        updateTableOfContents(toc, view);
        return;
      }
      const selection = TextSelection.create(doc, position + 1);
      view.dispatch(view.state.tr.setSelection(selection));
      view.focus();
      view.nodeDOM(position)?.scrollIntoView({ block: "start" });
    });
    item.append(button);
    entries.push(item);
  });
  toc.querySelector("ul").replaceChildren(...entries);
  toc.hidden = entries.length === 0;
}

async function mountEditor(root) {
  const form = root.closest("form");
  const source = form.elements.content;
  const initial = source.value;
  const visual = root.querySelector("[data-editor-surface]");
  const fallback = root.querySelector("[data-source-tools]");
  const toc = root.querySelector("[data-editor-toc]");
  const images = configureImageUploads(form, root.querySelector("[data-image-upload-url]"));
  const editor = new Crepe({
    root: visual,
    defaultValue: initial,
    preserveSource: true,
    features: {
      [Crepe.Feature.TopBar]: true,
    },
    featureConfigs: {
      [Crepe.Feature.TopBar]: {
        buildTopBar(builder) {
          builder.getGroup("insert").addItem("insert-note-content", {
            icon: "",
            active: () => false,
            selector: {
              activeLabel: () => "Sisipkan",
              chevronIcon: '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="m4 6 4 4 4-4" stroke-width="1.5"/></svg>',
              options: insertActions.map(({ label, run }) => ({
                label,
                onSelect: (ctx) => run(ctx.get(editorViewCtx)),
              })),
            },
          });
        },
      },
      [Crepe.Feature.BlockEdit]: {
        advancedGroup: { image: { label: "Gambar" } },
        buildMenu(builder) {
          const group = builder.getGroup("advanced");
          for (const { key, label, icon, run } of insertActions) {
            group.addItem(key, {
              label,
              icon,
              onRun(ctx) {
                const view = ctx.get(editorViewCtx);
                if (view.state.selection.$from.parent.textContent.startsWith("/")) {
                  ctx.get(commandsCtx).call(clearTextInCurrentBlockCommand.key);
                }
                run(view);
              },
            });
          }
        },
      },
      [Crepe.Feature.CodeMirror]: {
        renderPreview: renderDiagram,
        previewLabel: () => "Diagram",
      },
      [Crepe.Feature.Latex]: { katexOptions: { trust: false } },
      [Crepe.Feature.ImageBlock]: {
        onUpload: images.upload,
        blockUploadButton: "Unggah gambar",
        inlineUploadButton: "Unggah gambar",
        blockUploadPlaceholderText: "atau tempel tautan",
        inlineUploadPlaceholderText: "atau tempel tautan",
        blockCaptionPlaceholderText: "Keterangan gambar",
      },
    },
  });
  editor.editor.config((ctx) => {
    ctx.update(editorViewOptionsCtx, (options) => ({
      ...options,
      attributes: { "aria-labelledby": "article-content-label", "aria-multiline": "true", role: "textbox" },
    }));
    ctx.update(uploadConfig.key, (options) => ({ ...options, uploader: images.insertFiles }));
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
  const view = editor.editor.action((ctx) => ctx.get(editorViewCtx));
  updateTableOfContents(toc, view);
  editor.on((listener) => listener.updated(() => updateTableOfContents(toc, view)));
  // Save even a change made immediately before the form is submitted.
  form.addEventListener("submit", (event) => {
    if (images.isUploading()) {
      event.preventDefault();
      return;
    }
    sync(editor.getMarkdown());
  }, { capture: true });
  // Crepe's top bar handles pointerdown. Forward keyboard and assistive clicks.
  visual.addEventListener("click", (event) => {
    const button = event.target.closest(".milkdown-top-bar button");
    if (button && event.detail === 0) {
      button.dispatchEvent(new PointerEvent("pointerdown", { bubbles: true, cancelable: true }));
    }
  });
  source.hidden = true;
  fallback.hidden = true;
  visual.hidden = false;
}

const root = document.querySelector("[data-visual-editor]");
if (root) mountEditor(root);
