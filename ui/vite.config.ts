import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// The dashboard host provides these modules through its import map, so none is bundled.
export const HOST_MODULES = [
  'react',
  'react-dom',
  'react/jsx-runtime',
  'lucide-react',
  /^@kirocrew\/app-sdk/,
]

export default defineConfig({
  plugins: [react()],
  define: { 'process.env.NODE_ENV': JSON.stringify('production') },
  build: {
    lib: {
      entry: 'src/index.ts',
      formats: ['es'],
      fileName: () => 'index.mjs',
    },
    outDir: 'dist',
    emptyOutDir: true,
    minify: false,
    sourcemap: false,
    rollupOptions: { external: HOST_MODULES },
  },
})
