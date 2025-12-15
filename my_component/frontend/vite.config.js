import {defineConfig} from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
    plugins: [react()],
    base: './',  // Chemins relatifs pour Streamlit
    server: {
        port: 3001,
    },
    build: {
        outDir: 'build',
        assetsDir: 'static',
    },
})

