import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react()],
  // Relative, so the same build works under any path.
  base: "./",
  build: { target: "es2022" },
});
