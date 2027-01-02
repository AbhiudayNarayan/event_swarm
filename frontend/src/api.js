import axios from 'axios'

export const API = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000'
export const api = axios.create({ baseURL: API })

const TOKEN_KEY = 'el_swarm_token'
export const SIGNED_OUT = 'el-swarm-signed-out'

export const getToken = () => sessionStorage.getItem(TOKEN_KEY) || ''
export const saveToken = (token) => sessionStorage.setItem(TOKEN_KEY, token)
export const signOut = () => {
  sessionStorage.removeItem(TOKEN_KEY)
  window.dispatchEvent(new Event(SIGNED_OUT))
}

api.interceptors.request.use((config) => {
  const token = getToken()
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) signOut()
    return Promise.reject(error)
  }
)

/** The server's own explanation when there is one. */
export function errorText(error, fallback = 'Something went wrong.') {
  const body = error?.response?.data
  const detail = body?.detail?.message || body?.detail || body?.error
  if (typeof detail === 'string' && detail) return detail
  return error?.response ? fallback : 'The server did not answer. Is the backend running?'
}
