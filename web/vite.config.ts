import { fileURLToPath, URL } from "node:url"
import type { ServerResponse } from "node:http"
import tailwindcss from "@tailwindcss/vite"
import react from "@vitejs/plugin-react"
import { defineConfig, loadEnv, type Plugin, type ProxyOptions } from "vite"

const srcDir = fileURLToPath(new URL("./src", import.meta.url))
const backendDir = fileURLToPath(new URL("../backend", import.meta.url))
const API_TARGET = "http://127.0.0.1:5055"

const CONTENT_SECURITY_POLICY = [
  "default-src 'self'",
  "script-src 'self'",
  // Recharts sets inline style attributes.
  "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com",
  "font-src 'self' https://fonts.gstatic.com",
  "img-src 'self' data:",
  "connect-src 'self'",
  "object-src 'none'",
  "base-uri 'self'",
  "form-action 'self'",
].join("; ")

/** Build only. The dev server needs inline scripts for fast refresh. */
function contentSecurityPolicy(): Plugin {
  return {
    name: "care-loop-csp",
    apply: "build",
    transformIndexHtml: () => [
      {
        tag: "meta",
        attrs: { "http-equiv": "Content-Security-Policy", content: CONTENT_SECURITY_POLICY },
        injectTo: "head-prepend",
      },
    ],
  }
}

/**
 * The key is added here, in the Vite process, so the browser never holds it.
 * Anyone who can reach this server gets operator access: keep it on localhost.
 */
function careLoopProxy(apiKey: string | undefined): ProxyOptions {
  return {
    target: API_TARGET,
    changeOrigin: true,
    timeout: 25000,
    headers: apiKey ? { Authorization: `Bearer ${apiKey}` } : undefined,
    configure(proxy) {
      proxy.on("error", (_error, _req, res) => {
        if (!res || typeof res !== "object" || !("writeHead" in res)) return
        const response = res as ServerResponse
        if (response.headersSent || response.writableEnded) return
        const message = `The CareLoop API is not running. The dev proxy targets ${API_TARGET}.`
        response.writeHead(502, { "Content-Type": "application/json" })
        response.end(JSON.stringify({ error: { code: "bad_gateway", message, details: [] } }))
      })
    },
  }
}

export default defineConfig(({ mode }) => {
  const apiKey = loadEnv(mode, backendDir, "CARE_LOOP_").CARE_LOOP_API_KEY?.trim() || undefined
  return {
    plugins: [react(), tailwindcss(), contentSecurityPolicy()],
    resolve: {
      alias: {
        "@": srcDir,
      },
    },
    server: {
      proxy: {
        "/api": careLoopProxy(apiKey),
      },
    },
    preview: {
      proxy: {
        "/api": careLoopProxy(apiKey),
      },
    },
  }
})
