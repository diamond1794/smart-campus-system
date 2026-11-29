import { createContext, useContext, useMemo, useState } from 'react'
import { authApi } from './authApi.js'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [session, setSession] = useState(null)

  const value = useMemo(() => ({
    session,
    async signIn(identifier, password) {
      const result = await authApi.login({ identifier, password })
      const next = { token: result.access_token, user: result.user }
      setSession(next)
      return next.user
    },
    async signOut() {
      const token = session?.token
      try {
        if (token) await authApi.logout(token)
      } finally {
        setSession(null)
      }
    },
  }), [session])

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const value = useContext(AuthContext)
  if (!value) throw new Error('useAuth must be used inside AuthProvider')
  return value
}
