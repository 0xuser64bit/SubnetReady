import { defineConfig } from "vite";
import catalog from "./public/catalog/rules.json";
import samples from "./public/catalog/samples.json";
import { heroSlots } from "./src/hero";
import type { RulesCatalog, Sample } from "./src/types";

// The example report is part of the page itself, so nothing moves when the script starts.
const slots = heroSlots(catalog as RulesCatalog, (samples as Sample[])[0]!);

export default defineConfig({
  plugins: [
    {
      name: "hero-report",
      transformIndexHtml: (html) =>
        html.replace(/\{\{(\w+)\}\}/g, (_, name: string) => {
          const value = slots[name];
          if (value === undefined) throw new Error(`index.html uses an unknown slot: ${name}`);
          return value;
        }),
    },
  ],
});
