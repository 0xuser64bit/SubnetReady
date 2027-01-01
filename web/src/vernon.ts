/** Vernon Ten, who is v10 of the SDK, and has an opinion about whatever the tools just found. */
import { el } from "./dom";
import type { Person } from "./types";

export type Say = (key: string) => void;

export function setUpVernon(crew: Person[]): Say {
  const lines = crew.find((person) => person.id === "ten")?.says ?? {};
  const quote = el("vernon-says");
  return (key) => {
    const line = lines[key];
    if (line !== undefined && quote.textContent !== line) quote.textContent = line;
  };
}
