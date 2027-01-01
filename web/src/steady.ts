/** Downloads that survive a bad connection. */

type Get = typeof fetch;

export interface Patience {
  /** How long to wait before each new try. */
  waits: number[];
  /** A connection that says nothing for this long is given up, and tried again. */
  silence: number;
}

const PATIENCE: Patience = { waits: [400, 1200, 3000], silence: 15_000 };

const wait = (ms: number): Promise<void> => new Promise((done) => setTimeout(done, ms));

/** Fetch a file whole, so that a connection cut halfway is noticed here and not by the reader. */
async function whole(get: Get, request: Parameters<Get>, silence: number): Promise<Response> {
  const stop = new AbortController();
  let timer: ReturnType<typeof setTimeout> | undefined;
  const heard = (): void => {
    clearTimeout(timer);
    timer = setTimeout(() => stop.abort(new Error("The connection went silent")), silence);
  };
  try {
    heard();
    const response = await get(request[0], { ...request[1], signal: stop.signal });
    if (response.status >= 500) throw new Error(`HTTP ${response.status}`);
    if (!response.ok || response.body === null) return response;
    const parts: BlobPart[] = [];
    const reader = response.body.getReader();
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      heard();
      parts.push(value as BlobPart);
    }
    const type = response.headers.get("content-type") ?? "";
    return new Response(new Blob(parts), { headers: { "content-type": type } });
  } finally {
    clearTimeout(timer);
  }
}

/** Return a `fetch` that tries again when the connection is cut, goes silent, or the host fails. */
export function steady(get: Get, { waits, silence }: Patience = PATIENCE): Get {
  return async (...request) => {
    for (const pause of waits) {
      try {
        return await whole(get, request, silence);
      } catch {
        await wait(pause);
      }
    }
    return whole(get, request, silence);
  };
}
