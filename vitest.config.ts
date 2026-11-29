import { defineConfig } from "vitest/config";
import path from "node:path";

export default defineConfig({
  resolve: {
    alias: {
      "@": path.resolve(__dirname),
      "server-only": path.resolve(__dirname, "tests/stubs/server-only.ts"),
    },
  },
  test: {
    include: ["tests/**/*.test.ts"],
    // Les tests de parité visent les données legacy figées, même si un snapshot Notion réel est présent en local.
    env: { RF_DATA_PATH: "data/riders.json", RF_COMPETITIONS_PATH: "data/competitions.json" },
  },
});
