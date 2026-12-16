/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** API 基础路径，开发默认 /api/v1（由 Vite 代理转发到 FastAPI） */
  readonly VITE_API_BASE_URL?: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
