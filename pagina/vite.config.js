import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react()],
  build: {
    outDir: "../f1roleplay/estatico",
    emptyOutDir: true,
    assetsDir: "",
    // O compilado vai para o git: nomes fixos evitam arquivos novos a cada mudança.
    rolldownOptions: {
      output: { entryFileNames: "pagina.js", chunkFileNames: "[name].js", assetFileNames: "[name][extname]" },
    },
  },
  // O servidor do Python recusa outros endereços, então o proxy se apresenta como ele.
  server: { proxy: { "/api": { target: "http://127.0.0.1:8025", changeOrigin: true } } },
});
