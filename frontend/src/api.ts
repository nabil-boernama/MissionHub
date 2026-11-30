import type {
  Mission,
  MissionInput,
  Robot,
} from './types'

async function request<T>(
  path: string,
  method = 'GET',
  body?: unknown,
): Promise<T> {
  const response = await fetch(`/api${path}`, {
    method,
    headers: {
      'Content-Type': 'application/json',
    },
    body: body === undefined
      ? undefined
      : JSON.stringify(body),
  })

  if (!response.ok) {
    const error = await response.json().catch(() => ({}))

    throw new Error(
      typeof error.detail === 'string'
        ? error.detail
        : JSON.stringify(error.detail ?? response.statusText),
    )
  }

  if (response.status === 204) {
    return undefined as T
  }

  return response.json()
}

export const api = {
  missions: () =>
    request<Mission[]>('/missions'),

  robots: () =>
    request<Robot[]>('/robots'),

  connection: () =>
    request<{ mode: string }>('/connection'),

  createMission: (data: MissionInput) =>
    request<Mission>('/missions', 'POST', data),

  updateMission: (
    id: string,
    data: Partial<Omit<MissionInput, 'mission_type'>>,
  ) =>
    request<Mission>(`/missions/${id}`, 'PATCH', data),

  deleteMission: (id: string) =>
    request<void>(`/missions/${id}`, 'DELETE'),

  assignMission: (id: string, robotId: string) =>
    request<Mission>(
      `/missions/${id}/assign`,
      'POST',
      { robot_id: robotId },
    ),

  downloadReport: (id: string) =>
    request<Record<string, unknown>>(
      `/missions/${id}/report`,
    ),

  generateReport: (id: string) =>
    request<Record<string, unknown>>(
      `/missions/${id}/report`,
      'POST',
    ),
  }
