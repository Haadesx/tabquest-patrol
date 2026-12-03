import { vi } from 'vitest'

export interface AppApiClient {
  get: (path: string) => Promise<unknown>
  post: (path: string, body?: unknown) => Promise<unknown>
  del: (path: string) => Promise<unknown>
}

export const mockApi = {
  get: vi.fn<AppApiClient['get']>(),
  post: vi.fn<AppApiClient['post']>(),
  del: vi.fn<AppApiClient['del']>(),
}

export function useAppApi(): AppApiClient {
  return mockApi
}
