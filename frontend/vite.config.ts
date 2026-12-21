import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  // Avisos de licencia de las dependencias empaquetadas (MIT y BSD exigen conservarlos), en la raíz y sin carpeta con punto
  build: { license: { fileName: "third-party-licenses.md" } },
  server: {
    host: "localhost",
    port: 5173,
    strictPort: true,
    // El navegador solo habla con este origen: la API llega por el proxy
    // Como objeto: la forma abreviada activa changeOrigin y Django recibiría otro Host
    // /ws/ lleva el canal en tiempo real, con barra para no capturar rutas como /wsx: con changeOrigin en false conserva Origin y Host
    proxy: {
      "/api": { target: "http://localhost:8000", changeOrigin: false },
      "/ws/": { target: "ws://localhost:8001", ws: true, changeOrigin: false },
    },
  },
  test: {
    environment: "node",
    include: ["src/**/*.test.ts"],
    // La caché en disco congela el listado de un import.meta.glob y da resultados falsos si la carpeta cambia
    fsModuleCache: false,
    // Vitest vacía los CSS importados; los tests que leen una hoja como texto la piden con ?raw
    css: { include: [/\.css\?raw$/] },
  },
});
