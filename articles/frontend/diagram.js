import DOMPurify from "dompurify";
import { render } from "pele";

// Use the same rendering policy for draft and published diagrams.
export function createDiagram(source) {
  const { svg } = render(source, {
    images: false,
    links: false,
    outputLimit: 500_000,
    maxEdges: 300,
  });
  const diagram = document.createElement("div");
  diagram.className = "article-diagram";
  diagram.append(DOMPurify.sanitize(svg, {
    USE_PROFILES: { svg: true, svgFilters: true },
    RETURN_DOM_FRAGMENT: true,
  }));
  return diagram;
}
