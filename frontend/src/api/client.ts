import axios from 'axios'

export const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL as string | undefined) || '/api'

const client = axios.create({
  baseURL: API_BASE_URL,
  timeout: 35_000,
  headers: { 'Content-Type': 'application/json' },
})

export function extractApiError(err: unknown, fallback: string): string {
  if (axios.isAxiosError(err)) {
    const detail = err.response?.data?.detail
    if (typeof detail === 'string' && detail.trim()) {
      return detail
    }
    if (err.message) {
      return err.message
    }
  }
  return err instanceof Error ? err.message : fallback
}

export default client
