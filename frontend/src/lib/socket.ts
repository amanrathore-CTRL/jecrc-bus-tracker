import { io, Socket } from 'socket.io-client'
import { getStoredToken } from './api'

const SOCKET_URL = (import.meta.env.VITE_SOCKET_URL || import.meta.env.VITE_API_BASE_URL || 'http://localhost:5000').replace(/\/$/, '')

let socketInstance: Socket | null = null

export function connectSocket(): Socket | null {
  const token = getStoredToken()
  if (!token) return null

  if (socketInstance) {
    if (socketInstance.connected) return socketInstance
    socketInstance.auth = { token }
    socketInstance.connect()
    return socketInstance
  }

  socketInstance = io(SOCKET_URL, {
    auth: { token },
    transports: ['websocket', 'polling'],
    reconnection: true,
    reconnectionAttempts: Infinity,
    reconnectionDelay: 1500,
    reconnectionDelayMax: 8000,
    timeout: 20000,
  })

  return socketInstance
}

export function getSocket(): Socket | null {
  return socketInstance
}

export function disconnectSocket() {
  if (socketInstance) {
    socketInstance.disconnect()
    socketInstance = null
  }
}
