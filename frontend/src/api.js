import axios from 'axios'

const configuredApiUrl = import.meta.env.VITE_API_URL?.trim()

const api = axios.create({
  baseURL: configuredApiUrl
    ? configuredApiUrl.replace(/\/+$/, '')
    : 'https://nexusai-fpe8.onrender.com/api/v1',
  timeout: 45000
})

api.interceptors.request.use(config => {
  const token = localStorage.getItem('nexus_token')

  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }

  return config
})

export default api
