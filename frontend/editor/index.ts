import { Crepe } from "@milkdown/crepe";
import { commandsCtx, editorViewCtx, editorViewOptionsCtx } from "@milkdown/kit/core";
import { clearTextInCurrentBlockCommand } from "@milkdown/kit/preset/commonmark";
import { uploadConfig } from "@milkdown/kit/plugin/upload";
import "@milkdown/crepe/theme/common/style.css";
import "@milkdown/crepe/theme/frame.css";
import "./editor.pcss";

import { configureImageUploads } from "./images";
import { createInsertActions } from "./commands";
import { updateTableOfContents } from "./contents";
import { createInlineEmbedPreviewPlugin } from "./inline-embed-plugin";
import { renderDiagram } from "./preview";
import { createNoteEmbedPicker, mountLiveEmbedPreview } from "./transclusion";

async function mountEditor(root: HTMLElement) {
  const form = root.closest("form");
  const source = root.querySelector<HTMLTextAreaElement>("[data-editor-source]");
  const visual = root.querySelector<HTMLElement>("[data-editor-surface]");
  const fallback = root.querySelector<HTMLElement>("[data-source-tools]");
  const toc = root.querySelector<HTMLDetailsElement>("[data-editor-toc]");
  const status = root.querySelector<HTMLElement>("[data-image-upload-url]");
  if (!form || !source || !visual || !fallback || !toc || !status?.dataset.imageUploadUrl) return;
  const initial = source.value;
  const label = source.labels?.[0]?.id;
  const images = configureImageUploads(form, status, status.dataset.imageUploadUrl);
  const insertActions = createInsertActions(createNoteEmbedPicker(root));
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
        previewLabel: "Diagram",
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
      attributes: {
        ...(label ? { "aria-labelledby": label } : {}),
        "aria-multiline": "true",
        "aria-required": String(source.required),
        role: "textbox",
      },
    }));
    ctx.update(uploadConfig.key, (options) => ({ ...options, uploader: images.insertFiles }));
  });
  editor.editor.use(createInlineEmbedPreviewPlugin(root));

  try {
    await editor.create();
  } catch {
    visual.replaceChildren();
    const fallbackPreview = mountLiveEmbedPreview(root);
    fallbackPreview?.schedule(source.value);
    return;
  }
  if (source.value !== initial) {
    await editor.destroy();
    return;
  }

  const fallbackPreviewEl = root.querySelector<HTMLElement>("[data-embed-live-preview]");
  if (fallbackPreviewEl) fallbackPreviewEl.hidden = true;

  const sync = (markdown: string) => {
    if (source.value === markdown) return;
    source.value = markdown;
    source.dispatchEvent(new Event("input", { bubbles: true }));
  };
  editor.on((listener) => listener.markdownUpdated((_ctx, markdown) => sync(markdown)));
  const view = editor.editor.action((ctx) => ctx.get(editorViewCtx));
  // Refresh the toolbar now that Crepe can resolve labels against the ready editor.
  view.dispatch(view.state.tr);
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
    const button = event.target instanceof Element && event.target.closest(".milkdown-top-bar button");
    if (button && event.detail === 0) {
      button.dispatchEvent(new PointerEvent("pointerdown", { bubbles: true, cancelable: true }));
    }
  });
  source.required = false; // Django validates the submitted Markdown from the hidden source.
  source.hidden = true;
  fallback.hidden = true;
  visual.hidden = false;
}

const root = document.querySelector<HTMLElement>("[data-visual-editor]");
if (root) mountEditor(root);
