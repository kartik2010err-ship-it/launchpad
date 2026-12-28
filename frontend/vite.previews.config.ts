// Builds only the design-direction previews, as a self-contained static site
// with relative paths, so it can be opened from anywhere without the app.
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  base: "./",
  build: {
    outDir: "dist-previews",
    emptyOutDir: true,
    rollupOptions: { input: "design-previews.html" },
  },
});
