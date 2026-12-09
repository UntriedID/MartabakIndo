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

for (const discussion of document.querySelectorAll<HTMLElement>("[data-inline-heading]")) {
  const heading = document.getElementById(discussion.dataset.inlineHeading ?? "");
  if (!heading?.closest("[data-article-body], [data-markdown-body]")) continue;
  heading.after(discussion);
  if (location.hash === new URL(`#${discussion.id}`, location.href).hash) {
    if (discussion instanceof HTMLDetailsElement) discussion.open = true;
    discussion.scrollIntoView();
  }
}
