import { defineConfig } from "vite";

// Modules that load on first use: the share and video dialogs and the card editor.
const LAZY = /\/src\/(share|share-dialog|video|video-dialog|card-editor)\.ts$/;

// ES modules written straight into the integration so HACS ships them. ha-wrapped.js is a
// tiny entry that Home Assistant loads with a ?v=<hash> query; everything it needs up front
// sits in a content-hashed core chunk, and the lazy chunks import that core chunk, never the
// entry, so the query-busted entry is never evaluated twice. Chunk imports are relative, so
// they resolve against the bundle's own URL under the integration's static path.
export default defineConfig({
  build: {
    outDir: "../custom_components/ha_wrapped/frontend",
    emptyOutDir: true,
    target: "es2022",
    minify: true,
    sourcemap: false,
    modulePreload: false,
    lib: {
      entry: "src/index.ts",
      formats: ["es"],
      fileName: () => "ha-wrapped.js",
    },
    rolldownOptions: {
      output: {
        chunkFileNames: "[name]-[hash].js",
        codeSplitting: {
          groups: [{ name: "core", test: (id: string) => !LAZY.test(id) }],
        },
      },
    },
  },
});
