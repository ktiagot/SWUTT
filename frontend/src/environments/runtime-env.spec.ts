import { runtimeValue } from './runtime-env';

describe('runtimeValue', () => {
  const g = globalThis as { __env?: Record<string, unknown> };
  let saved: Record<string, unknown> | undefined;

  beforeEach(() => {
    saved = g.__env;
  });
  afterEach(() => {
    g.__env = saved;
  });

  it('uses the runtime value when set', () => {
    g.__env = { socketUrl: ' https://api.example.org ' };
    expect(runtimeValue('socketUrl', 'http://localhost:3001')).toBe('https://api.example.org');
  });

  it('falls back when missing, empty or not a string', () => {
    g.__env = { socketUrl: '', contactEmail: 42 };
    expect(runtimeValue('socketUrl', 'fallback')).toBe('fallback');
    expect(runtimeValue('contactEmail', '')).toBe('');
    g.__env = undefined;
    expect(runtimeValue('cardIdentifierUrl', 'x')).toBe('x');
  });
});
