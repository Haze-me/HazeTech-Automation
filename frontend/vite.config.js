import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  // strictPort: the backend only trusts this address, so never move to another port silently.
  server: { port: 5173, strictPort: true },
  preview: { port: 5173, strictPort: true },
  build: {
    rolldownOptions: {
      output: {
        // Charts are large and only two pages need them.
        codeSplitting: { groups: [{ name: "charts", test: /node_modules[\\/](recharts|d3-)/ }] },
      },
    },
  },
  test: { environment: "jsdom", restoreMocks: true },
});
