/**
 * Bridge between the service-worker registration (src/main.tsx, production builds only) and the
 * PwaUpdateNotice banner. Registration type is "prompt": an update is applied only when the user
 * accepts it, so a form being filled is never wiped by an automatic reload.
 */
type Updater = (reloadPage?: boolean) => Promise<void>;

let updater: Updater | null = null;
let needRefresh = false;
const listeners = new Set<() => void>();

function notify(): void {
  for (const listener of listeners) listener();
}

export function registerPwaUpdater(update: Updater): void {
  updater = update;
}

export function signalPwaNeedRefresh(): void {
  needRefresh = true;
  notify();
}

export function subscribePwaNeedRefresh(listener: () => void): () => void {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

export function getPwaNeedRefresh(): boolean {
  return needRefresh;
}

export function dismissPwaUpdate(): void {
  needRefresh = false;
  notify();
}

export async function applyPwaUpdate(): Promise<void> {
  await updater?.(true);
}
