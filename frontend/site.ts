import "./styles/site.pcss";
import "bootstrap/js/dist/alert.js";
import "bootstrap/js/dist/collapse.js";

const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
if (!reducedMotion && "IntersectionObserver" in window) {
  const revealObserver = new IntersectionObserver((entries, observer) => {
    entries.forEach((entry) => {
      if (!entry.isIntersecting) return;
      entry.target.classList.add("is-visible");
      observer.unobserve(entry.target);
    });
  }, { threshold: 0.12, rootMargin: "0px 0px -32px 0px" });
  document.querySelectorAll<HTMLElement>("[data-reveal]").forEach((item, index) => {
    item.classList.add("reveal-pending");
    item.style.setProperty("--reveal-delay", `${Math.min(index % 5, 4) * 65}ms`);
    revealObserver.observe(item);
  });
}
