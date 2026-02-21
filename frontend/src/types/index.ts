export type { User, RegisterData } from '@/stores/authStore'

export interface ApiError {
  detail: string | { msg: string; type: string }[]
  status?: number
}

export interface PaginatedResponse<T> {
  data: T[]
  meta: {
    total: number
    page: number
    limit: number
    cursor?: string
  }
}
