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
  const heading = document.getElementById(discussion.dataset.inlineHeading ?? "");
  if (!heading?.closest("[data-article-body], [data-markdown-body]")) continue;
  heading.after(discussion);
}

function revealLinkedDiscussion() {
  if (!location.hash) return;
  let id: string;
  try {
    id = decodeURIComponent(location.hash.slice(1));
  } catch {
    return;
  }
  const target = document.getElementById(id);
  const discussion = target?.closest("[data-inline-heading], [data-article-discussion]");
  if (!target || !discussion) return;
  const entries = discussion.querySelector<HTMLDetailsElement>("[data-discussion-entries]");
  if (entries) entries.open = true;
  target.scrollIntoView();
}

if (discussions.length || document.querySelector("[data-article-discussion]")) {
  revealLinkedDiscussion();
  window.addEventListener("hashchange", revealLinkedDiscussion);
}
