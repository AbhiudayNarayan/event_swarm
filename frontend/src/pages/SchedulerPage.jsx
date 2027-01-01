import React, { useState, useEffect } from 'react'
import { api, errorText } from '../api'
import { toast } from 'react-hot-toast'
import { useEventConfig } from '../EventContext'

// ── Helpers ──────────────────────────────────────────────────────────────────

/** What the server found for one session: clashes, or times it could not read. */
function getProblems(ev, check) {
  const clashes = check.conflicts.filter(c => c.id1 === ev.id || c.id2 === ev.id)
  const unreadable = check.unreadable.find(u => u.id === ev.id)
  return { clashes, unreadable }
}

function ProblemPills({ clashes, unreadable }) {
  return (
    <>
      {clashes.map((c, i) => (
        <span key={i} className={`conflict-pill ${c.type === 'room' ? 'conflict' : 'double-booked'}`} title={c.conflict_detail}>
          {c.type === 'room' ? '⚠ Room clash' : '👤 Double-booked'}
        </span>
      ))}
      {unreadable && <span className="conflict-pill conflict" title={unreadable.reason}>⚠ Not checked: {unreadable.reason}</span>}
    </>
  )
}

const endsNextDay = (ev) => Boolean(ev.end_time) && ev.end_time < ev.start_time
const timeRange = (ev) => `${ev.start_time}–${ev.end_time}${endsNextDay(ev) ? ' (next day)' : ''}`

function groupEventsByDayAndRoom(events) {
  const days = {}
  for (const ev of events) {
    const d = ev.day ?? 1
    if (!days[d]) days[d] = {}
    const r = ev.room || 'Unassigned'
    if (!days[d][r]) days[d][r] = []
    days[d][r].push(ev)
  }
  return days
}

const EMPTY_EVENT = { name: '', speaker: '', day: 1, start_time: '', end_time: '', room: '', track: '' }
const SESSION_FIELDS = Object.keys(EMPTY_EVENT)

// ── Tab style helpers ─────────────────────────────────────────────────────────
const tabActiveStyle = { padding: '0.6rem 1.5rem', borderRadius: '8px', border: '1px solid var(--blue)', background: 'rgba(74,144,255,0.15)', color: 'var(--blue)', cursor: 'pointer', fontWeight: 600 }
const tabCyanActive  = { ...tabActiveStyle, border: '1px solid var(--cyan)', background: 'rgba(0,212,255,0.15)', color: 'var(--cyan)' }
const tabInactive    = { padding: '0.6rem 1.5rem', borderRadius: '8px', border: '1px solid var(--border)', background: 'var(--bg-card)', color: 'var(--text-secondary)', cursor: 'pointer', fontWeight: 600 }

// ── EventScheduleDisplay — shared card view ───────────────────────────────────
function EventScheduleDisplay({ events, check, change }) {
  const [editingId, setEditingId] = useState(null)
  const [editDraft, setEditDraft] = useState({})

  const grouped = groupEventsByDayAndRoom(events)

  const handleEdit = (ev) => { setEditingId(ev.id); setEditDraft({ ...EMPTY_EVENT, ...ev }) }
  const handleEditSave = async () => {
    const body = Object.fromEntries(SESSION_FIELDS.map(field => [field, editDraft[field] ?? '']))
    if (await change('put', `/sessions/${editingId}`, body, 'Session saved')) setEditingId(null)
  }
  const handleDelete = (ev) => {
    if (!window.confirm(`Delete “${ev.name}”? This cannot be undone.`)) return
    change('delete', `/sessions/${ev.id}`, undefined, 'Session deleted')
  }

  if (events.length === 0) return <div className="empty-state">No events available in the active event's schedule.</div>

  return (
    <div>
      {Object.keys(grouped).sort((a, b) => +a - +b).map(day => (
        <div className="event-day-section" key={day}>
          <div className="event-day-header">
            <h3>Day {day}</h3>
            <span className="day-count">{Object.values(grouped[day]).flat().length} events</span>
          </div>
          {Object.keys(grouped[day]).sort().map(room => (
            <div className="event-room-group" key={room}>
              <div className="event-room-header">🏛 {room}</div>
              {grouped[day][room]
                .slice().sort((a, b) => (a.start_time || '').localeCompare(b.start_time || ''))
                .map((ev) => {
                  const problems = getProblems(ev, check)
                  const rowClass = problems.clashes.length || problems.unreadable ? 'event-card-row conflict-row' : 'event-card-row'
                  return (
                  <React.Fragment key={ev.id}>
                    {editingId === ev.id ? (
                      <div className="inline-edit-form">
                        <div className="form-row-inline">
                          <div className="form-group">
                            <label className="form-label">Name</label>
                            <input className="form-input" value={editDraft.name || ''} onChange={e => setEditDraft(p => ({ ...p, name: e.target.value }))} />
                          </div>
                          <div className="form-group">
                            <label className="form-label">Speaker</label>
                            <input className="form-input" value={editDraft.speaker || ''} onChange={e => setEditDraft(p => ({ ...p, speaker: e.target.value }))} />
                          </div>
                        </div>
                        <div className="form-row-inline">
                          <div className="form-group">
                            <label className="form-label">Room</label>
                            <input className="form-input" value={editDraft.room || ''} onChange={e => setEditDraft(p => ({ ...p, room: e.target.value }))} />
                          </div>
                          <div className="form-group">
                            <label className="form-label">Day</label>
                            <input className="form-input" type="number" min={1} max={60} value={editDraft.day || 1} onChange={e => setEditDraft(p => ({ ...p, day: parseInt(e.target.value) || 1 }))} />
                          </div>
                          <div className="form-group">
                            <label className="form-label">Start</label>
                            <input className="form-input" value={editDraft.start_time || ''} onChange={e => setEditDraft(p => ({ ...p, start_time: e.target.value }))} />
                          </div>
                          <div className="form-group">
                            <label className="form-label">End</label>
                            <input className="form-input" value={editDraft.end_time || ''} onChange={e => setEditDraft(p => ({ ...p, end_time: e.target.value }))} />
                          </div>
                        </div>
                        <div className="inline-edit-actions">
                          <button className="btn-sm" onClick={() => setEditingId(null)}>Cancel</button>
                          <button className="btn-sm save" onClick={handleEditSave}>✓ Save</button>
                        </div>
                      </div>
                    ) : (
                      <div className={rowClass}>
                        <span className="event-time-badge">{timeRange(ev)}</span>
                        <span className="event-card-name">{ev.name}</span>
                        <span className="event-card-speaker">{ev.speaker || '—'}</span>
                        <ProblemPills {...problems} />
                        <span className={`badge ${ev.status === 'live' ? 'badge-running' : ev.status === 'ended' ? 'badge-done' : 'badge-idle'}`}>{ev.status || 'upcoming'}</span>
                        <div className="data-row-actions">
                          <button className="btn-sm edit" onClick={() => handleEdit(ev)}>Edit</button>
                          <button className="btn-sm delete" onClick={() => handleDelete(ev)}>Del</button>
                        </div>
                      </div>
                    )}
                  </React.Fragment>
                  )
                })}
            </div>
          ))}
        </div>
      ))}
    </div>
  )
}

// ── AddEventForm ──────────────────────────────────────────────────────────────
function AddEventForm({ onAdd, onClose }) {
  const [form, setForm] = useState({ ...EMPTY_EVENT })
  const set = (k, v) => setForm(p => ({ ...p, [k]: v }))
  const submit = async () => {
    if (!form.name || !form.room) return toast.error('Name and Room are required')
    if (await onAdd(form)) onClose()
  }
  return (
    <div className="inline-edit-form" style={{ marginBottom: '16px' }}>
      <p style={{ fontWeight: 700, fontSize: '13px', color: 'var(--blue)' }}>+ Add New Event</p>
      <div className="form-row-inline">
        <div className="form-group"><label className="form-label">Name *</label><input className="form-input" value={form.name} onChange={e => set('name', e.target.value)} /></div>
        <div className="form-group"><label className="form-label">Speaker</label><input className="form-input" value={form.speaker} onChange={e => set('speaker', e.target.value)} /></div>
      </div>
      <div className="form-row-inline">
        <div className="form-group"><label className="form-label">Room *</label><input className="form-input" value={form.room} onChange={e => set('room', e.target.value)} /></div>
        <div className="form-group"><label className="form-label">Day</label><input className="form-input" type="number" min={1} max={60} value={form.day} onChange={e => set('day', parseInt(e.target.value) || 1)} /></div>
        <div className="form-group"><label className="form-label">Start (HH:MM)</label><input className="form-input" value={form.start_time} onChange={e => set('start_time', e.target.value)} /></div>
        <div className="form-group"><label className="form-label">End (HH:MM)</label><input className="form-input" value={form.end_time} onChange={e => set('end_time', e.target.value)} /></div>
      </div>
      <div className="inline-edit-actions">
        <button className="btn-sm" onClick={onClose}>Cancel</button>
        <button className="btn-sm save" onClick={submit}>Add Event</button>
      </div>
    </div>
  )
}

// ── Main Page ─────────────────────────────────────────────────────────────────
export default function SchedulerPage() {
  const { activeEvent, eventId, eventName, schedulerState, setSchedulerState, refresh } = useEventConfig()

  const [check, setCheck] = useState({ conflicts: [], unreadable: [] })
  const events = Array.isArray(activeEvent?.schedule) ? activeEvent.schedule : []
  const [showAddForm, setShowAddForm] = useState(false)
  const [delayModal, setDelayModal]   = useState(null)
  const [delayMinutes, setDelayMinutes] = useState(0)
  const [delayLoading, setDelayLoading] = useState(false)

  // Convenience accessors into schedulerState
  const activeTab      = schedulerState.activeTab
  const delayResult    = schedulerState.delayResult

  const setActiveTab = (tab) => setSchedulerState(prev => ({ ...prev, activeTab: tab }))
  const setDelayResult = (val) => setSchedulerState(prev => ({ ...prev, delayResult: val }))

  useEffect(() => {
    if (!eventId) return
    api.get(`/api/events/${eventId}/conflicts`)
      .then(r => setCheck(r.data))
      .catch(err => toast.error(errorText(err, 'The schedule could not be checked for clashes.')))
  }, [eventId, activeEvent])

  /** Ask the server to change the schedule. The screen changes only after it has agreed. */
  const change = async (method, path, body, done) => {
    try {
      const { data } = await api.request({ method, url: `/api/events/${eventId}${path}`, data: body })
      setCheck({ conflicts: data.conflicts, unreadable: data.unreadable })
      await refresh()
      toast.success(done)
      return true
    } catch (err) {
      toast.error(errorText(err, 'The change was not saved.'))
      return false
    }
  }

  // Fix 4 — mount: restore changes history if context empty
  useEffect(() => {
    if (schedulerState.changes.length === 0) {
      api.get('/api/outputs/schedule-changes').then(res => {
        if (res.data?.changes?.length > 0) {
          setSchedulerState(prev => ({ ...prev, changes: res.data.changes }))
        }
      }).catch(() => {})
    }
  }, [])

  // ── Delay handler ────────────────────────────────────────────────────────
  const handleReportDelay = async () => {
    if (delayMinutes <= 0) return toast.error('Enter delay in minutes')
    setDelayLoading(true)
    try {
      const res = await api.post(`/api/events/${eventId}/sessions/${delayModal.id}/delay`, { minutes: delayMinutes })
      setDelayResult(res.data)
      setDelayModal(null)
    } catch (err) {
      toast.error(errorText(err, 'The delay could not be worked out.'))
    } finally {
      setDelayLoading(false)
    }
  }

  const handleApplyDelay = async () => {
    setDelayLoading(true)
    const { session_id, delay_minutes, version } = delayResult
    const saved = await change('post', `/sessions/${session_id}/delay/apply`, { minutes: delay_minutes, version }, 'New times saved')
    if (saved) setDelayResult({ ...delayResult, applied: true })
    setDelayLoading(false)
  }

  const handleCancelEvent = (ev) => {
    if (!window.confirm(`Mark “${ev.name}” as cancelled?`)) return
    change('post', `/sessions/${ev.id}/cancel`, undefined, 'Session cancelled')
  }

  return (
    <div className="page-body">
      <div className="page-header-card">
        <h1>Scheduler Agent</h1>
        <p>Detect conflicts · Report delays · Track live events</p>
        {eventName && <div style={{ marginTop: '12px', display: 'inline-block', background: 'rgba(74,144,255,0.1)', color: 'var(--blue)', padding: '4px 12px', borderRadius: '4px', fontSize: '13px', fontWeight: '600' }}>Active Data Source: {eventName}</div>}
      </div>

      {/* Tab switcher */}
      <div style={{ display: 'flex', gap: '0.75rem', marginBottom: '1.5rem' }}>
        <button style={activeTab === 'plan' ? tabActiveStyle : tabInactive} onClick={() => setActiveTab('plan')}>📋 Plan Schedule</button>
        <button style={activeTab === 'live' ? tabCyanActive : tabInactive} onClick={() => setActiveTab('live')}>📡 Live Tracking</button>
        <button style={activeTab === 'history' ? tabCyanActive : tabInactive} onClick={() => setActiveTab('history')}>📜 History</button>
      </div>

      {/* ══ TAB 1 — Plan ══════════════════════════════════════════════════════ */}
      {activeTab === 'plan' && (
        <div>
          {/* Parsed output */}
          <div className="agent-card">
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '12px' }}>
              <h3>Event Schedule {events.length > 0 && `(${events.length} events)`}</h3>
              {eventId && (
                <div style={{ display: 'flex', gap: '8px', alignItems: 'center' }}>
                  {!showAddForm && <button className="add-row-btn" style={{ width: 'auto', margin: 0 }} onClick={() => setShowAddForm(true)}>+ Add Event</button>}
                  <button className="btn-sm" style={{ whiteSpace: 'nowrap' }} onClick={() => { setActiveTab('live'); toast.success('Switched to Live Tracking') }}>→ Go Live</button>
                </div>
              )}
            </div>

            {(check.conflicts.length > 0 || check.unreadable.length > 0) && (
              <div style={{ borderLeft: '3px solid var(--red)', padding: '8px 12px', marginBottom: '12px', fontSize: '13px' }}>
                {check.conflicts.map((c, i) => <p key={`c${i}`}>{c.conflict_detail}</p>)}
                {check.unreadable.map((u, i) => <p key={`u${i}`}>{u.name} was not checked: {u.reason}.</p>)}
              </div>
            )}
            {showAddForm && <AddEventForm onAdd={(ev) => change('post', '/sessions', ev, 'Session added')} onClose={() => setShowAddForm(false)} />}
            <EventScheduleDisplay events={events} check={check} change={change} />
          </div>
        </div>
      )}

      {/* ══ TAB 2 — Live Tracking ════════════════════════════════════════════ */}
      {activeTab === 'live' && (
        <>
          {events.length === 0 ? (
            <div className="agent-card"><div className="empty-state">No schedule data available. Load events via the Event Setup page.</div></div>
          ) : (
            <>
              <p className="output-label" style={{ marginBottom: '8px' }}>Live Event Monitor</p>
              <p style={{ color: 'var(--text-muted)', fontSize: '0.85rem', marginBottom: '1.25rem' }}>
                Report a delay or cancel a session. You see the new times before anything is saved.
              </p>

              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(270px, 1fr))', gap: '1rem', marginBottom: '2rem' }}>
                {events.map((ev, idx) => {
                  const isCancelled = ev.status === 'cancelled'
                  return (
                    <div key={idx} style={{
                      background: 'var(--bg-card)',
                      border: isCancelled ? '1px solid rgba(255,82,82,0.4)' : '1px solid var(--border)',
                      borderRadius: '12px', padding: '1.25rem',
                      opacity: isCancelled ? 0.65 : 1
                    }}>
                      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '4px' }}>
                        <p style={{ fontWeight: 700, fontSize: '13px' }}>{ev.name}</p>
                        {isCancelled && <span style={{ background: 'rgba(255,82,82,0.15)', color: 'var(--red)', borderRadius: '20px', padding: '2px 8px', fontSize: '11px' }}>Cancelled</span>}
                      </div>
                      <p style={{ color: 'var(--text-muted)', fontSize: '12px' }}>Day {ev.day} · {ev.room}</p>
                      <p style={{ color: 'var(--cyan)', fontFamily: 'monospace', fontSize: '12px', marginBottom: '12px' }}>{timeRange(ev)}</p>
                      {!isCancelled && (
                        <div style={{ display: 'flex', gap: '8px' }}>
                          <button className="btn btn-sm edit" style={{ flex: 1 }} onClick={() => { setDelayModal(ev); setDelayMinutes(0); setDelayResult(null) }}>⏱ Delay</button>
                          <button className="btn btn-sm delete" style={{ flex: 1 }} onClick={() => handleCancelEvent(ev)}>✕ Cancel</button>
                        </div>
                      )}
                    </div>
                  )
                })}
              </div>

              {delayResult && (
                <div className="agent-card">
                  <h3>{delayResult.applied ? '✅ Saved' : '⏱ New times, not saved yet'} — {delayResult.delayed_event} (+{delayResult.delay_minutes} min)</h3>
                  {delayResult.changes.map(c => (
                    <div key={c.id} style={{ borderLeft: '3px solid var(--cyan)', paddingLeft: '1rem', margin: '0.75rem 0' }}>
                      <p style={{ fontWeight: 600 }}>{c.name}</p>
                      <p style={{ fontSize: '13px' }}>
                        {timeRange(c.before)} → <strong>{timeRange(c.after)}</strong>
                        {String(c.after.day) !== String(c.before.day ?? 1) && ` on day ${c.after.day}`}
                        {c.reason === 'room' && ' · same room'}{c.reason === 'speaker' && ' · same speaker'}
                      </p>
                    </div>
                  ))}
                  {delayResult.new_conflicts.map((c, i) => <p key={i} style={{ color: 'var(--red)' }}>⚠ New clash: {c.conflict_detail}</p>)}
                  {delayResult.unreadable.map((u, i) => <p key={i} style={{ color: 'var(--red)' }}>⚠ {u.name} was not checked: {u.reason}.</p>)}
                  <div style={{ background: 'var(--bg-input)', borderRadius: '10px', padding: '1rem', marginTop: '1rem' }}>
                    <p style={{ color: 'var(--cyan)', fontWeight: 700, fontSize: '12px', marginBottom: '4px' }}>AI advice</p>
                    <p style={{ lineHeight: 1.7 }}>{delayResult.advice || delayResult.advice_error}</p>
                  </div>
                  <div style={{ background: 'var(--bg-input)', borderRadius: '10px', padding: '1rem', marginTop: '1rem' }}>
                    <p style={{ fontWeight: 700, fontSize: '12px', marginBottom: '4px' }}>Notification text (not sent)</p>
                    <p style={{ fontSize: '13px', lineHeight: 1.6 }}>{delayResult.notification_message}</p>
                  </div>
                  {!delayResult.applied && (
                    <div className="modal-actions" style={{ marginTop: '1rem' }}>
                      <button className="btn btn-cancel" onClick={() => setDelayResult(null)}>Discard</button>
                      <button className="btn btn-approve" onClick={handleApplyDelay} disabled={delayLoading}>
                        {delayLoading ? 'Saving…' : 'Save these times'}
                      </button>
                    </div>
                  )}
                </div>
              )}
            </>
          )}
        </>
      )}

      {/* ══ Delay Modal ══ */}
      {delayModal && (
        <div className="modal-overlay">
          <div className="modal-card" style={{ maxWidth: '420px' }}>
            <h2>⏱ Report Delay</h2>
            <p style={{ color: 'var(--text-muted)', fontSize: '14px', marginBottom: '1rem' }}>{delayModal.name} · Day {delayModal.day} · {delayModal.room}</p>
            <div className="form-group">
              <label className="form-label">How many minutes did it run over?</label>
              <input type="number" className="form-input" min={1} max={720} value={delayMinutes} onChange={e => setDelayMinutes(parseInt(e.target.value) || 0)} />
            </div>
            <div className="modal-actions">
              <button className="btn btn-cancel" onClick={() => setDelayModal(null)}>Cancel</button>
              <button className="btn btn-primary" onClick={handleReportDelay} disabled={delayLoading || delayMinutes <= 0}>
                {delayLoading ? 'Working it out…' : 'Show new times'}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* ══ TAB 3 — History ═══════════════════════════════════════════════════ */}
      {activeTab === 'history' && <ScheduleHistoryPanel schedulerState={schedulerState} setSchedulerState={setSchedulerState} />}
    </div>
  )
}

function ScheduleHistoryPanel({ schedulerState, setSchedulerState }) {
  const [loading, setLoading] = useState(schedulerState.changes.length === 0)

  useEffect(() => {
    // Always refresh from the server when the History tab mounts
    api.get('/api/outputs/schedule-changes')
      .then(r => {
        const changes = r.data.changes || []
        setSchedulerState(prev => ({ ...prev, changes }))
      })
      .catch(() => {})
      .finally(() => setLoading(false))
  }, [])

  const changes = schedulerState.changes

  if (loading) return <div className="output-terminal" style={{ padding: 24, textAlign: 'center', color: 'var(--text-muted)' }}>Loading history…</div>
  if (!changes.length) return <div className="output-terminal" style={{ padding: 24, textAlign: 'center', color: 'var(--text-muted)' }}>No schedule changes yet. Use the Swarm Chat to report delays or cancellations.</div>
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
      {changes.map((c, i) => (
        <div key={i} className="history-card">
          <div className="history-meta">
            {new Date(c.timestamp).toLocaleString()} — <em>{c.trigger?.slice(0, 80)}</em>
          </div>
          <div className="history-body">
            <ul style={{ margin: 0, paddingLeft: 18 }}>
              {(c.changes || []).map((ch, j) => <li key={j}>{ch}</li>)}
            </ul>
          </div>
        </div>
      ))}
    </div>
  )
}
