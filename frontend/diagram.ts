import DOMPurify from "dompurify";
import { render } from "pele";

// Use the same rendering policy for draft and published diagrams.
export function createDiagram(source: string) {
  const { svg } = render(source, {
    images: false,
    links: false,
    outputLimit: 500_000,
    maxEdges: 300,
  });
  const diagram = document.createElement("div");
  diagram.className = "article-diagram";
  const fragment = DOMPurify.sanitize(svg, {
    USE_PROFILES: { svg: true, svgFilters: true },
    RETURN_DOM_FRAGMENT: true,
  });
  if (!fragment) throw new Error("SVG tidak dapat ditampilkan.");
  diagram.append(fragment);
  return diagram;
}
