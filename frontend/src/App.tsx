import { useCallback, useEffect, useState } from 'react'
import type { FormEvent } from 'react'

import {
  Activity,
  BatteryCharging,
  Bot,
  CheckCircle2,
  ChevronRight,
  Cloud,
  Cpu,
  LayoutDashboard,
  ListTodo,
  Plus,
  Radio,
  RefreshCw,
  X,
} from 'lucide-react'

import { api } from './api'
import type {
  Mission,
  MissionInput,
  MissionType,
  Robot,
} from './types'

import './App.css'

type Page = 'Overview' | 'Missions' | 'Robots'

const missionTypes: MissionType[] = [
  'inspection',
  'survey',
  'delivery',
  'patrol',
  'custom',
]

const initialForm: MissionInput = {
  name: '',
  description: '',
  mission_type: 'inspection',
  priority: 3,
  parameters: {},
}

function Badge({ status }: { status: string }) {
  return (
    <span className={`badge ${status}`}>
      <span className="status-dot" />
      {status}
    </span>
  )
}

function ProgressBar({ value }: { value: number }) {
  return (
    <div className="progress-row">
      <div className="progress-track">
        <div
          className="progress-fill"
          style={{ width: `${value}%` }}
        />
      </div>
      <span>{value}%</span>
    </div>
  )
}

function App() {
  const [page, setPage] = useState<Page>('Overview')
  const [missions, setMissions] = useState<Mission[]>([])
  const [robots, setRobots] = useState<Robot[]>([])
  const [connected, setConnected] = useState(false)
  const [mode, setMode] = useState('local')
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [filter, setFilter] = useState('all')

  const [formOpen, setFormOpen] = useState(false)
  const [editing, setEditing] = useState<Mission | null>(null)
  const [form, setForm] = useState(initialForm)
  const [parametersText, setParametersText] = useState('{}')

  const [assigning, setAssigning] = useState<Mission | null>(null)
  const [selectedRobot, setSelectedRobot] = useState('')
  const [detailId, setDetailId] = useState<string | null>(null)

  const refresh = useCallback(async () => {
    try {
      const [missionData, robotData, connection] =
        await Promise.all([
          api.missions(),
          api.robots(),
          api.connection(),
        ])

      setMissions(missionData)
      setRobots(robotData)
      setMode(connection.mode)
      setConnected(true)
    } catch (err) {
      setConnected(false)
      setError(
        err instanceof Error ? err.message : 'Connection failed',
      )
    }
  }, [])

  useEffect(() => {
  const initialTimer = window.setTimeout(() => {
    void refresh()
  }, 0)

  const pollingTimer = window.setInterval(() => {
    void refresh()
  }, 3000)

  return () => {
    window.clearTimeout(initialTimer)
    window.clearInterval(pollingTimer)
  }
}, [refresh])

  const running = missions.filter(m => m.status === 'running')
  const completed = missions.filter(m => m.status === 'completed')
  const online = robots.filter(r => r.status === 'online')

  const active = missions.filter(
    m => m.status === 'assigned' || m.status === 'running',
  )

  const detail = missions.find(m => m.mission_id === detailId)

  const visibleMissions = filter === 'all'
    ? missions
    : missions.filter(m => m.status === filter)

  function openCreate() {
    setEditing(null)
    setForm({ ...initialForm })
    setParametersText('{\n  "duration_seconds": 30\n}')
    setFormOpen(true)
  }

  function openEdit(mission: Mission) {
    setEditing(mission)
    setForm({
      name: mission.name,
      description: mission.description,
      mission_type: mission.mission_type,
      priority: mission.priority,
      parameters: mission.parameters,
    })
    setParametersText(
      JSON.stringify(mission.parameters, null, 2),
    )
    setFormOpen(true)
  }

  async function perform(
    action: () => Promise<unknown>,
    message: string,
  ) {
    try {
      setError('')
      await action()
      setNotice(message)
      await refresh()
      return true
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Operation failed')
      return false
    }
  }

  async function saveMission(event: FormEvent) {
    event.preventDefault()

    try {
      const parameters = JSON.parse(parametersText)

      if (
        parameters === null ||
        Array.isArray(parameters) ||
        typeof parameters !== 'object'
      ) {
        throw new Error('Parameters must be a JSON object')
      }

      const data = { ...form, parameters }

      const success = await perform(
        () => editing
          ? api.updateMission(editing.mission_id, {
              name: data.name,
              description: data.description,
              priority: data.priority,
              parameters: data.parameters,
            })
          : api.createMission(data),
        editing ? 'Mission updated' : 'Mission created',
      )

      if (success) setFormOpen(false)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Invalid JSON')
    }
  }

  async function assignMission(event: FormEvent) {
    event.preventDefault()

    if (!assigning || !selectedRobot) return

    const success = await perform(
      () => api.assignMission(
        assigning.mission_id,
        selectedRobot,
      ),
      'Mission assigned successfully',
    )

    if (success) setAssigning(null)
  }

  async function deleteMission(mission: Mission) {
    if (!window.confirm(`Delete "${mission.name}"?`)) return

    await perform(
      () => api.deleteMission(mission.mission_id),
      'Mission deleted',
    )
  }

  const navigation = [
    { label: 'Overview' as Page, icon: LayoutDashboard },
    { label: 'Missions' as Page, icon: ListTodo },
    { label: 'Robots' as Page, icon: Bot },
  ]

  async function downloadReport(mission: Mission) {
    try {
      setError('')

      let report

      try {
        report = await api.downloadReport(mission.mission_id)
      } catch {
        report = await api.generateReport(mission.mission_id)
      }

      const blob = new Blob(
        [JSON.stringify(report, null, 2)],
        { type: 'application/json' },
      )

      const url = URL.createObjectURL(blob)
      const link = document.createElement('a')

      link.href = url
      link.download = `mission-${mission.mission_id}.json`

      link.click()

      URL.revokeObjectURL(url)

      setNotice('Mission report downloaded')
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Report download failed',
      )
    }
  }

  return (
    <div className="shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-icon"><Radio size={25} /></div>
          <div>
            <strong>MISSION<span>HUB</span></strong>
            <small>ROBOT MISSION CONTROL</small>
          </div>
        </div>

        <div className="nav-caption">WORKSPACE</div>

        <nav>
          {navigation.map(({ label, icon: Icon }) => (
            <button
              key={label}
              className={page === label ? 'nav active' : 'nav'}
              onClick={() => setPage(label)}
            >
              <Icon size={19} />
              {label}
            </button>
          ))}
        </nav>

        <div className="sidebar-bottom">
          <div className="system-label">SYSTEM ARCHITECTURE</div>
          <div className="system-item"><Cloud size={16} /> AWS Lambda</div>
          <div className="system-item"><Cpu size={16} /> ROS 2 Jazzy</div>
          <div className="system-item"><Activity size={16} /> DynamoDB</div>
          <small>MissionHub v0.1.0</small>
        </div>
      </aside>

      <main>
        <header className="topbar">
          <div>Workspace <ChevronRight size={15} /> {page}</div>

          <div className="header-right">
            <Badge status={connected ? 'online' : 'offline'} />
            <span className="mode">{mode.toUpperCase()} MODE</span>
            <button className="icon-button" onClick={() => void refresh()}>
              <RefreshCw size={17} />
            </button>
          </div>
        </header>

        <div className="content">
          <div className="page-heading">
            <div>
              <div className="eyebrow">MISSION CONTROL CENTER</div>
              <h1>{page === 'Overview' ? 'Operations Overview' : page}</h1>
              <p>Manage autonomous robots and monitor mission execution.</p>
            </div>

            <button className="primary" onClick={openCreate}>
              <Plus size={18} /> New Mission
            </button>
          </div>

          {error && (
            <div className="alert error">
              {error}
              <button onClick={() => setError('')}><X size={16} /></button>
            </div>
          )}

          {notice && (
            <div className="alert success">
              {notice}
              <button onClick={() => setNotice('')}><X size={16} /></button>
            </div>
          )}

          {page === 'Overview' && (
            <>
              <section className="stats">
                {[
                  { label: 'Total missions', value: missions.length, icon: ListTodo },
                  { label: 'Running', value: running.length, icon: Activity },
                  { label: 'Completed', value: completed.length, icon: CheckCircle2 },
                  { label: 'Robots online', value: `${online.length}/${robots.length}`, icon: Bot },
                ].map(({ label, value, icon: Icon }) => (
                  <div className="card stat" key={label}>
                    <Icon size={21} />
                    <span>{label}</span>
                    <strong>{value}</strong>
                  </div>
                ))}
              </section>

              <section className="overview-grid">
                <div className="card panel">
                  <h2><Activity size={19} /> Active Missions</h2>

                  {active.length === 0 && (
                    <div className="empty">No active missions</div>
                  )}

                  {active.map(m => (
                    <div className="mission-card" key={m.mission_id}>
                      <div className="row">
                        <strong>{m.name}</strong>
                        <Badge status={m.status} />
                      </div>
                      <p>{m.current_stage || 'Waiting for robot'}</p>
                      <ProgressBar value={m.progress} />
                    </div>
                  ))}
                </div>

                <div className="card panel">
                  <h2><Radio size={19} /> Fleet Status</h2>

                  {robots.length === 0 && (
                    <div className="empty">No registered robots</div>
                  )}

                  {robots.map(r => (
                    <div className="mission-card" key={r.robot_id}>
                      <div className="row">
                        <strong>{r.name}</strong>
                        <Badge status={r.status} />
                      </div>
                      <p>{r.robot_id} · {r.robot_type}</p>
                      <ProgressBar value={r.battery_level} />
                    </div>
                  ))}
                </div>
              </section>
            </>
          )}

          {page !== 'Robots' && (
            <section className="card panel">
              <div className="row section-heading">
                <h2>Mission Management</h2>

                <select
                  value={filter}
                  onChange={e => setFilter(e.target.value)}
                >
                  {['all', 'pending', 'assigned', 'running', 'completed', 'failed', 'cancelled']
                    .map(s => <option key={s}>{s}</option>)}
                </select>
              </div>

              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Mission</th>
                      <th>Type</th>
                      <th>Priority</th>
                      <th>Status</th>
                      <th>Progress</th>
                      <th>Actions</th>
                    </tr>
                  </thead>
                  <tbody>
                    {visibleMissions.map(m => (
                      <tr key={m.mission_id}>
                        <td>
                          <strong>{m.name}</strong>
                          <small>{m.mission_id.slice(0, 8)}</small>
                        </td>
                        <td>{m.mission_type}</td>
                        <td>P{m.priority}</td>
                        <td><Badge status={m.status} /></td>
                        <td><ProgressBar value={m.progress} /></td>
                        <td>
                          <div className="actions">
                            <button onClick={() => setDetailId(m.mission_id)}>View</button>

                            {m.status === 'pending' && (
                              <>
                                <button
                                  className="accent"
                                  onClick={() => {
                                    setAssigning(m)
                                    setSelectedRobot('')
                                  }}
                                >Assign</button>
                                <button onClick={() => openEdit(m)}>Edit</button>
                                <button
                                  className="danger"
                                  onClick={() => void deleteMission(m)}
                                >Delete</button>
                              </>
                            )}
                          </div>
                        </td>
                      </tr>
                    ))}

                    {visibleMissions.length === 0 && (
                      <tr>
                        <td colSpan={6} className="empty">
                          No missions found. Create a mission to begin.
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </section>
          )}

          {page === 'Robots' && (
            <section className="robot-grid">
              {robots.map(r => (
                <div className="card panel" key={r.robot_id}>
                  <div className="row">
                    <Bot size={30} />
                    <Badge status={r.status} />
                  </div>

                  <h2>{r.name}</h2>
                  <p>{r.robot_id} · {r.robot_type}</p>

                  <div className="battery">
                    <BatteryCharging size={18} /> Battery level
                  </div>

                  <ProgressBar value={r.battery_level} />

                  <div className="capabilities">
                    {r.capabilities.map(c => <span key={c}>{c}</span>)}
                  </div>

                  <small>
                    Last heartbeat: {new Date(r.last_seen).toLocaleTimeString()}
                  </small>
                </div>
              ))}

              {robots.length === 0 && (
                <div className="card empty">
                  Launch the ROS 2 agent to register a robot.
                </div>
              )}
            </section>
          )}
        </div>

        <footer>MissionHub · Cloud-Based Autonomous Robot Mission Orchestration</footer>
      </main>

      {formOpen && (
        <div className="modal-backdrop">
          <form className="modal" onSubmit={saveMission}>
            <div className="row">
              <h2>{editing ? 'Edit Mission' : 'Create Mission'}</h2>
              <button type="button" onClick={() => setFormOpen(false)}><X /></button>
            </div>

            <label>Mission name</label>
            <input
              required
              maxLength={100}
              value={form.name}
              onChange={e => setForm({ ...form, name: e.target.value })}
            />

            <label>Description</label>
            <textarea
              value={form.description}
              onChange={e => setForm({ ...form, description: e.target.value })}
            />

            <label>Mission type</label>
            <select
              disabled={Boolean(editing)}
              value={form.mission_type}
              onChange={e => setForm({ ...form, mission_type: e.target.value as MissionType })}
            >
              {missionTypes.map(t => <option key={t}>{t}</option>)}
            </select>

            <label>Priority</label>
            <select
              value={form.priority}
              onChange={e => setForm({ ...form, priority: Number(e.target.value) })}
            >
              <option value={1}>1 — Lowest</option>
              <option value={2}>2 — Low</option>
              <option value={3}>3 — Normal</option>
              <option value={4}>4 — High</option>
              <option value={5}>5 — Critical</option>
            </select>

            <label>Mission parameters (JSON)</label>
            <textarea
              className="code-input"
              rows={5}
              value={parametersText}
              onChange={e => setParametersText(e.target.value)}
            />

            {error && <div className="alert error">{error}</div>}

            <button className="primary" type="submit">Save Mission</button>
          </form>
        </div>
      )}

      {assigning && (
        <div className="modal-backdrop">
          <form className="modal" onSubmit={assignMission}>
            <div className="row">
              <h2>Assign Mission</h2>
              <button type="button" onClick={() => setAssigning(null)}><X /></button>
            </div>

            <p>{assigning.name}</p>

            <label>Select compatible online robot</label>

            <select
              required
              value={selectedRobot}
              onChange={e => setSelectedRobot(e.target.value)}
            >
              <option value="">Select robot</option>
              {online
                .filter(r => r.capabilities.includes(assigning.mission_type))
                .map(r => (
                  <option key={r.robot_id} value={r.robot_id}>
                    {r.name} ({r.battery_level}%)
                  </option>
                ))}
            </select>

            {error && <div className="alert error">{error}</div>}

            <button className="primary" disabled={!selectedRobot}>
              Assign Mission
            </button>
          </form>
        </div>
      )}

      {detail && (
        <div className="modal-backdrop">
          <div className="modal">
            <div className="row">
              <h2>{detail.name}</h2>
              <button onClick={() => setDetailId(null)}><X /></button>
            </div>

            <Badge status={detail.status} />
            <p>{detail.description}</p>

            <div>Robot: {detail.assigned_robot_id ?? 'Not assigned'}</div>
            <div>{detail.current_stage}</div>

            <ProgressBar value={detail.progress} />

            <h3>Parameters</h3>
            <pre>{JSON.stringify(detail.parameters, null, 2)}</pre>

            <h3>Execution Result</h3>
            <pre>{JSON.stringify(detail.result ?? {}, null, 2)}</pre>
            {['completed', 'failed'].includes(detail.status) && (
              <button
                className="primary"
                onClick={() => void downloadReport(detail)}
              >
                Download Mission Report
              </button>
            )}
          </div>
        </div>
      )}
    </div>
  )
}

export default App
