import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  envDir: "..",
  plugins: [react()],
  server: {
    host: "0.0.0.0",
    port: 5173,
    strictPort: true,
    allowedHosts: ["081v1l3h-5173.inc1.devtunnels.ms"],
    proxy: {
      "/api": {
        target: process.env.CRM_DEV_API_TARGET || "http://127.0.0.1:5002",
        changeOrigin: true
      }
    }
  },
  build: {
    chunkSizeWarningLimit: 1000
  }
});
