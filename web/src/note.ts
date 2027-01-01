/** Changes the banknote on the counter. What it says comes from Python; this only moves it. */
import { cleanDrawing } from "./clean";
import { prefersStillness } from "./dom";
import type { Plate } from "./types";

const SVG = "http://www.w3.org/2000/svg";

/** What the page writes on. A drawing without all of these did not come from our press. */
const PARTS = [
  ".under", ".name", ".office", ".latent", ".signature", ".uv", ".portrait use", ".holes", ".value",
]; // prettier-ignore

export class Note {
  private value = 100;

  constructor(private readonly holder: HTMLElement) {}

  private get svg(): SVGSVGElement {
    return this.holder.querySelector("svg")!;
  }

  /** Put a new, unpunched note on the counter. */
  lay(svg: string): void {
    const drawing = cleanDrawing(svg);
    if (!PARTS.every((part) => drawing.querySelector(part) !== null)) return;
    this.holder.replaceChildren(drawing);
    this.value = 100;
  }

  set lit(on: boolean) {
    this.svg.classList.toggle("lit", on);
  }

  apply(plate: Plate, quietly = false): void {
    const svg = this.svg;
    const still = quietly || prefersStillness();
    const write = (selector: string, text: string): void => {
      svg.querySelector(selector)!.textContent = text;
    };
    write(".under", plate.under);
    write(".name", plate.name);
    write(".office", plate.office);
    write(".latent", plate.latent);
    svg.querySelectorAll(".promise text").forEach((line, i) => (line.textContent = plate.promise[i]!));
    svg.querySelector(".signature")!.setAttribute("d", plate.signature);
    svg.setAttribute("aria-label", plate.label);
    if (plate.lamp !== undefined) {
      const lamp = cleanDrawing(`<svg xmlns="${SVG}">${plate.lamp}</svg>`);
      svg.querySelector(".uv")!.replaceChildren(...lamp.childNodes);
    }
    this.reprint(plate.sitter, still);
    this.punch(plate.holes, still);
    this.count(plate.value, still);
  }

  /** Change the face on the money. It rolls in from the top, as it would off a press. */
  private reprint(sitter: string, still: boolean): void {
    const face = this.svg.querySelector<SVGGElement>(".portrait")!;
    const use = face.querySelector("use")!;
    const href = `/crew/${sitter}.svg#p`;
    if (use.getAttribute("href") === href) return;
    use.setAttribute("href", href);
    if (!still) {
      use.animate([{ clipPath: "inset(0 0 100% 0)" }, { clipPath: "inset(0 0 0% 0)" }], {
        duration: 620,
        easing: "cubic-bezier(.3,0,.3,1)",
      });
    }
  }

  private punch(holes: Plate["holes"], still: boolean): void {
    const host = this.svg.querySelector(".holes")!;
    const before = new Set([...host.children].map((hole) => hole.getAttribute("data-forger")));
    host.replaceChildren(
      ...holes.map((hole) => {
        const path = document.createElementNS(SVG, "path");
        path.setAttribute("d", hole.d);
        path.setAttribute("transform", hole.at);
        path.setAttribute("data-forger", hole.forger);
        return path;
      }),
    );
    if (still) return;
    for (const hole of holes) if (!before.has(hole.forger)) this.drop(hole);
  }

  /** The piece of paper that was punched out falls off the counter. */
  private drop(hole: Plate["holes"][number]): void {
    const [x = 0, y = 0] = (hole.at.match(/-?\d+(\.\d+)?/g) ?? []).map(Number);
    const box = this.svg.getBoundingClientRect();
    const scale = box.width / 1000;
    const chad = document.createElementNS(SVG, "svg");
    chad.setAttribute("viewBox", "-20 -20 40 40");
    chad.setAttribute("aria-hidden", "true");
    chad.classList.add("chad");
    chad.style.cssText = `width:${40 * scale}px;left:${(x - 20) * scale}px;top:${(y - 20) * scale}px`;
    const path = document.createElementNS(SVG, "path");
    path.setAttribute("d", hole.d);
    chad.append(path);
    this.holder.append(chad);
    const side = Math.random() * 90 - 45;
    chad
      .animate(
        [
          { transform: "none", opacity: 1 },
          { transform: `translate(${side * 0.5}px, 40px) rotate(${side * 2}deg)`, opacity: 1, offset: 0.3 },
          { transform: `translate(${side}px, 300px) rotate(${side * 7}deg)`, opacity: 0 },
        ],
        { duration: 1100, easing: "cubic-bezier(.45,.05,.9,.6)" },
      )
      .finished.finally(() => chad.remove());
    this.holder.animate(
      [{ transform: "none" }, { transform: "translateY(3px) rotate(.15deg)" }, { transform: "none" }],
      { duration: 130 },
    );
  }

  private count(value: string, still: boolean): void {
    const text = this.svg.querySelector(".value")!;
    const to = Number(value);
    const from = this.value;
    const write = (shown: string): void => {
      text.textContent = shown;
      text.setAttribute("font-size", shown.length > 2 ? "112" : "150");
    };
    this.value = Number.isNaN(to) ? 0 : to;
    if (still || Number.isNaN(to) || to >= from) return write(value);
    const started = performance.now();
    const step = (now: number): void => {
      if (this.value !== to || !text.isConnected) return; // Somebody else has been paid since.
      const t = Math.min((now - started) / 420, 1);
      write(String(Math.round(from + (to - from) * t * (2 - t))));
      if (t < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  }
}
