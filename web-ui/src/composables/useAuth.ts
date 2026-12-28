import { ref, computed } from 'vue'
import { useRouter } from 'vue-router'
import { wsService } from '@/services/websocket'

const username = ref<string | null>(null)
const isLoggedIn = ref(false)
let sessionChecked = false
let sessionCheck: Promise<boolean> | null = null

function clearLocalState() {
  username.value = null
  isLoggedIn.value = false
  localStorage.removeItem('auth_username')
  localStorage.removeItem('auth_logged_in')
  wsService.stop()
}

function setAuthenticated(user: string) {
  username.value = user
  isLoggedIn.value = true
  // 仅用于界面显示，不作为后端授权凭据；真实凭据在 HttpOnly Cookie 中。
  localStorage.setItem('auth_username', user)
  localStorage.setItem('auth_logged_in', 'true')
  wsService.start()
}

export function useAuth() {
  const router = useRouter()
  const isAuthenticated = computed(() => isLoggedIn.value)

  async function ensureSession(): Promise<boolean> {
    if (sessionChecked) return isLoggedIn.value
    if (sessionCheck) return sessionCheck

    sessionCheck = (async () => {
      try {
        const response = await fetch('/auth/session', {
          method: 'GET',
          credentials: 'same-origin',
          headers: { Accept: 'application/json' },
        })
        if (!response.ok) {
          clearLocalState()
          return false
        }
        const data = await response.json()
        setAuthenticated(data.username)
        return true
      } catch {
        clearLocalState()
        return false
      } finally {
        sessionChecked = true
        sessionCheck = null
      }
    })()
    return sessionCheck
  }

  async function login(user: string, pass: string): Promise<boolean> {
    try {
      const response = await fetch('/auth/status', {
        method: 'POST',
        credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username: user, password: pass }),
      })
      if (!response.ok) return false
      const data = await response.json()
      sessionChecked = true
      setAuthenticated(data.username)
      return true
    } catch (e) {
      console.error('Login error', e)
      return false
    }
  }

  async function logout() {
    try {
      await fetch('/auth/logout', {
        method: 'POST',
        credentials: 'same-origin',
      })
    } finally {
      sessionChecked = true
      clearLocalState()
      router.push('/login')
    }
  }

  return { username, isAuthenticated, login, logout, ensureSession }
}
