/**
 * Minimal leveled logger. LOG_LEVEL = debug | info | warn | error (default: info).
 * Lines are prefixed with an ISO timestamp and the level, so they stay readable
 * in `docker logs` and can be filtered by level.
 */
type Level = 'debug' | 'info' | 'warn' | 'error';

const ORDER: Record<Level, number> = { debug: 10, info: 20, warn: 30, error: 40 };

function threshold(): number {
  const configured = (process.env.LOG_LEVEL || 'info').toLowerCase() as Level;
  return ORDER[configured] ?? ORDER.info;
}

function emit(level: Level, message: string, args: unknown[]): void {
  if (ORDER[level] < threshold()) {
    return;
  }
  const line = `${new Date().toISOString()} ${level.toUpperCase()} ${message}`;
  const sink = level === 'error' ? console.error : level === 'warn' ? console.warn : console.log;
  sink(line, ...args);
}

export const logger = {
  debug: (message: string, ...args: unknown[]) => emit('debug', message, args),
  info: (message: string, ...args: unknown[]) => emit('info', message, args),
  warn: (message: string, ...args: unknown[]) => emit('warn', message, args),
  error: (message: string, ...args: unknown[]) => emit('error', message, args),
};
