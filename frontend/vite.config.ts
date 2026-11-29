import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  build: {
    rollupOptions: { input: { landing: "index.html", workspace: "workspace/index.html" } },
  },
  server: {
    port: 5173,
    // Browser audit profiles contain locked files on Windows and are never app source.
    watch: { ignored: ["**/.taste-skill/**", "**/artifacts/**"] },
  },
});
