import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { defineConfig, type Plugin } from 'vite'

const root = dirname(fileURLToPath(import.meta.url))

function cleanRoutesPlugin(): Plugin {
  const rewrites: Record<string, string> = {
    '/patient': '/patient/index.html',
    '/patient/': '/patient/index.html',
    '/pharmacy': '/pharmacy/index.html',
    '/pharmacy/': '/pharmacy/index.html',
    '/screens': '/screens/index.html',
    '/screens/': '/screens/index.html',
  }
  const applyRewrite = (middlewares: { use: (fn: (req: { url?: string }, res: unknown, next: () => void) => void) => void }) => {
    middlewares.use((req, _res, next) => {
      if (req.url) {
        const [pathname, search] = req.url.split('?')
        const target = rewrites[pathname]
        if (target) {
          req.url = search ? `${target}?${search}` : target
        }
      }
      next()
    })
  }
  return {
    name: 'clean-routes',
    configureServer(server) {
      applyRewrite(server.middlewares)
    },
    configurePreviewServer(server) {
      applyRewrite(server.middlewares)
    },
  }
}

export default defineConfig({
  plugins: [cleanRoutesPlugin(), react(), tailwindcss()],
  server: {
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
    },
  },
  build: {
    rollupOptions: {
      input: {
        main: resolve(root, 'index.html'),
        patient: resolve(root, 'patient/index.html'),
        pharmacy: resolve(root, 'pharmacy/index.html'),
        screens: resolve(root, 'screens/index.html'),
        "alerts": resolve(root, 'pages/alerts/index.html'),
        "alerts-2": resolve(root, 'pages/alerts-2/index.html'),
        "area-map": resolve(root, 'pages/area-map/index.html'),
        "best-pharmacy": resolve(root, 'pages/best-pharmacy/index.html'),
        "data-sync": resolve(root, 'pages/data-sync/index.html'),
        "emergency": resolve(root, 'pages/emergency/index.html'),
        "forecast": resolve(root, 'pages/forecast/index.html'),
        "home": resolve(root, 'pages/home/index.html'),
        "inventory": resolve(root, 'pages/inventory/index.html'),
        "location": resolve(root, 'pages/location/index.html'),
        "login": resolve(root, 'pages/login/index.html'),
        "medifind": resolve(root, 'pages/medifind/index.html'),
        "medifind-pharmacy": resolve(root, 'pages/medifind-pharmacy/index.html'),
        "onboarding": resolve(root, 'pages/onboarding/index.html'),
        "overview": resolve(root, 'pages/overview/index.html'),
        "pharmacy-detail": resolve(root, 'pages/pharmacy-detail/index.html'),
        "prescription": resolve(root, 'pages/prescription/index.html'),
        "profile": resolve(root, 'pages/profile/index.html'),
        "reorder": resolve(root, 'pages/reorder/index.html'),
        "reservations": resolve(root, 'pages/reservations/index.html'),
        "reservations-2": resolve(root, 'pages/reservations-2/index.html'),
        "reserve": resolve(root, 'pages/reserve/index.html'),
        "results": resolve(root, 'pages/results/index.html'),
        "settings": resolve(root, 'pages/settings/index.html'),
        "substitutes": resolve(root, 'pages/substitutes/index.html'),
        "surplus-requests": resolve(root, 'pages/surplus-requests/index.html'),
        "unmet-demand": resolve(root, 'pages/unmet-demand/index.html'),
      },
    },
  },
})
