import { defineConfig } from "vite";

export default defineConfig({
  server: {
    port: 5173,
    // Alles unter /api geht an das FastAPI-Backend, "/api" wird dabei abgeschnitten:
    // /api/slides  ->  http://localhost:8000/slides
    proxy: {
      "/api": {
        target: "http://localhost:8000",
        rewrite: (path) => path.replace(/^\/api/, ""),
      },
    },
  },
});
