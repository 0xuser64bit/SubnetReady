/** One epoch's pay, torn up the way a local chain divided it. Recorded by `make witness`. */
import { el } from "./dom";

const SAYS: Record<string, string> = {
  leaky: "Seven people who did no work share the rest.",
  sound: "Same subnet, same miners, same questions. Only the scoring file changed.",
};

export function setUpChain(): void {
  const note = el("torn");
  const buttons = [...document.querySelectorAll<HTMLButtonElement>("[data-scorer-choice]")];
  for (const button of buttons) {
    button.addEventListener("click", () => {
      const choice = button.dataset.scorerChoice ?? "leaky";
      note.dataset.scorer = choice;
      el("cut-share").textContent = button.dataset.share ?? "";
      el("cut-says").textContent = SAYS[choice] ?? "";
      for (const other of buttons) other.setAttribute("aria-pressed", String(other === button));
    });
  }
}
