// Ambient type shims for backend-only imports (Node side, not bundled by Vite)

interface ImportMetaEnv {
  readonly VITE_PVSE_API?: string;
  readonly VITE_PVSE_API_KEY?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}

declare module '*.sql?raw' {
  const content: string;
  export default content;
}

declare module 'better-sqlite3' {
  export interface Database {
    prepare(sql: string): Statement;
    exec(sql: string): void;
    transaction<F extends (...args: any[]) => any>(fn: F): F;
    close(): void;
  }
  export interface Statement {
    run(...params: any[]): unknown;
    get(...params: any[]): unknown;
    all(...params: any[]): unknown[];
  }
  export function Database(path: string): Database;
}
