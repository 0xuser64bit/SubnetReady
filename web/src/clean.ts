/** Let only a drawing through.

The note comes from a worker that may be running a stranger's till, and that till can send the
page whatever it likes. So the drawing is taken apart and only known shapes are put back. */

const SHAPES = new Set(
  "svg g defs path rect text textPath use pattern mask clipPath linearGradient stop style".split(" "),
);
const PORTRAIT = /^\/crew\/[a-z-]+\.svg#[a-z]+$/;

function allowed(name: string, value: string): boolean {
  if (name.startsWith("on") || name === "style") return false;
  if (name === "href" || name.endsWith(":href")) return /^#[\w-]+$/.test(value) || PORTRAIT.test(value);
  return !/url\((?!#[\w-]+\))/i.test(value);
}

export function cleanDrawing(text: string): SVGSVGElement {
  const parsed = new DOMParser().parseFromString(text, "image/svg+xml").documentElement;
  if (parsed.localName !== "svg") throw new Error("The press did not return a drawing.");
  for (const node of [parsed, ...parsed.querySelectorAll("*")]) {
    const bad = !SHAPES.has(node.localName) || node.namespaceURI !== "http://www.w3.org/2000/svg";
    if (bad || (node.localName === "style" && /[@\\]|url/i.test(node.textContent ?? ""))) {
      node.remove();
      continue;
    }
    for (const { name, value } of [...node.attributes]) {
      if (!allowed(name, value)) node.removeAttribute(name);
    }
  }
  return document.importNode(parsed, true) as unknown as SVGSVGElement;
}
