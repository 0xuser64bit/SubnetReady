/** A till inside a link. It travels after the #, a part that browsers never send to a server. */

const START = "#dare=";
const LONGEST_LINK = 12_000; // Chat programs cut off links that are much longer than this.
const LONGEST_TILL = 200_000;

export interface Dare {
  name: string;
  text: string;
}

async function through(bytes: Uint8Array<ArrayBuffer>, by: GenericTransformStream, most: number): Promise<Uint8Array> {
  const reader = new Blob([bytes]).stream().pipeThrough(by).getReader() as ReadableStreamDefaultReader<Uint8Array>;
  const parts: Uint8Array[] = [];
  let size = 0;
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    size += value.length;
    if (size > most) {
      await reader.cancel();
      throw new Error("too long"); // A short link can unpack into gigabytes.
    }
    parts.push(value);
  }
  const all = new Uint8Array(size);
  let at = 0;
  for (const part of parts) {
    all.set(part, at);
    at += part.length;
  }
  return all;
}

/** Return the part of a link that carries this till, or null when it is too long for one. */
export async function packDare({ name, text }: Dare): Promise<string | null> {
  const bytes = new TextEncoder().encode(JSON.stringify([name, text]));
  if (bytes.length > LONGEST_TILL) return null;
  const packed = await through(bytes, new CompressionStream("deflate-raw"), LONGEST_TILL);
  const letters = btoa(Array.from(packed, (byte) => String.fromCharCode(byte)).join(""));
  const hash = START + letters.replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  return hash.length > LONGEST_LINK ? null : hash;
}

export const isDare = (hash: string): boolean => hash.startsWith(START);

/** Read a till out of a link, or return null when the link is damaged. */
export async function unpackDare(hash: string): Promise<Dare | null> {
  if (!isDare(hash) || hash.length > 2 * LONGEST_LINK) return null;
  try {
    const letters = atob(hash.slice(START.length).replace(/-/g, "+").replace(/_/g, "/"));
    const packed = Uint8Array.from(letters, (letter) => letter.charCodeAt(0));
    const bytes = await through(packed, new DecompressionStream("deflate-raw"), LONGEST_TILL);
    const read: unknown = JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(bytes));
    if (!Array.isArray(read) || read.length !== 2) return null;
    const [name, text] = read as unknown[];
    if (typeof name !== "string" || typeof text !== "string") return null;
    return { name: /^[A-Za-z_]\w{0,40}\.py$/.test(name) ? name : "task.py", text };
  } catch {
    return null;
  }
}
