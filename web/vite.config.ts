import { readFileSync } from "node:fs";
import { defineConfig } from "vite";
import chain from "./public/catalog/chain.json";
import crew from "./public/catalog/crew.json";
import letters from "./public/catalog/letters.json";
import catalog from "./public/catalog/rules.json";
import tills from "./public/catalog/tills.json";
import { pageSlots } from "./src/slots";
import type { Person, RulesCatalog, Till } from "./src/types";

// The counter, the note and the crew are part of the page itself, so nothing moves when the
// script starts, and there is something to see without it.
const first = tills[0]!.id;
const note = readFileSync(new URL(`./public/notes/${first}.svg`, import.meta.url), "utf8");
const slots = pageSlots(
  catalog as RulesCatalog,
  tills as unknown as Till[],
  crew as unknown as Person[],
  note,
  chain,
  letters,
);

export default defineConfig({
  plugins: [
    {
      name: "page-slots",
      transformIndexHtml: (html) =>
        html.replace(/\{\{(\w+)\}\}/g, (_, name: string) => {
          const value = slots[name];
          if (value === undefined) throw new Error(`index.html uses an unknown slot: ${name}`);
          return value;
        }),
    },
  ],
});
