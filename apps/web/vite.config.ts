import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  build: {
    // MapLibre GL is ~850KB minified; raise threshold rather than splitting for a single-page GIS app
    chunkSizeWarningLimit: 1200,
  },
  // Pre-bundle up front so a cold `vite dev` (CI browser tests) does not reload mid-test.
  optimizeDeps: { include: ["maplibre-gl", "react-dom/client", "react-router-dom", "@tanstack/react-query"] },
  server: {
    proxy: {
      "/api": "http://localhost:8000",
      "/health": "http://localhost:8000",
    },
  },
});
