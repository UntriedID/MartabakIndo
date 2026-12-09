import "@fontsource-variable/inter";
import "./styles/site.pcss";

const toggle = document.querySelector<HTMLButtonElement>("[data-menu-toggle]");
const menu = document.querySelector<HTMLElement>("[data-menu]");
if (toggle && menu) {
  const desktop = matchMedia("(min-width: 62rem)");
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

const searchTemplate = document.querySelector<HTMLTemplateElement>("#global-search-template");
if (searchTemplate && typeof HTMLDialogElement !== "undefined" && typeof HTMLDialogElement.prototype.showModal === "function") {
  let openSearch: Promise<(trigger: HTMLAnchorElement) => void> | undefined;
  for (const trigger of document.querySelectorAll<HTMLAnchorElement>("[data-open-global-search]")) {
    trigger.setAttribute("aria-haspopup", "dialog");
    trigger.addEventListener("click", async (event) => {
      if (event.defaultPrevented || event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      try {
        openSearch ??= import("./global-search").then(({ mountGlobalSearch }) => mountGlobalSearch(searchTemplate));
        (await openSearch)(trigger);
      } catch {
        openSearch = undefined;
        window.location.assign(trigger.href);
      }
    });
  }
}
