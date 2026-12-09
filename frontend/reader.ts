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
  const discussion = discussions.find((item) => location.hash === new URL(`#${item.id}`, location.href).hash);
  if (!discussion) return;
  const entries = discussion.querySelector<HTMLDetailsElement>("[data-discussion-entries]");
  if (entries) entries.open = true;
  discussion.scrollIntoView();
}

if (discussions.length) {
  revealLinkedDiscussion();
  window.addEventListener("hashchange", revealLinkedDiscussion);
}
