export type MissionType =
  | 'inspection'
  | 'survey'
  | 'delivery'
  | 'patrol'
  | 'custom'

export type MissionStatus =
  | 'pending'
  | 'assigned'
  | 'running'
  | 'completed'
  | 'failed'
  | 'cancelled'

export interface Mission {
  mission_id: string
  name: string
  description: string
  mission_type: MissionType
  status: MissionStatus
  priority: number
  parameters: Record<string, unknown>
  assigned_robot_id: string | null
  progress: number
  current_stage: string
  created_at: string
  updated_at: string
  started_at: string | null
  completed_at: string | null
  result: Record<string, unknown> | null
}

export interface Robot {
  robot_id: string
  name: string
  robot_type: string
  capabilities: MissionType[]
  battery_level: number
  status: 'online' | 'offline'
  last_seen: string
  registered_at: string
}

export interface MissionInput {
  name: string
  description: string
  mission_type: MissionType
  priority: number
  parameters: Record<string, unknown>
}
