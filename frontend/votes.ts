interface VoteResponse {
  score?: number;
  user_vote?: number;
}

function applyVoteState(widget: HTMLElement, score: number, userVote: number) {
  const scoreEl = widget.querySelector<HTMLElement>("[data-vote-score]");
  if (scoreEl) scoreEl.textContent = String(score);
  widget.classList.toggle("is-upvoted", userVote === 1);
  widget.classList.toggle("is-downvoted", userVote === -1);
  const up = widget.querySelector<HTMLButtonElement>('[data-vote-button="1"]');
  const down = widget.querySelector<HTMLButtonElement>('[data-vote-button="-1"]');
  if (up) up.setAttribute("aria-pressed", String(userVote === 1));
  if (down) down.setAttribute("aria-pressed", String(userVote === -1));
}

export function mountVoteControls() {
  for (const widget of document.querySelectorAll<HTMLElement>("[data-vote-widget]")) {
    if (widget.dataset.voteBound === "1") continue;
    widget.dataset.voteBound = "1";
    let pending = false;

    for (const form of widget.querySelectorAll<HTMLFormElement>("[data-vote-form]")) {
      form.addEventListener("submit", async (event) => {
        if (event.defaultPrevented) return;
        event.preventDefault();
        if (pending) return;
        pending = true;
        try {
          const response = await fetch(form.action, {
            method: "POST",
            body: new FormData(form),
            headers: { "X-Requested-With": "XMLHttpRequest" },
          });
          if (!response.ok) {
            form.submit();
            return;
          }
          const data: VoteResponse = await response.json();
          if (typeof data.score === "number" && typeof data.user_vote === "number") {
            applyVoteState(widget, data.score, data.user_vote);
          }
        } catch {
          form.submit();
        } finally {
          pending = false;
        }
      });
    }
  }
}
