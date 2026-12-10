import "@fontsource-variable/inter";
import "./styles/site.pcss";

const toggle = document.querySelector<HTMLButtonElement>("[data-menu-toggle]");
const menu = document.querySelector<HTMLElement>("[data-menu]");
let closeMobileMenu = () => {};
if (toggle && menu) {
  const desktop = matchMedia("(min-width: 62rem)");
  const setMenu = (open: boolean) => {
    menu.hidden = !open;
    toggle.setAttribute("aria-expanded", String(open));
  };
  closeMobileMenu = () => {
    if (!desktop.matches) setMenu(false);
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

const navPopovers = Array.from(document.querySelectorAll<HTMLDetailsElement>("[data-account-menu], [data-theme-menu]"));
if (navPopovers.length > 0) {
  for (const popover of navPopovers) {
    popover.addEventListener("toggle", () => {
      if (!popover.open) return;
      for (const other of navPopovers) {
        if (other !== popover && other.open) other.open = false;
      }
    });
    popover.addEventListener("keydown", (event) => {
      if (event.key === "Escape" && popover.open) {
        popover.open = false;
        popover.querySelector("summary")?.focus();
      }
    });
  }
  document.addEventListener("click", (event) => {
    if (!(event.target instanceof Node)) return;
    for (const popover of navPopovers) {
      if (popover.open && !popover.contains(event.target)) {
        popover.open = false;
      }
    }
  });
}

const searchTemplate = document.querySelector<HTMLTemplateElement>("#global-search-template");
if (searchTemplate && typeof HTMLDialogElement !== "undefined" && typeof HTMLDialogElement.prototype.showModal === "function") {
  let openSearch: Promise<(trigger: HTMLAnchorElement) => void> | undefined;
  for (const trigger of document.querySelectorAll<HTMLAnchorElement>("[data-open-global-search]")) {
    trigger.setAttribute("aria-haspopup", "dialog");
    trigger.addEventListener("click", async (event) => {
      if (event.defaultPrevented || event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      closeMobileMenu();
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

const latexPreviewUrl = document.body.dataset.latexPreviewUrl;
if (latexPreviewUrl && document.querySelector("[data-inline-latex-preview]")) {
  void import("./inline-latex-preview").then(({ mountInlineLatexPreviews }) => {
    mountInlineLatexPreviews(latexPreviewUrl);
  });
}

if (document.querySelector("[data-vote-widget]")) {
  void import("./votes").then(({ mountVoteControls }) => {
    mountVoteControls();
  });
}

const tagPickerForms = Array.from(document.querySelectorAll<HTMLFormElement>("form")).filter(
  (form) => !form.hasAttribute("data-upload-form") && form.querySelector("[data-tag-picker]"),
);
if (tagPickerForms.length > 0) {
  void import("./upload/tags").then(({ mountTagPicker }) => {
    for (const form of tagPickerForms) mountTagPicker(form);
  });
}

const comboPickerForms = Array.from(document.querySelectorAll<HTMLFormElement>("form")).filter(
  (form) => !form.hasAttribute("data-upload-form") && form.querySelector("[data-combo-picker]"),
);
if (comboPickerForms.length > 0) {
  void import("./upload/combo").then(({ mountComboPickers }) => {
    for (const form of comboPickerForms) mountComboPickers(form);
  });
}

const homeSearch = document.querySelector<HTMLElement>("[data-home-search]");
if (homeSearch) {
  void import("./home-search").then(({ mountHomeSearch }) => {
    mountHomeSearch(homeSearch);
  });
}
