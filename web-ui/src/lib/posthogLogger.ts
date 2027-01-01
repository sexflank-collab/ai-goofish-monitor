import posthog from 'posthog-js'

type LogAttributes = Record<string, string | number | boolean>

// Dedicated PostHog log exporter. Only lines emitted through this module are sent to PostHog Logs;
// the app's existing console output is not forwarded. Logging must never affect the app's own work.
function emit(level: 'info' | 'warn' | 'error', message: string, attributes?: LogAttributes) {
  try {
    if (posthog.__loaded) {
      posthog.logger[level](message, attributes)
    }
  } catch {
    // Ignore logging failures.
  }
}

export const posthogLog = {
  info: (message: string, attributes?: LogAttributes) => emit('info', message, attributes),
  warn: (message: string, attributes?: LogAttributes) => emit('warn', message, attributes),
  error: (message: string, attributes?: LogAttributes) => emit('error', message, attributes),
}
