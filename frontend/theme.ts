const storageKey = "catetpacil-theme";
const themes = new Set(["system", "light", "dark", "mocha"]);
const root = document.documentElement;
let theme = "system";

try {
  const saved = localStorage.getItem(storageKey);
  if (saved && themes.has(saved)) theme = saved;
} catch {
  // Storage can be unavailable in private or restricted browser contexts.
}

// This script runs in the head so a saved theme is applied before first paint.
root.dataset.theme = theme;

document.addEventListener("DOMContentLoaded", () => {
  const selector = document.querySelector<HTMLSelectElement>("[data-theme-select]");
  if (!selector) return;
  selector.value = theme;
  selector.hidden = false;
  selector.addEventListener("change", () => {
    if (!themes.has(selector.value)) return;
    root.dataset.theme = selector.value;
    try {
      localStorage.setItem(storageKey, selector.value);
    } catch {
      // The current page can still switch themes without storage.
    }
  });
});
