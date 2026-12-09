import type { EditorView } from "@milkdown/kit/prose/view";
import { TextSelection } from "@milkdown/kit/prose/state";

export function updateTableOfContents(toc: HTMLDetailsElement, view: EditorView) {
  const entries: HTMLLIElement[] = [];
  const doc = view.state.doc;
  doc.descendants((node, position) => {
    if (node.type.name !== "heading" || !node.textContent.trim()) return;
    const item = document.createElement("li");
    item.dataset.headingLevel = String(node.attrs.level);
    const button = document.createElement("button");
    button.type = "button";
    button.className = "text-start underline decoration-line underline-offset-4";
    button.textContent = node.textContent;
    button.addEventListener("click", () => {
      if (view.state.doc !== doc) {
        updateTableOfContents(toc, view);
        return;
      }
      const selection = TextSelection.create(doc, position + 1);
      view.dispatch(view.state.tr.setSelection(selection));
      view.focus();
      const heading = view.nodeDOM(position);
      if (heading instanceof Element) heading.scrollIntoView({ block: "start" });
    });
    item.append(button);
    entries.push(item);
  });
  toc.querySelector("ul")?.replaceChildren(...entries);
  toc.hidden = entries.length === 0;
}
