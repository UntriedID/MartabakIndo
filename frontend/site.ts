import "@fontsource-variable/inter";
import "@fontsource/instrument-serif/latin-400.css";
import "./styles/site.pcss";

const toggle = document.querySelector<HTMLButtonElement>("[data-menu-toggle]");
const menu = document.querySelector<HTMLElement>("[data-menu]");
if (toggle && menu) {
  const desktop = matchMedia("(min-width: 40rem)");
  const setMenu = (open: boolean) => {
    menu.hidden = !open;
    toggle.setAttribute("aria-expanded", String(open));
  };
  toggle.hidden = false;
  setMenu(desktop.matches);
  desktop.addEventListener("change", () => setMenu(desktop.matches));
  toggle.addEventListener("click", () => setMenu(menu.hasAttribute("hidden")));
  menu.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && !desktop.matches) {
      setMenu(false);
      toggle.focus();
    }
  });
}

for (const button of document.querySelectorAll<HTMLButtonElement>("[data-dismiss]")) {
  button.hidden = false;
  button.addEventListener("click", () => button.closest("[data-message]")?.remove());
}
