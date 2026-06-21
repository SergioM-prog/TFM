import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// https://vitejs.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    host: true, // accesible desde la red / contenedor en desarrollo
    port: 5173,
  },
  preview: {
    host: true,
    port: 8080,
  },
});
