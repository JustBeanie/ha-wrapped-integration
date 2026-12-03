import { defineConfig } from "vite";

// One self-contained ES module, written straight into the integration so HACS ships it.
export default defineConfig({
  build: {
    outDir: "../custom_components/ha_wrapped/frontend",
    emptyOutDir: true,
    target: "es2022",
    minify: true,
    sourcemap: false,
    lib: {
      entry: "src/index.ts",
      formats: ["es"],
      fileName: () => "ha-wrapped.js",
    },
  },
});
