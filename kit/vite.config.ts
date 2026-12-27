import { fileURLToPath } from "node:url"
import tailwindcss from "@tailwindcss/vite"
import react from "@vitejs/plugin-react"
import { defineConfig } from "vitest/config"

// One script and one stylesheet, fonts and all, so the kit can be mounted anywhere: Streamlit today, a plain page tomorrow.
export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: { alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) } },
  define: { "process.env.NODE_ENV": JSON.stringify("production") },
  build: {
    outDir: "../engine/bi_dist",
    emptyOutDir: true,
    assetsInlineLimit: 1_000_000,
    cssCodeSplit: false,
    lib: { entry: "src/mount.tsx", name: "BiKit", formats: ["iife"], fileName: () => "kit.js", cssFileName: "kit" },
  },
  test: { environment: "node" },
})
