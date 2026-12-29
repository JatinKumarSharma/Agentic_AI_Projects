/**
 * PVSE Studio desktop shell configuration.
 * Single source for the shell's identity, window defaults, shortcuts,
 * security policy, deep-link scheme and update channel.
 */

export const SHELL = {
  appId: 'com.pvse.studio',
  productName: 'PVSE Studio',
  protocol: 'pvse',
  updateChannel: 'installer',
} as const;

export const WINDOW_CONFIG = {
  defaultWidth: 1400,
  defaultHeight: 900,
  minWidth: 1000,
  minHeight: 700,
  backgroundColor: '#F6F1E7',
  stateFile: 'window-state.json',
} as const;

export const SHORTCUTS = {
  openAudio: 'CmdOrCtrl+O',
  quit: 'Ctrl+Q',
  zoomReset: 'CmdOrCtrl+0',
  fullscreen: process.platform === 'darwin' ? 'Ctrl+Cmd+F' : 'F11',
} as const;

export const ALLOWED_PERMISSIONS: ReadonlySet<string> = new Set([
  'clipboard-sanitized-write',
  'fullscreen',
]);

export function contentSecurityPolicy(dev: boolean): string | null {
  if (dev) return null;
  return [
    "default-src 'self'",
    "script-src 'self'",
    "style-src 'self' 'unsafe-inline'",
    "img-src 'self' data: blob: http://127.0.0.1:* http://localhost:*",
    "media-src 'self' data: blob: http://127.0.0.1:* http://localhost:*",
    "font-src 'self' data:",
    "connect-src 'self' http://127.0.0.1:* http://localhost:* ws://127.0.0.1:* ws://localhost:*",
    "worker-src 'self' blob:",
    "frame-src 'none'",
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
  ].join('; ');
}

export function parseDeepLink(argv: readonly string[]): string | null {
  const hit = argv.find((arg) => new RegExp(`^${SHELL.protocol}://`, 'i').test(arg));
  return hit ?? null;
}
