import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  // During development, pass API calls on to Flask
  server: { proxy: { "/api": "http://127.0.0.1:5001" } },
});
