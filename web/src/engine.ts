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
  readonly ready: Promise<void>;

  constructor() {
    this.ready = new Promise((resolve, reject) => {
      this.worker.addEventListener("message", (event: MessageEvent<EngineResponse>) => {
        const message = event.data;
        if (message.type === "ready") return resolve();
        if (message.type === "failed") return reject(new Error(message.error));
        const waiting = this.pending.get(message.id);
        this.pending.delete(message.id);
        if (message.type === "result") waiting?.resolve(message.value);
        else waiting?.reject(new Error(message.error));
      });
      this.worker.addEventListener("error", (event) => reject(new Error(event.message)));
    });
  }

  private call<T>(kind: EngineRequest["kind"], text: string, name = ""): Promise<T> {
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
