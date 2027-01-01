/** Small helpers shared by every part of the page. */

export function el<T extends Element = HTMLElement>(id: string): T {
  const node = document.getElementById(id);
  if (node === null) throw new Error(`Missing element #${id}`);
  return node as unknown as T;
}

export function errorText(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}

/** True when nothing should move: the visitor asked for that, or is looking at another tab. */
export function prefersStillness(): boolean {
  return document.hidden || window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

let toastTimer: number | undefined;

export function showToast(message: string): void {
  const toast = el("toast");
  toast.textContent = message;
  toast.classList.add("is-visible");
  window.clearTimeout(toastTimer);
  toastTimer = window.setTimeout(() => toast.classList.remove("is-visible"), 2600);
}

async function copyText(text: string): Promise<boolean> {
  if (navigator.clipboard && window.isSecureContext) {
    try {
      await navigator.clipboard.writeText(text);
      return true;
    } catch {
      // Fall through to the older way.
    }
  }
  const helper = document.createElement("textarea");
  helper.value = text;
  helper.setAttribute("readonly", "");
  helper.style.cssText = "position:fixed;opacity:0";
  document.body.append(helper);
  helper.select();
  const ok = document.execCommand("copy");
  helper.remove();
  return ok;
}

const copyTimers = new WeakMap<HTMLButtonElement, number>();

/** Copy text, and say so on the button that was pressed. */
export async function copyFrom(button: HTMLButtonElement, text: string): Promise<void> {
  if (!(await copyText(text))) {
    showToast("The browser refused to copy. Select the text and copy it by hand.");
    return;
  }
  const label = button.dataset.label ?? button.textContent?.trim() ?? "Copy";
  button.dataset.label = label;
  button.textContent = "Copied";
  window.clearTimeout(copyTimers.get(button));
  copyTimers.set(
    button,
    window.setTimeout(() => (button.textContent = label), 1600),
  );
}

export function download(name: string, text: string, type: string): void {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([text], { type }));
  link.download = name;
  link.click();
  window.setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}
