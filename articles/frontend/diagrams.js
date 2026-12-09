const blocks = document.querySelectorAll("[data-article-body] pre > code.language-mermaid");

if (blocks.length) {
  import("./diagram.js").then(({ createDiagram }) => {
    for (const block of blocks) {
      try {
        block.parentElement.replaceWith(createDiagram(block.textContent));
      } catch {
        // Keep the Mermaid source readable if the diagram cannot be rendered.
      }
    }
  }).catch(() => {});
}
