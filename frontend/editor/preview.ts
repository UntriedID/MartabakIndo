let drawDiagram: typeof import("../diagram").createDiagram | undefined;
let pendingPreviewCount = 0;

function diagramPreview(source: string) {
  try {
    if (drawDiagram) return drawDiagram(source);
  } catch {
    // Invalid source and load failures are reported in the editor below.
  }
  const message = document.createElement("p");
  message.className = "form-error text-sm";
  message.textContent = drawDiagram
    ? "Diagram belum bisa ditampilkan. Periksa sintaks Mermaid."
    : "Perender diagram gagal dimuat.";
  return message;
}

export function renderDiagram(language: string, source: string, applyPreview: (preview: HTMLElement) => void) {
  if (language.toLowerCase() !== "mermaid" || !source.trim()) return null;
  if (drawDiagram) return diagramPreview(source);

  const loading = document.createElement("div");
  loading.id = `pending-diagram-${++pendingPreviewCount}`;
  loading.textContent = "Menyiapkan diagram…";
  const update = () => requestAnimationFrame(() => {
    // Crepe sanitizes the returned HTML. An outdated preview no longer has this marker.
    if (document.getElementById(loading.id)) applyPreview(diagramPreview(source));
  });
  import("../diagram").then(({ createDiagram }) => {
    drawDiagram = createDiagram;
    update();
  }, update);
  return loading;
}
