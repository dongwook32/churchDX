import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwind from "@tailwindcss/vite";
export default defineConfig({
  envDir: "../..",
  plugins: [react(), tailwind()],
  server: {
    port: 5173,
    proxy: {
      "/api": "http://127.0.0.1:8100",
      "/health": "http://127.0.0.1:8100",
    },
  },
});
