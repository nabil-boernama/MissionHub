import { useCallback, useEffect, useRef, useState } from 'react'
import type { FormEvent, ReactNode } from 'react'
import {
  Activity,
  Bot,
  LayoutDashboard,
  ListTodo,
  Plus,
  RefreshCw,
  Search,
  X,
  Download,
  ChevronRight,
  CheckCircle2,
  Radio,
  ClipboardList,
} from 'lucide-react'
import { api } from './api'
import type { Mission, MissionInput, MissionType, Robot } from './types'
import { useTheme } from './hooks/useTheme'
import { ThemeSelector } from './components/ThemeSelector'
import './App.css'

type Page = 'Overview' | 'Missions' | 'Robots'
type Dialog = { kind: 'create' } | { kind: 'edit' | 'assign' | 'detail' | 'delete'; id: string }
const types: MissionType[] = ['inspection', 'survey', 'delivery', 'patrol', 'custom']
const priorities = ['Lowest', 'Low', 'Normal', 'High', 'Critical']
const date = (value: string | null) => (value ? new Date(value).toLocaleString() : '—')
const message = (error: unknown) => (error instanceof Error ? error.message : 'Operation failed')

function Badge({ status }: { status: string }) {
  return (
    <span className={`badge ${status}`}>
      <i />
      {status}
    </span>
  )
}
function Progress({ value }: { value: number }) {
  return (
    <div className="progress">
      <progress max={100} value={value} aria-label="Progress percentage" />
      <span>{value}%</span>
    </div>
  )
}
function Modal({
  title,
  children,
  onClose,
}: {
  title: string
  children: ReactNode
  onClose: () => void
}) {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const el = ref.current
    el?.showModal()
    return () => el?.close()
  }, [])
  return (
    <dialog
      ref={ref}
      className="dialog"
      onCancel={(e) => {
        e.preventDefault()
        onClose()
      }}
    >
      <div className="dialog-head">
        <h2>{title}</h2>
        <button className="icon" aria-label="Close" onClick={onClose}>
          <X size={18} />
        </button>
      </div>
      {children}
    </dialog>
  )
}
function MissionForm({
  mission,
  busy,
  onSave,
  onClose,
}: {
  mission?: Mission
  busy: boolean
  onSave: (data: MissionInput) => void
  onClose: () => void
}) {
  const [name, setName] = useState(mission?.name ?? '')
  const [description, setDescription] = useState(mission?.description ?? '')
  const [type, setType] = useState<MissionType>(mission?.mission_type ?? 'inspection')
  const [priority, setPriority] = useState(mission?.priority ?? 3)
  const [target, setTarget] = useState(String(mission?.parameters.target ?? ''))
  const [duration, setDuration] = useState(String(mission?.parameters.duration_seconds ?? 30))
  const [extra, setExtra] = useState(() => {
    const p = { ...mission?.parameters }
    delete p.target
    delete p.duration_seconds
    return JSON.stringify(p, null, 2)
  })
  const [error, setError] = useState('')
  function submit(e: FormEvent) {
    e.preventDefault()
    try {
      const parameters: unknown = JSON.parse(extra)
      if (!parameters || typeof parameters !== 'object' || Array.isArray(parameters))
        throw new Error('Advanced parameters must be a JSON object.')
      const seconds = Number(duration)
      if (!Number.isInteger(seconds) || seconds < 5 || seconds > 120)
        throw new Error('Duration must be between 5 and 120 seconds.')
      const data = { ...parameters } as Record<string, unknown>
      delete data.target
      if (target.trim()) data.target = target.trim()
      data.duration_seconds = seconds
      setError('')
      onSave({
        name: name.trim(),
        description,
        mission_type: type,
        priority,
        parameters: data,
      })
    } catch (e) {
      setError(message(e))
    }
  }
  return (
    <form onSubmit={submit} className="dialog-body form">
      <label>
        Mission name
        <input
          required
          maxLength={100}
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="e.g. Building inspection"
        />
      </label>
      <label>
        Description
        <textarea
          maxLength={1000}
          rows={2}
          value={description}
          onChange={(e) => setDescription(e.target.value)}
        />
      </label>
      <div className="form-grid">
        <label>
          Mission type
          <select
            disabled={!!mission}
            value={type}
            onChange={(e) => setType(e.target.value as MissionType)}
          >
            {types.map((t) => (
              <option key={t}>{t}</option>
            ))}
          </select>
        </label>
        <label>
          Priority
          <select value={priority} onChange={(e) => setPriority(Number(e.target.value))}>
            {priorities.map((p, i) => (
              <option key={p} value={i + 1}>
                {p}
              </option>
            ))}
          </select>
        </label>
      </div>
      <label>
        Target / location
        <input
          value={target}
          onChange={(e) => setTarget(e.target.value)}
          placeholder="e.g. Survey Zone A"
        />
      </label>
      <label>
        Simulation duration (seconds)
        <input
          required
          type="number"
          min={5}
          max={120}
          step={1}
          value={duration}
          onChange={(e) => setDuration(e.target.value)}
        />
      </label>
      <details>
        <summary>Advanced parameters</summary>
        <textarea
          className="mono"
          rows={4}
          value={extra}
          onChange={(e) => setExtra(e.target.value)}
          aria-label="Additional JSON parameters"
        />
      </details>
      {error && (
        <p className="error-text" role="alert">
          {error}
        </p>
      )}
      <div className="dialog-actions">
        <button type="button" onClick={onClose}>
          Cancel
        </button>
        <button className="primary" disabled={busy || !name.trim()}>
          {busy ? 'Saving…' : 'Save mission'}
        </button>
      </div>
    </form>
  )
}
function App() {
  const { theme, setTheme } = useTheme()
  const [page, setPage] = useState<Page>('Overview')
  const [missions, setMissions] = useState<Mission[]>([])
  const [robots, setRobots] = useState<Robot[]>([])
  const [mode, setMode] = useState('unknown')
  const [connection, setConnection] = useState<'connecting' | 'online' | 'offline'>('connecting')
  const [lastSync, setLastSync] = useState('')
  const [query, setQuery] = useState('')
  const [filter, setFilter] = useState('all')
  const [dialog, setDialog] = useState<Dialog | null>(null)
  const [robotId, setRobotId] = useState('')
  const [busy, setBusy] = useState(false)
  const [toast, setToast] = useState<{ text: string; error: boolean } | null>(null)
  const [actionError, setActionError] = useState('')
  const refreshing = useRef(false)
  const refresh = useCallback(async () => {
    if (refreshing.current) return
    refreshing.current = true
    try {
      const [m, r, c] = await Promise.all([api.missions(), api.robots(), api.connection()])
      setMissions(m)
      setRobots(r)
      setMode(c.mode)
      setConnection('online')
      setLastSync(new Date().toLocaleTimeString())
    } catch {
      setConnection('offline')
    } finally {
      refreshing.current = false
    }
  }, [])
  useEffect(() => {
    const first = window.setTimeout(() => void refresh(), 0)
    const timer = window.setInterval(() => void refresh(), 3000)
    return () => {
      clearTimeout(first)
      clearInterval(timer)
    }
  }, [refresh])
  useEffect(() => {
    if (!toast) return
    const timer = window.setTimeout(() => setToast(null), 5000)
    return () => clearTimeout(timer)
  }, [toast])
  const active = missions.filter((m) => ['assigned', 'running'].includes(m.status))
  const online = robots.filter((r) => r.status === 'online')
  const selected =
    dialog && 'id' in dialog ? missions.find((m) => m.mission_id === dialog.id) : undefined
  const visible = missions.filter(
    (m) =>
      (filter === 'all' || m.status === filter) &&
      `${m.name} ${m.mission_id} ${m.mission_type} ${m.assigned_robot_id ?? ''}`
        .toLowerCase()
        .includes(query.toLowerCase()),
  )
  function open(next: Dialog) {
    setActionError('')
    setRobotId('')
    setDialog(next)
  }
  async function act(fn: () => Promise<unknown>, text: string, close = true) {
    if (busy) return
    setBusy(true)
    setActionError('')
    try {
      await fn()
      if (close) setDialog(null)
      setToast({ text, error: false })
      await refresh()
    } catch (e) {
      setActionError(message(e))
      setToast({ text: message(e), error: true })
    } finally {
      setBusy(false)
    }
  }
  function download(m: Mission) {
    void act(
      async () => {
        const report = await api.downloadReport(m.mission_id)
        const url = URL.createObjectURL(
          new Blob([JSON.stringify(report, null, 2)], {
            type: 'application/json',
          }),
        )
        const link = document.createElement('a')
        link.href = url
        link.download = `mission-${m.mission_id}.json`
        document.body.append(link)
        link.click()
        link.remove()
        window.setTimeout(() => URL.revokeObjectURL(url), 1000)
      },
      'Report downloaded',
      false,
    )
  }
  function table(rows: Mission[]) {
    return (
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Mission</th>
              <th>Type</th>
              <th>Priority</th>
              <th>Status</th>
              <th>Robot</th>
              <th>Progress</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((m) => (
              <tr key={m.mission_id}>
                <td>
                  <button
                    className="text-link"
                    onClick={() => open({ kind: 'detail', id: m.mission_id })}
                  >
                    {m.name}
                  </button>
                  <small className="mono">{m.mission_id.slice(0, 8)}</small>
                </td>
                <td className="capitalize">{m.mission_type}</td>
                <td>{priorities[m.priority - 1] ?? m.priority}</td>
                <td>
                  <Badge status={m.status} />
                </td>
                <td className="mono">{m.assigned_robot_id ?? '—'}</td>
                <td>
                  <Progress value={m.progress} />
                </td>
                <td>
                  <div className="actions">
                    <button onClick={() => open({ kind: 'detail', id: m.mission_id })}>View</button>
                    {m.status === 'pending' && (
                      <>
                        <button onClick={() => open({ kind: 'assign', id: m.mission_id })}>
                          Assign
                        </button>
                        <button onClick={() => open({ kind: 'edit', id: m.mission_id })}>
                          Edit
                        </button>
                        <button
                          className="danger"
                          onClick={() => open({ kind: 'delete', id: m.mission_id })}
                        >
                          Delete
                        </button>
                      </>
                    )}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {!rows.length && <div className="empty">No missions found.</div>}
      </div>
    )
  }
  return (
    <div className="shell">
      <aside className="sidebar">
        <div className="brand">
          <img className="logo-light" src="/brand/logo-light.svg" alt="MissionHub" />
          <img className="logo-dark" src="/brand/logo-dark.svg" alt="MissionHub" />
        </div>
        <div className="nav-caption">WORKSPACE</div>
        <nav aria-label="Workspace">
          {(
            [
              { label: 'Overview', icon: LayoutDashboard },
              { label: 'Missions', icon: ListTodo },
              { label: 'Robots', icon: Bot },
            ] as const
          ).map(({ label, icon: Icon }) => (
            <button
              key={label}
              className={page === label ? 'nav active' : 'nav'}
              aria-current={page === label ? 'page' : undefined}
              onClick={() => setPage(label)}
            >
              <Icon size={17} />
              {label}
            </button>
          ))}
        </nav>
        <div className="sidebar-foot">
          <div className="workspace-icon">
            <Bot size={19} />
          </div>
          <div>
            <span>MissionHub v0.1.0</span>
          </div>
        </div>
      </aside>
      <main>
        <header className="topbar">
          <div className="crumb">
            Workspace <ChevronRight size={14} /> <strong>{page}</strong>
          </div>
          <div className="header-tools">
            <span className="last-sync">
              {lastSync ? `Last synced ${lastSync}` : 'Not synced yet'}
            </span>
            <Badge status={connection} />
            <span className="mode">{mode === 'unknown' ? '—' : `${mode} mode`}</span>
            <ThemeSelector theme={theme} onChange={setTheme} />
            <button
              className="icon"
              title="Refresh"
              aria-label="Refresh"
              onClick={() => void refresh()}
            >
              <RefreshCw size={16} />
            </button>
          </div>
        </header>
        <div className="content">
          <div className="page-heading">
            <div>
              <h1>{page === 'Overview' ? 'Operations overview' : page}</h1>
              <p>
                {page === 'Robots'
                  ? 'Registered robots and their latest heartbeat.'
                  : 'Manage missions and monitor robot execution.'}
              </p>
            </div>
            {page !== 'Robots' && (
              <button className="primary" onClick={() => open({ kind: 'create' })}>
                <Plus size={16} /> New mission
              </button>
            )}
          </div>
          {connection === 'offline' && (
            <div className="offline-note" role="status">
              Connection unavailable. Showing last received data.
            </div>
          )}
          {page === 'Overview' && (
            <>
              <section className="metrics" aria-label="Operational summary">
                {[
                  {
                    label: 'Total missions',
                    value: missions.length,
                    icon: ClipboardList,
                    tone: 'blue',
                    hint: 'All recorded missions',
                  },
                  {
                    label: 'Running',
                    value: missions.filter((m) => m.status === 'running').length,
                    icon: Activity,
                    tone: 'violet',
                    hint: 'Currently executing',
                  },
                  {
                    label: 'Completed',
                    value: missions.filter((m) => m.status === 'completed').length,
                    icon: CheckCircle2,
                    tone: 'green',
                    hint: 'Successfully finished',
                  },
                  {
                    label: 'Robots online',
                    value: `${online.length}/${robots.length}`,
                    icon: Radio,
                    tone: 'amber',
                    hint: 'Connected fleet',
                  },
                ].map(({ label, value, icon: Icon, tone, hint }) => (
                  <div className="metric-card" key={label}>
                    <div className="metric-label">
                      <span className={`metric-icon ${tone}`}>
                        <Icon size={17} />
                      </span>
                      <span>{label}</span>
                    </div>
                    <strong>{value}</strong>
                    <small>{hint}</small>
                  </div>
                ))}
              </section>
              <div className="overview-grid">
                <section className="panel">
                  <div className="panel-title">
                    <h2>
                      <Activity size={16} /> Active missions
                    </h2>
                    <span>{active.length}</span>
                  </div>
                  {active.length ? (
                    active.map((m) => (
                      <div className="item" key={m.mission_id}>
                        <div className="row">
                          <button
                            className="text-link"
                            onClick={() => open({ kind: 'detail', id: m.mission_id })}
                          >
                            {m.name}
                          </button>
                          <Badge status={m.status} />
                        </div>
                        <p>
                          {m.current_stage || 'Waiting for robot'} ·{' '}
                          {m.assigned_robot_id ?? 'Unassigned'}
                        </p>
                        <Progress value={m.progress} />
                      </div>
                    ))
                  ) : (
                    <div className="empty active-empty">
                      <span className="empty-icon">
                        <Activity size={24} />
                      </span>
                      <strong>All clear</strong>
                      <span>No active missions right now.</span>
                      <button onClick={() => setPage('Missions')}>
                        Browse missions <ChevronRight size={14} />
                      </button>
                    </div>
                  )}
                </section>
                <section className="panel">
                  <div className="panel-title">
                    <h2>
                      <Bot size={16} /> Fleet
                    </h2>
                    <button onClick={() => setPage('Robots')}>View fleet</button>
                  </div>
                  {robots.length ? (
                    robots.map((r) => (
                      <div className="item" key={r.robot_id}>
                        <div className="row">
                          <strong>{r.name}</strong>
                          <Badge status={r.status} />
                        </div>
                        <p>
                          {r.robot_id} · {r.robot_type}
                        </p>
                        <Progress value={r.battery_level} />
                        <small>Battery · Last seen {date(r.last_seen)}</small>
                      </div>
                    ))
                  ) : (
                    <div className="empty">No registered robots.</div>
                  )}
                </section>
              </div>
              <section className="panel">
                <div className="panel-title">
                  <h2>Recent missions</h2>
                  <button onClick={() => setPage('Missions')}>View all</button>
                </div>
                {table(missions.slice(0, 6))}
              </section>
            </>
          )}
          {page === 'Missions' && (
            <section className="panel">
              <div className="panel-title toolbar">
                <div className="search">
                  <Search size={16} />
                  <input
                    aria-label="Search missions"
                    placeholder="Search missions…"
                    value={query}
                    onChange={(e) => setQuery(e.target.value)}
                  />
                </div>
                <select
                  aria-label="Filter status"
                  value={filter}
                  onChange={(e) => setFilter(e.target.value)}
                >
                  {[
                    'all',
                    'pending',
                    'assigned',
                    'running',
                    'completed',
                    'failed',
                    'cancelled',
                  ].map((s) => (
                    <option key={s} value={s}>
                      {s === 'all' ? 'All statuses' : s}
                    </option>
                  ))}
                </select>
                <span>{visible.length} missions</span>
              </div>
              {table(visible)}
            </section>
          )}
          {page === 'Robots' && (
            <section className="panel">
              <div className="panel-title">
                <h2>Robot fleet</h2>
                <span>
                  {online.length} online / {robots.length} registered
                </span>
              </div>
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Robot</th>
                      <th>Status</th>
                      <th>Battery</th>
                      <th>Capabilities</th>
                      <th>Active missions</th>
                      <th>Last heartbeat</th>
                    </tr>
                  </thead>
                  <tbody>
                    {robots.map((r) => (
                      <tr key={r.robot_id}>
                        <td>
                          <strong>{r.name}</strong>
                          <small>
                            {r.robot_id} · {r.robot_type}
                          </small>
                        </td>
                        <td>
                          <Badge status={r.status} />
                        </td>
                        <td>
                          <Progress value={r.battery_level} />
                        </td>
                        <td>{r.capabilities.join(', ')}</td>
                        <td>{active.filter((m) => m.assigned_robot_id === r.robot_id).length}</td>
                        <td>{date(r.last_seen)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                {!robots.length && (
                  <div className="empty">Launch the ROS 2 agent to register a robot.</div>
                )}
              </div>
            </section>
          )}
        </div>
      </main>
      {dialog && (dialog.kind === 'create' || selected) && (
        <Modal
          key={`${dialog.kind}-${selected?.mission_id ?? ''}`}
          title={
            dialog.kind === 'create'
              ? 'New mission'
              : dialog.kind === 'edit'
                ? 'Edit mission'
                : dialog.kind === 'assign'
                  ? 'Assign mission'
                  : dialog.kind === 'delete'
                    ? 'Delete mission'
                    : (selected?.name ?? 'Mission details')
          }
          onClose={() => setDialog(null)}
        >
          {(dialog.kind === 'create' || dialog.kind === 'edit') && (
            <MissionForm
              mission={selected}
              busy={busy}
              onClose={() => setDialog(null)}
              onSave={(data) =>
                void act(
                  () =>
                    selected
                      ? api.updateMission(selected.mission_id, {
                          name: data.name,
                          description: data.description,
                          priority: data.priority,
                          parameters: data.parameters,
                        })
                      : api.createMission(data),
                  selected ? 'Mission updated' : 'Mission created',
                )
              }
            />
          )}
          {dialog.kind === 'assign' && selected && (
            <form
              className="dialog-body form"
              onSubmit={(e) => {
                e.preventDefault()
                void act(() => api.assignMission(selected.mission_id, robotId), 'Mission assigned')
              }}
            >
              <p>{selected.name}</p>
              <label>
                Compatible online robot
                <select required value={robotId} onChange={(e) => setRobotId(e.target.value)}>
                  <option value="">Select robot</option>
                  {online
                    .filter((r) => r.capabilities.includes(selected.mission_type))
                    .map((r) => (
                      <option key={r.robot_id} value={r.robot_id}>
                        {r.name} · {r.battery_level}%
                      </option>
                    ))}
                </select>
              </label>
              <div className="dialog-actions">
                <button type="button" onClick={() => setDialog(null)}>
                  Cancel
                </button>
                <button className="primary" disabled={busy || !robotId}>
                  Assign mission
                </button>
              </div>
            </form>
          )}
          {dialog.kind === 'delete' && selected && (
            <div className="dialog-body">
              <p>Delete {selected.name}? This action cannot be undone.</p>
              <div className="dialog-actions">
                <button onClick={() => setDialog(null)}>Cancel</button>
                <button
                  className="danger"
                  disabled={busy}
                  onClick={() =>
                    void act(() => api.deleteMission(selected.mission_id), 'Mission deleted')
                  }
                >
                  Delete mission
                </button>
              </div>
            </div>
          )}
          {dialog.kind === 'detail' && selected && (
            <div className="dialog-body detail">
              <div className="row">
                <Badge status={selected.status} />
                <span>
                  {selected.mission_type} · {priorities[selected.priority - 1]} priority
                </span>
              </div>
              <p>{selected.description || 'No description'}</p>
              <Progress value={selected.progress} />
              <p>{selected.current_stage || 'Not started'}</p>
              <h3>Execution timeline</h3>
              <dl>
                {[
                  ['Created', date(selected.created_at)],
                  ['Assigned robot', selected.assigned_robot_id ?? '—'],
                  ['Started', date(selected.started_at)],
                  ['Finished', date(selected.completed_at)],
                ].map(([k, v]) => (
                  <div key={k}>
                    <dt>{k}</dt>
                    <dd>{v}</dd>
                  </div>
                ))}
              </dl>
              <h3>Parameters</h3>
              <pre>{JSON.stringify(selected.parameters, null, 2)}</pre>
              <h3>Execution result</h3>
              {selected.result ? (
                <dl>
                  {Object.entries(selected.result).map(([k, v]) => (
                    <div key={k}>
                      <dt>{k.replaceAll('_', ' ')}</dt>
                      <dd>{typeof v === 'object' ? JSON.stringify(v) : String(v)}</dd>
                    </div>
                  ))}
                </dl>
              ) : (
                <p>No result yet.</p>
              )}
              {['completed', 'failed'].includes(selected.status) && (
                <div className="dialog-actions">
                  <button
                    disabled={busy}
                    onClick={() =>
                      void act(
                        () => api.generateReport(selected.mission_id),
                        'Report generated. Download it now.',
                        false,
                      )
                    }
                  >
                    Generate report
                  </button>
                  <button className="primary" disabled={busy} onClick={() => download(selected)}>
                    <Download size={15} /> Download JSON
                  </button>
                </div>
              )}
            </div>
          )}
          {actionError && (
            <p className="dialog-error error-text" role="alert">
              {actionError}
            </p>
          )}
        </Modal>
      )}
      {toast && (
        <div className={`toast ${toast.error ? 'error-text' : ''}`} role="status">
          {toast.text}
          <button className="icon" aria-label="Dismiss notification" onClick={() => setToast(null)}>
            <X size={16} />
          </button>
        </div>
      )}
    </div>
  )
}
export default App
