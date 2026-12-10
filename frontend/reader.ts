const blocks = document.querySelectorAll(":is([data-article-body], [data-markdown-body]) pre > code.language-mermaid");

if (blocks.length) {
  import("./diagram").then(({ createDiagram }) => {
    for (const block of blocks) {
      try {
        block.parentElement?.replaceWith(createDiagram(block.textContent ?? ""));
      } catch {
        // Keep the Mermaid source readable if the diagram cannot be rendered.
      }
    }
  }).catch(() => {});
}

const discussions = Array.from(document.querySelectorAll<HTMLElement>("[data-inline-heading]"));
for (const discussion of discussions) {
  const headingId = discussion.dataset.inlineHeading ?? "";
  if (!headingId) continue;
  const heading = Array.from(document.querySelectorAll<HTMLElement>("[data-article-body] [id], [data-markdown-body] [id]"))
    .find((el) => el.id === headingId && !el.closest("[data-note-transclusion]"));
  if (!heading) continue;
  heading.after(discussion);
}

function splitHighlightedHtml(rawHtml: string): string[] {
  let normalized = rawHtml.replace(/\r\n/g, "\n").replace(/\r/g, "\n");
  if (normalized.endsWith("\n")) normalized = normalized.slice(0, -1);

  const lines: string[] = [];
  const openTags: string[] = [];
  let current = "";
  const tokenPattern = /(<[^>]+>|\n)/g;
  let lastIndex = 0;

  for (const match of normalized.matchAll(tokenPattern)) {
    const index = match.index ?? 0;
    if (index > lastIndex) current += normalized.slice(lastIndex, index);
    const token = match[0];
    if (token === "\n") {
      current += "</span>".repeat(openTags.length);
      lines.push(current);
      current = openTags.join("");
    } else if (token.startsWith("</span")) {
      openTags.pop();
      current += token;
    } else if (token.startsWith("<span")) {
      openTags.push(token);
      current += token;
    } else {
      current += token;
    }
    lastIndex = index + token.length;
  }

  if (lastIndex < normalized.length) current += normalized.slice(lastIndex);
  current += "</span>".repeat(openTags.length);
  lines.push(current);
  return lines;
}

function enhanceArticleCodeBlocks(): void {
  const articleBody = document.querySelector<HTMLElement>("[data-article-body][data-code-discussions-enabled='1']");
  if (!articleBody) return;

  const canComment = articleBody.dataset.canCommentCode === "1";
  const composerTemplate = document.querySelector<HTMLTemplateElement>("#code-line-composer-template");
  const preBlocks = Array.from(articleBody.querySelectorAll<HTMLPreElement>("pre")).filter((pre) => {
    if (pre.closest("[data-note-transclusion]")) return false;
    const code = pre.querySelector(":scope > code");
    return Boolean(code && !code.classList.contains("language-mermaid"));
  });

  if (!preBlocks.length) return;

  let activeComposer: HTMLElement | null = null;
  let activeSelection: { blockIndex: number; start: number; end: number } | null = null;

  const clearLineSelection = () => {
    for (const row of articleBody.querySelectorAll<HTMLElement>(".code-line-row.is-selected")) {
      row.classList.remove("is-selected");
    }
  };

  const closeComposer = () => {
    activeComposer?.remove();
    activeComposer = null;
    activeSelection = null;
    clearLineSelection();
  };

  const highlightSelection = (blockIndex: number, start: number, end: number) => {
    clearLineSelection();
    for (let line = start; line <= end; line += 1) {
      const row = articleBody.querySelector<HTMLElement>(
        `.code-line-row[data-code-block="${blockIndex}"][data-code-line="${line}"]`,
      );
      row?.classList.add("is-selected");
    }
  };

  const openComposer = (blockIndex: number, startLine: number, endLine: number, maxLines: number) => {
    if (!composerTemplate) return;
    const start = Math.max(1, Math.min(startLine, endLine));
    const end = Math.min(maxLines, Math.max(startLine, endLine));

    closeComposer();
    const anchorRow = articleBody.querySelector<HTMLElement>(
      `.code-line-row[data-code-block="${blockIndex}"][data-code-line="${end}"]`,
    );
    if (!anchorRow) return;

    const fragment = composerTemplate.content.cloneNode(true) as DocumentFragment;
    const panel = fragment.querySelector<HTMLElement>("[data-code-line-composer]");
    if (!panel) return;

    const blockField = panel.querySelector<HTMLInputElement>("[data-composer-block]");
    const startField = panel.querySelector<HTMLInputElement>("[data-composer-start]");
    const endField = panel.querySelector<HTMLInputElement>("[data-composer-end]");
    const heading = panel.querySelector<HTMLElement>("[data-composer-heading]");
    const loginLink = panel.querySelector<HTMLAnchorElement>("[data-composer-login]");

    const syncHeading = (from: number, to: number) => {
      const label = to > from ? `Baris ${from}–${to}` : `Baris ${from}`;
      if (heading) heading.textContent = `Diskusi kode · ${label}`;
      if (loginLink) {
        const base = loginLink.getAttribute("href") ?? "";
        const targetHash = encodeURIComponent(`#kode-${blockIndex}-baris-${to}`);
        if (!base.includes("%23")) loginLink.href = `${base}${targetHash}`;
      }
      highlightSelection(blockIndex, from, to);
      activeSelection = { blockIndex, start: from, end: to };
    };

    if (blockField) blockField.value = String(blockIndex);
    if (startField) {
      startField.max = String(maxLines);
      startField.value = String(start);
    }
    if (endField) {
      endField.max = String(maxLines);
      endField.value = String(end);
    }
    syncHeading(start, end);

    const onRangeChange = () => {
      if (!startField || !endField) return;
      const s = Math.max(1, Math.min(maxLines, Number.parseInt(startField.value, 10) || 1));
      const e = Math.max(s, Math.min(maxLines, Number.parseInt(endField.value, 10) || s));
      syncHeading(s, e);
    };
    startField?.addEventListener("input", onRangeChange);
    endField?.addEventListener("input", onRangeChange);

    for (const closeButton of panel.querySelectorAll<HTMLButtonElement>("[data-composer-close]")) {
      closeButton.addEventListener("click", closeComposer);
    }

    anchorRow.after(panel);
    activeComposer = panel;
    panel.querySelector<HTMLInputElement>("input[name='title']")?.focus();
  };

  preBlocks.forEach((pre, idx) => {
    const blockIndex = idx + 1;
    const code = pre.querySelector<HTMLElement>(":scope > code");
    if (!code) return;

    const rawText = code.textContent ?? "";
    const langMatch = code.className.match(/language-([^\s]+)/);
    const language = langMatch ? langMatch[1] : "";
    const lines = splitHighlightedHtml(code.innerHTML);

    const shell = document.createElement("div");
    shell.className = "code-block-shell";
    shell.dataset.codeBlockShell = String(blockIndex);

    const header = document.createElement("div");
    header.className = "code-block-header";
    const meta = document.createElement("div");
    meta.className = "d-flex flex-wrap align-items-center gap-2";
    const langBadge = document.createElement("span");
    langBadge.className = "code-block-lang";
    langBadge.textContent = language || "kode";
    meta.append(langBadge);
    if (canComment) {
      const hint = document.createElement("span");
      hint.className = "code-block-hint";
      hint.textContent = "Klik nomor baris untuk diskusi";
      meta.append(hint);
    }

    const copyButton = document.createElement("button");
    copyButton.type = "button";
    copyButton.className = "code-block-copy";
    copyButton.textContent = "Salin";
    copyButton.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(rawText);
        copyButton.textContent = "Tersalin";
        window.setTimeout(() => { copyButton.textContent = "Salin"; }, 1400);
      } catch {
        copyButton.textContent = "Gagal";
      }
    });
    header.append(meta, copyButton);

    const body = document.createElement("div");
    body.className = "code-block-body";
    body.setAttribute("role", "region");
    body.setAttribute("aria-label", `Blok kode ${blockIndex}${language ? ` (${language})` : ""}`);

    lines.forEach((lineHtml, lineIdx) => {
      const lineNumber = lineIdx + 1;
      const row = document.createElement("div");
      row.id = `kode-${blockIndex}-baris-${lineNumber}`;
      row.className = "code-line-row";
      row.dataset.codeBlock = String(blockIndex);
      row.dataset.codeLine = String(lineNumber);

      if (canComment) {
        const gutter = document.createElement("button");
        gutter.type = "button";
        gutter.className = "code-line-gutter";
        gutter.setAttribute("aria-label", `Diskusikan baris ${lineNumber} pada blok kode ${blockIndex}`);
        gutter.title = `Klik untuk diskusi baris ${lineNumber} (Shift+klik untuk rentang baris)`;
        const num = document.createElement("span");
        num.className = "code-line-number";
        num.textContent = String(lineNumber);
        const plus = document.createElement("span");
        plus.className = "code-line-add";
        plus.setAttribute("aria-hidden", "true");
        plus.textContent = "+";
        gutter.append(num, plus);
        gutter.addEventListener("click", (event) => {
          if (event.shiftKey && activeSelection && activeSelection.blockIndex === blockIndex) {
            openComposer(blockIndex, activeSelection.start, lineNumber, lines.length);
          } else {
            openComposer(blockIndex, lineNumber, lineNumber, lines.length);
          }
        });
        row.append(gutter);
      } else {
        const gutter = document.createElement("span");
        gutter.className = "code-line-gutter code-line-gutter--static";
        gutter.textContent = String(lineNumber);
        row.append(gutter);
      }

      const codeCell = document.createElement("code");
      codeCell.className = "code-line-code";
      codeCell.innerHTML = lineHtml || " ";
      row.append(codeCell);
      body.append(row);
    });

    shell.append(header, body);
    pre.replaceWith(shell);
  });

  // Mount server-rendered code-line discussion groups directly underneath their target lines.
  const groups = Array.from(document.querySelectorAll<HTMLElement>("[data-code-line-group]"));
  for (const group of groups) {
    const blockIndex = group.dataset.codeBlock ?? "";
    const lineEnd = group.dataset.codeLineEnd ?? "";
    const targetRow = articleBody.querySelector<HTMLElement>(
      `.code-line-row[data-code-block="${blockIndex}"][data-code-line="${lineEnd}"]`,
    );
    if (!targetRow) continue;

    // Avoid duplicate IDs between the code row and discussion container.
    if (group.id && targetRow.id === group.id) {
      group.removeAttribute("id");
    }
    targetRow.after(group);

    // Highlight every line covered by any thread in this group and mark the gutter count.
    const count = Number.parseInt(group.dataset.threadCount ?? "0", 10) || 0;
    const gutter = targetRow.querySelector<HTMLElement>(".code-line-gutter");
    if (gutter && count > 0) {
      const badge = document.createElement("span");
      badge.className = "code-line-count";
      badge.textContent = String(count);
      badge.title = `${count} diskusi pada baris ini`;
      gutter.append(badge);
    }

    for (const threadEl of group.querySelectorAll<HTMLElement>("[data-thread-line-start]")) {
      const s = Number.parseInt(threadEl.dataset.threadLineStart ?? lineEnd, 10);
      const e = Number.parseInt(threadEl.dataset.threadLineEnd ?? lineEnd, 10);
      if (!Number.isNaN(s) && !Number.isNaN(e)) {
        for (let line = s; line <= e; line += 1) {
          articleBody.querySelector<HTMLElement>(
            `.code-line-row[data-code-block="${blockIndex}"][data-code-line="${line}"]`,
          )?.classList.add("has-discussions");
        }
      }
    }
  }
}

enhanceArticleCodeBlocks();

function revealLinkedDiscussion() {
  if (!location.hash) return;
  let id: string;
  try {
    id = decodeURIComponent(location.hash.slice(1));
  } catch {
    return;
  }
  const target = document.getElementById(id);
  if (!target) return;

  const discussion = target.closest("[data-inline-heading], [data-article-discussion], [data-code-line-group]");
  if (discussion) {
    const entries = discussion.querySelector<HTMLDetailsElement>("[data-discussion-entries]");
    if (entries) entries.open = true;
  }

  if (target.dataset.threadLineStart && discussion instanceof HTMLElement && discussion.dataset.codeBlock) {
    const block = discussion.dataset.codeBlock;
    const start = Number.parseInt(target.dataset.threadLineStart, 10);
    const end = Number.parseInt(target.dataset.threadLineEnd ?? target.dataset.threadLineStart, 10);
    if (!Number.isNaN(start) && !Number.isNaN(end)) {
      for (let line = start; line <= end; line += 1) {
        document.querySelector<HTMLElement>(
          `.code-line-row[data-code-block="${block}"][data-code-line="${line}"]`,
        )?.classList.add("is-selected");
      }
    }
  }

  if (discussion || target.classList.contains("code-line-row")) {
    target.scrollIntoView();
  }
}

if (
  discussions.length
  || document.querySelector("[data-article-discussion], [data-code-line-group], .code-line-row")
) {
  revealLinkedDiscussion();
  window.addEventListener("hashchange", revealLinkedDiscussion);
}
