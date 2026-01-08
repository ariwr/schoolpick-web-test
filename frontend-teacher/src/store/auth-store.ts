import { create } from 'zustand'
import { apiClient } from '@/lib/api-client'

interface User {
    id: number
    email: string
    name: string
    phone?: string
    user_type: string
    school_info?: {
        standard_code: string
        name: string
        address: string
        schul_knd_code: string
        atpt_ofcdc_sc_code?: string // Added missing field
    }
    has_school_config: boolean
}

interface AuthState {
    user: User | null
    isAuthenticated: boolean
    isLoading: boolean
    login: (token: string, user: User) => void
    logout: () => void
    fetchUser: () => Promise<User | null>
}

export const useAuthStore = create<AuthState>((set) => ({
    user: null,
    isAuthenticated: false,
    isLoading: true,

    login: (token, user) => {
        localStorage.setItem('token', token)
        localStorage.setItem('userInfo', JSON.stringify(user))
        set({ isAuthenticated: true, user })
    },

    logout: () => {
        localStorage.removeItem('token')
        localStorage.removeItem('userInfo')
        set({ isAuthenticated: false, user: null })
    },

    fetchUser: async () => {
        set({ isLoading: true })
        try {
            // Check local storage first for immediate display
            const storedUser = localStorage.getItem('userInfo')
            const token = localStorage.getItem('token')

            if (storedUser && token) {
                set({ user: JSON.parse(storedUser), isAuthenticated: true })
            }

            // Then fetch fresh data from API
            if (token) {
                const userData = await apiClient.get<User>('/api/users/me')
                set({ user: userData, isAuthenticated: true })
                // Update local storage
                localStorage.setItem('userInfo', JSON.stringify(userData))
                return userData
            } else {
                set({ user: null, isAuthenticated: false })
                return null
            }
        } catch (error) {
            console.error("Failed to fetch user:", error)
            // If 401, maybe logout? For now just keep local state or reset if critical.
            // set({ user: null, isAuthenticated: false }) 
            return null
        } finally {
            set({ isLoading: false })
        }
    }
}))
