/** Values written to window.__env by assets/env.js (see docker/40-runtime-env.sh). */
export interface RuntimeEnv {
  socketUrl?: string;
  cardIdentifierUrl?: string;
  contactEmail?: string;
  discordUrl?: string;
}

/** A runtime value, or the fallback when it is missing/empty. */
export function runtimeValue(key: keyof RuntimeEnv, fallback: string): string {
  const env: RuntimeEnv = (globalThis as { __env?: RuntimeEnv }).__env ?? {};
  const value = env[key];
  return typeof value === 'string' && value.trim() !== '' ? value.trim() : fallback;
}
