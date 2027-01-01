/** Fourteen requests, as letters. The visitor is the miner, and decides which ones to answer. */
import { el } from "./dom";

export function setUpLetters(): void {
  const letters = [...document.querySelectorAll<HTMLButtonElement>("[data-letter]")];
  const open = el<HTMLButtonElement>("open-letters");
  const result = el("letters-result");
  const picked = (): HTMLButtonElement[] => letters.filter((letter) => letter.ariaPressed === "true");
  let opened = false;

  const count = (): void => {
    const many = picked().length;
    result.textContent = many === 0 ? "None picked yet." : `${many} picked.`;
  };

  const reveal = (): void => {
    let fooled = 0;
    let missed = 0;
    const [first, copy] = ["signed", "replay"].map((id) => el(`letter-${id}`));
    // The copy is the same letter again, so either of the two is a right answer. Both is not.
    const swapped = copy!.ariaPressed === "true" && first!.ariaPressed !== "true";
    for (const letter of letters) {
      const twin = letter === first || letter === copy;
      const real = (letter.dataset.letter === "real") !== (twin && swapped);
      const chosen = letter.ariaPressed === "true";
      if (chosen && !real) fooled += 1;
      if (!chosen && real) missed += 1;
      letter.classList.toggle("is-wrong", chosen !== real);
      letter.parentElement!.querySelector<HTMLElement>(".letter__truth")!.hidden = false;
      letter.disabled = true;
    }
    const answered = 3 - missed;
    result.textContent =
      fooled === 0 && missed === 0
        ? "You answered the three real ones and nobody else. So did the recorded miner."
        : `You answered ${answered} of the 3 real ones and ${fooled} ${fooled === 1 ? "forgery" : "forgeries"}.`;
  };

  for (const letter of letters) {
    letter.addEventListener("click", () => {
      letter.ariaPressed = String(letter.ariaPressed !== "true");
      count();
    });
  }
  open.addEventListener("click", () => {
    opened = !opened;
    open.textContent = opened ? "Seal them again" : "Open them all";
    if (opened) return reveal();
    for (const letter of letters) {
      letter.ariaPressed = "false";
      letter.disabled = false;
      letter.classList.remove("is-wrong");
      letter.parentElement!.querySelector<HTMLElement>(".letter__truth")!.hidden = true;
    }
    count();
  });
}
