type ThemeName = "system" | "light" | "dark" | "mocha";

const storageKey = "catetpacil-theme";
const themeLabels: Record<ThemeName, string> = {
  system: "Sistem",
  light: "Terang",
  dark: "Gelap",
  mocha: "Mocha",
};
const isThemeName = (value: string | null | undefined): value is ThemeName =>
  value === "system" || value === "light" || value === "dark" || value === "mocha";

const root = document.documentElement;
let theme: ThemeName = "system";

try {
  const saved = localStorage.getItem(storageKey);
  if (isThemeName(saved)) theme = saved;
} catch {
  // Storage can be unavailable in private or restricted browser contexts.
}

// This script runs in the head so a saved theme is applied before first paint.
const systemColor = window.matchMedia("(prefers-color-scheme: dark)");
const applyTheme = (selected: ThemeName) => {
  root.dataset.theme = selected;
  root.dataset.bsTheme = selected === "system"
    ? (systemColor.matches ? "dark" : "light")
    : selected === "light" ? "light" : "dark";
};
applyTheme(theme);
systemColor.addEventListener("change", () => {
  if (theme === "system") applyTheme(theme);
});

document.addEventListener("DOMContentLoaded", () => {
  const menu = document.querySelector<HTMLDetailsElement>("[data-theme-menu]");
  if (!menu) return;

  const trigger = menu.querySelector<HTMLElement>("[data-theme-trigger]");
  const label = menu.querySelector<HTMLElement>("[data-theme-label]");
  const icons = menu.querySelectorAll<SVGElement>("[data-theme-icon]");
  const options = menu.querySelectorAll<HTMLButtonElement>("[data-theme-value]");

  const syncControl = (selected: ThemeName) => {
    const name = themeLabels[selected];
    if (trigger) {
      trigger.setAttribute("aria-label", `Tema tampilan: ${name}`);
      trigger.title = `Tema: ${name}`;
    }
    if (label) {
      label.textContent = name;
    }
    for (const icon of icons) {
      icon.toggleAttribute("hidden", icon.dataset.themeIcon !== selected);
    }
    for (const option of options) {
      const active = option.dataset.themeValue === selected;
      option.setAttribute("aria-checked", String(active));
      option.classList.toggle("is-active", active);
    }
  };

  syncControl(theme);
  menu.hidden = false;

  for (const option of options) {
    option.addEventListener("click", () => {
      const next = option.dataset.themeValue;
      if (!isThemeName(next)) return;
      theme = next;
      applyTheme(theme);
      syncControl(theme);
      menu.open = false;
      try {
        localStorage.setItem(storageKey, next);
      } catch {
        // The current page can still switch themes without storage.
      }
    });
  }
});
