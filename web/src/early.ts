/** Buttons that are on the page before the files behind them have arrived. */
import { errorText } from "./dom";

interface Wait<T> {
  /** Which buttons need the files. */
  buttons: string;
  load: () => Promise<T>;
  /** Tell the visitor how it is going. */
  say: (text: string) => void;
  waiting: string;
  failed: string;
}

/**
 * Load the files some buttons need. Clicks that come too early are kept and given back once
 * somebody listens, after `start`. If loading fails, the next click tries again.
 */
export async function whenLoaded<T>(wait: Wait<T>, start: (loaded: T) => void): Promise<void> {
  let kept: HTMLElement[] = [];
  let clicked = (): void => undefined;
  const keep = (event: Event): void => {
    const button = (event.target as Element).closest<HTMLElement>(wait.buttons);
    if (button === null) return;
    if (kept.at(-1) !== button) kept.push(button); // Somebody impatient presses twice.
    wait.say(wait.waiting);
    clicked();
  };
  document.addEventListener("click", keep, true);
  for (;;) {
    try {
      const loaded = await wait.load();
      document.removeEventListener("click", keep, true);
      start(loaded);
      break;
    } catch (error) {
      kept = [];
      wait.say(`${wait.failed} ${errorText(error)}. Press the button to try again.`);
      await new Promise<void>((again) => (clicked = again));
    }
  }
  for (const button of kept) button.click();
}
