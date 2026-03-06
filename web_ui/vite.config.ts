// @ts-nocheck
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";


const apiTarget = (process.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8088").trim();
const guiHost = (process.env.VITE_GUI_HOST ?? "127.0.0.1").trim();
const guiPortRaw = (process.env.VITE_GUI_PORT ?? "5173").trim();
const guiPort = Number.parseInt(guiPortRaw, 10);

if (!Number.isInteger(guiPort) || guiPort < 1 || guiPort > 65535) {
  throw new Error(`Invalid VITE_GUI_PORT value '${guiPortRaw}'`);
}

const proxyPaths = [
  "/health",
  "/config",
  "/vector_store",
  "/vector_store/reset",
  "/ingest",
  "/ingest_csv",
  "/predict",
  "/rubric"
];

const proxy: Record<string, string> = {};
for (const path of proxyPaths) {
  proxy[path] = apiTarget;
}

export default defineConfig({
  plugins: [react()],
  server: {
    host: guiHost,
    port: guiPort,
    strictPort: true,
    proxy
  }
});
