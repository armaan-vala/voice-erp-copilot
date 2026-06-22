import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Dev server on :5173. It talks to the FastAPI backend (:8000) directly over
// WebSocket. The backend URL is set in src/config.js.
export default defineConfig({
  plugins: [react()],
  server: { port: 5173, host: true },
})
