import type {
  CheckResult,
  EngineRequest,
  EngineResponse,
  Explanation,
  MigrateResult,
} from "./types";

type Pending = { resolve: (value: unknown) => void; reject: (error: Error) => void };

/** Promise-based access to the Python engine in its worker. */
export class Engine {
  private readonly worker = new Worker(new URL("./engine.worker.ts", import.meta.url), {
    type: "module",
  });
  private readonly pending = new Map<number, Pending>();
  private next = 0;
  private failure: Error | null = null;
  readonly ready: Promise<void>;

  /** True when Python never started, so no later call can succeed. */
  get unavailable(): boolean {
    return this.failure !== null;
  }

  constructor() {
    this.ready = new Promise((resolve, reject) => {
      // A dead worker answers nothing, so everything that waits for it has to be told.
      const fail = (reason: string): void => {
        this.failure ??= new Error(reason);
        reject(this.failure);
        for (const waiting of this.pending.values()) waiting.reject(this.failure);
        this.pending.clear();
      };
      this.worker.addEventListener("message", (event: MessageEvent<EngineResponse>) => {
        const message = event.data;
        if (message.type === "ready") return resolve();
        if (message.type === "failed") return fail(message.error);
        const waiting = this.pending.get(message.id);
        this.pending.delete(message.id);
        if (message.type === "result") waiting?.resolve(message.value);
        else waiting?.reject(new Error(message.error));
      });
      this.worker.addEventListener("error", (event) =>
        fail(event.message || "The engine script did not load."),
      );
    });
  }

  private call<T>(kind: EngineRequest["kind"], text: string, name = ""): Promise<T> {
    if (this.failure !== null) return Promise.reject(this.failure);
    const id = (this.next += 1);
    return new Promise<T>((resolve, reject) => {
      this.pending.set(id, { resolve: resolve as Pending["resolve"], reject });
      this.worker.postMessage({ id, kind, text, name } satisfies EngineRequest);
    });
  }

  check = (text: string, name: string) => this.call<CheckResult>("check", text, name);
  migrate = (text: string, name: string) => this.call<MigrateResult>("migrate", text, name);
  explain = (symbol: string) => this.call<Explanation>("explain", symbol);
}
