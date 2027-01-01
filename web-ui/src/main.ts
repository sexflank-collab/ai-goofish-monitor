import { createApp } from 'vue'
import App from './App.vue'
import router from './router'
import { i18n } from './i18n'
import posthog from 'posthog-js'
import './assets/main.css'

const app = createApp(App)

// Leave missing tokens unset and leave the client uninitialized rather than passing an empty or placeholder key.
const posthogToken = import.meta.env.VITE_POSTHOG_PROJECT_TOKEN?.trim()

if (posthogToken) {
  posthog.init(posthogToken, {
    api_host: import.meta.env.VITE_POSTHOG_HOST || 'https://us.i.posthog.com',
    defaults: '2026-08-30',
    logs: {
      serviceName: 'ai-goofish-monitor-web',
      environment: import.meta.env.MODE,
    },
  })

  // Vue catches errors thrown in components, so they never reach window.onerror. Forward them to PostHog.
  app.config.errorHandler = (error, _instance, info) => {
    posthog.captureException(error, { vue_info: info })
    console.error(error)
  }
} else if (import.meta.env.DEV) {
  console.error(
    'VITE_POSTHOG_PROJECT_TOKEN variable required by PostHog is missing or un-configured, this causes events to be silently missed. This error stops appearing once VITE_POSTHOG_PROJECT_TOKEN is configured',
  )
}

app.use(router)
app.use(i18n)

app.mount('#app')

// Register the PWA shell. API requests are deliberately never cached.
if ('serviceWorker' in navigator && import.meta.env.PROD) {
  window.addEventListener('load', () => {
    navigator.serviceWorker.register('/sw.js').catch((error) => {
      console.error('PWA service worker registration failed:', error)
    })
  })
}
