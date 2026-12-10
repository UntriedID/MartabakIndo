import { $prose } from "@milkdown/kit/utils";
import { Plugin, PluginKey, TextSelection } from "@milkdown/kit/prose/state";
import type { Node as ProseMirrorNode } from "@milkdown/kit/prose/model";
import { Decoration, DecorationSet, type EditorView } from "@milkdown/kit/prose/view";

interface EmbedPreviewItem {
  token: string;
  html: string;
}

interface EmbedPreviewResponse {
  count: number;
  html: string;
  items?: EmbedPreviewItem[];
}

interface CacheEntry {
  status: "loading" | "ready" | "error";
  html: string;
}

const STANDALONE_EMBED = /^!\[\[([^\n\]|]+?)(?:\|([^\n\]]+))?\]\]$/;
const inlineEmbedPluginKey = new PluginKey<DecorationSet>("catetpacil-inline-embed");

function renderMermaidInside(container: HTMLElement): void {
  const blocks = container.querySelectorAll("pre > code.language-mermaid");
  if (!blocks.length) return;
  void import("../diagram").then(({ createDiagram }) => {
    for (const block of blocks) {
      try {
        block.parentElement?.replaceWith(createDiagram(block.textContent ?? ""));
      } catch {
        // Keep Mermaid source readable if diagram rendering fails.
      }
    }
  }).catch(() => {});
}

function findEmbedParagraphs(doc: ProseMirrorNode): Array<{ pos: number; end: number; token: string }> {
  const found: Array<{ pos: number; end: number; token: string }> = [];
  doc.forEach((node, offset) => {
    if (node.type.name !== "paragraph") return;
    const text = node.textContent.trim();
    if (!STANDALONE_EMBED.test(text)) return;
    found.push({ pos: offset, end: offset + node.nodeSize, token: text });
  });
  return found;
}

function findParagraphRangeBefore(doc: ProseMirrorNode, endPos: number): { start: number; end: number } | null {
  let match: { start: number; end: number } | null = null;
  doc.forEach((node, offset) => {
    if (offset + node.nodeSize === endPos && node.type.name === "paragraph") {
      match = { start: offset, end: offset + node.nodeSize };
    }
  });
  return match;
}

function createActionButton(label: string, ariaLabel: string, onClick: () => void): HTMLButtonElement {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "milkdown-embed-action";
  button.textContent = label;
  button.setAttribute("aria-label", ariaLabel);
  button.addEventListener("mousedown", (event) => {
    event.preventDefault();
    event.stopPropagation();
  });
  button.addEventListener("click", (event) => {
    event.preventDefault();
    event.stopPropagation();
    onClick();
  });
  return button;
}

export function createInlineEmbedPreviewPlugin(root: HTMLElement) {
  const config = root.querySelector<HTMLElement>("[data-embed-preview-url]");
  const form = root.closest("form");
  const csrf = form?.querySelector<HTMLInputElement>("input[name=csrfmiddlewaretoken]")?.value ?? "";
  const previewUrl = config?.dataset.embedPreviewUrl ?? "";
  const hostId = config?.dataset.embedHostId ?? "";

  const cache = new Map<string, CacheEntry>();
  let pendingTokens = new Set<string>();
  let debounceTimer: number | undefined;
  let activeAbort: AbortController | undefined;
  let currentView: EditorView | null = null;
  let pendingRefresh = false;

  const triggerRefresh = () => {
    if (!currentView || currentView.isDestroyed) {
      pendingRefresh = true;
      return;
    }
    pendingRefresh = false;
    currentView.dispatch(currentView.state.tr.setMeta(inlineEmbedPluginKey, { refresh: true }));
  };

  const fetchPending = async () => {
    if (!previewUrl || !csrf || pendingTokens.size === 0) return;
    const batch = Array.from(pendingTokens);
    pendingTokens = new Set();

    activeAbort?.abort();
    activeAbort = new AbortController();
    const { signal } = activeAbort;

    const body = new FormData();
    body.set("source", batch.join("\n\n"));
    if (hostId) body.set("host_id", hostId);

    try {
      const response = await fetch(new URL(previewUrl, document.baseURI), {
        method: "POST",
        headers: { "X-CSRFToken": csrf },
        body,
        signal,
        redirect: "error",
      });
      if (!response.ok) throw new Error("Pratinjau sematan gagal");
      const data = await response.json() as EmbedPreviewResponse;
      if (signal.aborted) return;

      const byToken = new Map<string, string>();
      for (const item of data.items ?? []) {
        if (item.token) byToken.set(item.token, item.html);
      }
      for (const token of batch) {
        const html = byToken.get(token);
        if (html) {
          cache.set(token, { status: "ready", html });
        } else {
          cache.set(token, { status: "error", html: "" });
        }
      }
      triggerRefresh();
    } catch {
      if (signal.aborted) return;
      for (const token of batch) {
        cache.set(token, { status: "error", html: "" });
      }
      triggerRefresh();
    }
  };

  const scheduleFetch = (tokens: string[]) => {
    let added = false;
    for (const token of tokens) {
      if (!cache.has(token)) {
        cache.set(token, { status: "loading", html: "" });
        pendingTokens.add(token);
        added = true;
      }
    }
    if (!added) return;
    window.clearTimeout(debounceTimer);
    debounceTimer = window.setTimeout(() => void fetchPending(), 160);
  };

  const buildWidget = (token: string, entry: CacheEntry) => {
    return (view: EditorView, getPos: () => number | undefined): HTMLElement => {
      const wrapper = document.createElement("div");
      wrapper.className = "milkdown-embed-widget article-preview";
      wrapper.contentEditable = "false";
      wrapper.dataset.inlineEmbedWidget = "1";

      const focusSource = () => {
        const endPos = getPos();
        if (endPos === undefined) return;
        const range = findParagraphRangeBefore(view.state.doc, endPos);
        if (!range) return;
        const caretPos = Math.max(range.start + 1, range.end - 1);
        view.dispatch(view.state.tr.setSelection(TextSelection.create(view.state.doc, caretPos)).scrollIntoView());
        view.focus();
      };

      const removeEmbed = () => {
        const endPos = getPos();
        if (endPos === undefined) return;
        const range = findParagraphRangeBefore(view.state.doc, endPos);
        if (!range) return;
        const tr = view.state.tr.delete(range.start, range.end);
        view.dispatch(tr.scrollIntoView());
        view.focus();
      };

      const actions = document.createElement("div");
      actions.className = "milkdown-embed-actions";
      actions.append(
        createActionButton("Edit", "Edit sintaks catatan disematkan", focusSource),
        createActionButton("Hapus", "Hapus catatan disematkan", removeEmbed),
      );

      if (entry.status === "ready" && entry.html) {
        wrapper.innerHTML = entry.html;
        for (const link of wrapper.querySelectorAll<HTMLAnchorElement>("a[href]")) {
          link.target = "_blank";
          link.rel = "noopener noreferrer";
          link.addEventListener("mousedown", (event) => event.stopPropagation());
        }
        const header = wrapper.querySelector<HTMLElement>(".note-transclusion__header");
        if (header) {
          const sourceLink = header.querySelector<HTMLElement>(".note-transclusion__source");
          const rightGroup = document.createElement("div");
          rightGroup.className = "milkdown-embed-header-right";
          if (sourceLink) rightGroup.append(sourceLink);
          rightGroup.append(actions);
          header.append(rightGroup);
        } else {
          const card = wrapper.querySelector<HTMLElement>(".note-transclusion");
          if (card) {
            const fallbackHeader = document.createElement("div");
            fallbackHeader.className = "note-transclusion__header";
            const label = document.createElement("span");
            label.className = "text-xs text-muted";
            label.textContent = "Catatan disematkan";
            fallbackHeader.append(label, actions);
            card.prepend(fallbackHeader);
          } else {
            wrapper.prepend(actions);
          }
        }
        renderMermaidInside(wrapper);
      } else {
        const card = document.createElement("aside");
        card.className = "note-transclusion";
        const header = document.createElement("div");
        header.className = "note-transclusion__header";
        const label = document.createElement("span");
        label.className = "text-xs text-muted";
        label.textContent = entry.status === "loading" ? "Memuat pratinjau catatan…" : "Pratinjau tidak tersedia";
        header.append(label, actions);

        const body = document.createElement("div");
        body.className = "note-transclusion__body";
        const code = document.createElement("code");
        code.className = "text-xs text-muted";
        code.textContent = token;
        body.append(code);

        card.append(header, body);
        wrapper.append(card);
      }

      wrapper.addEventListener("mousedown", (event) => {
        const target = event.target as HTMLElement | null;
        if (target?.closest("a, button, iframe")) return;
        event.stopPropagation();
      });

      return wrapper;
    };
  };

  const buildDecorations = (doc: ProseMirrorNode, selectionFrom: number, selectionTo: number): DecorationSet => {
    const embeds = findEmbedParagraphs(doc);
    if (!embeds.length) return DecorationSet.empty;

    if (previewUrl && csrf) {
      scheduleFetch(embeds.map((item) => item.token));
    }

    const decorations: Decoration[] = [];
    for (const { pos, end, token } of embeds) {
      const isEditing = selectionFrom <= end && selectionTo >= pos;
      const entry = cache.get(token) ?? { status: "loading" as const, html: "" };
      decorations.push(
        Decoration.node(pos, end, {
          class: isEditing ? "milkdown-embed-source is-editing" : "milkdown-embed-source is-collapsed",
        }),
      );
      decorations.push(
        Decoration.widget(end, buildWidget(token, entry), {
          key: `embed:${token}:${entry.status}`,
          side: -1,
          ignoreSelection: true,
        }),
      );
    }
    return DecorationSet.create(doc, decorations);
  };

  return $prose(
    () =>
      new Plugin<DecorationSet>({
        key: inlineEmbedPluginKey,
        state: {
          init(_config, state) {
            return buildDecorations(state.doc, state.selection.from, state.selection.to);
          },
          apply(tr, oldSet, _oldState, newState) {
            if (!tr.docChanged && !tr.selectionSet && !tr.getMeta(inlineEmbedPluginKey)) {
              return oldSet;
            }
            return buildDecorations(newState.doc, newState.selection.from, newState.selection.to);
          },
        },
        view(view) {
          currentView = view;
          if (pendingRefresh) triggerRefresh();
          return {
            destroy() {
              window.clearTimeout(debounceTimer);
              activeAbort?.abort();
              currentView = null;
            },
          };
        },
        props: {
          decorations(state) {
            return inlineEmbedPluginKey.getState(state);
          },
        },
      }),
  );
}
