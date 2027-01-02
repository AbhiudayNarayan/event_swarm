import React, { useState, useEffect, useRef } from 'react'
import { api, errorText } from '../api'
import EmailBatch from '../components/EmailBatch'
import { toCsv } from '../csv'
import { toast } from 'react-hot-toast'
import { useEventConfig } from '../EventContext'

// ── Role badge color map ──────────────────────────────────────────────────────
const ROLE_BADGE = {
  participant: 'badge-running',
  mentor:      'badge-done',
  judge:       'badge-error',
  speaker:     'badge-idle',
  volunteer:   'badge-idle',
}

// ── ParticipantTable ──────────────────────────────────────────────────────────
function ParticipantTable({ participants, setParticipants }) {
  const [editingIdx, setEditingIdx] = useState(null)
  const [draft, setDraft] = useState({})
  const set = (k, v) => setDraft(p => ({ ...p, [k]: v }))

  const saveEdit = () => {
    const updated = prev => prev.map((p, i) => i === editingIdx ? draft : p)
    setParticipants(prev => updated(prev))
    setEditingIdx(null)
    toast.success('Participant updated')
  }
  const deleteRow = (idx) => {
    if (!window.confirm('Remove this participant?')) return
    setParticipants(prev => prev.filter((_, i) => i !== idx))
  }

  if (!participants.length) return <div className="empty-state">No participants loaded yet.</div>

  return (
    <div style={{ overflowX: 'auto' }}>
      <table className="data-table">
        <thead>
          <tr>
            <th>Name</th><th>Email</th><th>Role</th><th>Team</th><th>College</th><th>Actions</th>
          </tr>
        </thead>
        <tbody>
          {participants.map((p, idx) => (
            <tr key={idx}>
              {editingIdx === idx ? (
                <>
                  <td><input className="form-input" style={{ padding: '4px 8px', fontSize: '12px' }} value={draft.name || ''} onChange={e => set('name', e.target.value)} /></td>
                  <td><input className="form-input" style={{ padding: '4px 8px', fontSize: '12px' }} value={draft.email || ''} onChange={e => set('email', e.target.value)} /></td>
                  <td>
                    <select className="form-input" style={{ padding: '4px 8px', fontSize: '12px' }} value={draft.role || ''} onChange={e => set('role', e.target.value)}>
                      <option value="participant">participant</option>
                      <option value="mentor">mentor</option>
                      <option value="judge">judge</option>
                      <option value="speaker">speaker</option>
                      <option value="volunteer">volunteer</option>
                    </select>
                  </td>
                  <td><input className="form-input" style={{ padding: '4px 8px', fontSize: '12px' }} value={draft.team_name || ''} onChange={e => set('team_name', e.target.value)} /></td>
                  <td><input className="form-input" style={{ padding: '4px 8px', fontSize: '12px' }} value={draft.college || ''} onChange={e => set('college', e.target.value)} /></td>
                  <td>
                    <div className="data-row-actions">
                      <button className="btn-sm" onClick={() => setEditingIdx(null)}>✕</button>
                      <button className="btn-sm save" onClick={saveEdit}>✓</button>
                    </div>
                  </td>
                </>
              ) : (
                <>
                  <td style={{ fontWeight: 600 }}>{p.name}</td>
                  <td style={{ color: 'var(--text-muted)', fontSize: '12px' }}>{p.email}</td>
                  <td><span className={`badge ${ROLE_BADGE[p.role] || 'badge-idle'}`}>{p.role}</span></td>
                  <td>{p.team_name}</td>
                  <td style={{ color: 'var(--text-muted)', fontSize: '12px' }}>{p.college}</td>
                  <td>
                    <div className="data-row-actions">
                      <button className="btn-sm edit" onClick={() => { setEditingIdx(idx); setDraft({ ...p }) }}>Edit</button>
                      <button className="btn-sm delete" onClick={() => deleteRow(idx)}>Del</button>
                    </div>
                  </td>
                </>
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

// ── AddParticipantForm ────────────────────────────────────────────────────────
function AddParticipantForm({ onAdd, onClose }) {
  const [form, setForm] = useState({ name: '', email: '', role: 'participant', team_name: '', college: '' })
  const set = (k, v) => setForm(p => ({ ...p, [k]: v }))
  const submit = () => {
    if (!form.name || !form.email) return toast.error('Name and email are required')
    onAdd(form)
    onClose()
  }
  return (
    <div className="inline-edit-form" style={{ marginBottom: '12px' }}>
      <p style={{ fontWeight: 700, fontSize: '13px', color: 'var(--blue)' }}>+ Add Participant</p>
      <div className="form-row-inline">
        <div className="form-group"><label className="form-label">Name *</label><input className="form-input" value={form.name} onChange={e => set('name', e.target.value)} /></div>
        <div className="form-group"><label className="form-label">Email *</label><input className="form-input" value={form.email} onChange={e => set('email', e.target.value)} /></div>
        <div className="form-group">
          <label className="form-label">Role</label>
          <select className="form-input" value={form.role} onChange={e => set('role', e.target.value)}>
            <option>participant</option><option>mentor</option><option>judge</option><option>speaker</option><option>volunteer</option>
          </select>
        </div>
        <div className="form-group"><label className="form-label">Team</label><input className="form-input" value={form.team_name} onChange={e => set('team_name', e.target.value)} /></div>
        <div className="form-group"><label className="form-label">College</label><input className="form-input" value={form.college} onChange={e => set('college', e.target.value)} /></div>
      </div>
      <div className="inline-edit-actions">
        <button className="btn-sm" onClick={onClose}>Cancel</button>
        <button className="btn-sm save" onClick={submit}>Add</button>
      </div>
    </div>
  )
}

// ── Main Page ─────────────────────────────────────────────────────────────────
export default function EmailPage() {
  const { eventId, isLoading } = useEventConfig()
  // A new event means a new page, so no draft or template is carried over.
  return isLoading && !eventId ? null : <EmailWorkspace key={eventId} />
}

function EmailWorkspace() {
  const { activeEvent, eventId, eventName, participants, setParticipants } = useEventConfig()
  const debounceRef = useRef(null)
  const [showAddForm, setShowAddForm] = useState(false)
  const [activeTab, setActiveTab] = useState('compose')
  const [template, setTemplate] = useState(activeEvent?.email_template ||
    "Hi {name},\n\nWe're excited to have you with us as a {role}. Your team {team_name} has been registered.\n\nLooking forward to seeing you!\n\nBest regards,\nThe Organizing Team"
  )
  const [genLoading, setGenLoading] = useState(false)
  const [result, setResult] = useState(null)

  // Debounced auto-save participants to MongoDB
  const saveParticipants = (list) => {
    if (debounceRef.current) clearTimeout(debounceRef.current)
    debounceRef.current = setTimeout(async () => {
      try {
        await api.post('/api/participants/save', { event_id: eventId, participants: list })
        toast.success('Participants saved')
      } catch (err) {
        toast.error(errorText(err, 'The participants were not saved.'))
      }
    }, 500)
  }

  // Wrap setParticipants to also trigger debounced save
  const updateParticipants = (updater) => {
    setParticipants(prev => {
      const next = typeof updater === 'function' ? updater(prev) : updater
      saveParticipants(next)
      return next
    })
  }

  // ── Generate emails ───────────────────────────────────────────────────────
  const handleGenerate = async () => {
    if (participants.length === 0) return toast.error('No participants available. Add them in Event Settings first.')
    if (!template.trim()) return toast.error('Enter an email template')
    setGenLoading(true)
    setResult(null)
    try {
      const columns = ['name', 'email', 'role', 'team_name', 'college']
      const csv = toCsv([columns, ...participants.map(p => columns.map(column => p[column] || ''))])
      const formData = new FormData()
      formData.append('file', new Blob([csv], { type: 'text/csv' }), 'participants.csv')
      formData.append('template', template)
      setResult((await api.post('/api/email', formData)).data)
      toast.success('Drafts are ready to read')
    } catch (err) {
      toast.error(errorText(err, 'The emails could not be drafted.'))
    } finally {
      setGenLoading(false)
    }
  }

  return (
    <div className="page-body">
      <div className="page-header-card">
        <h1>Email Agent</h1>
        <p>AI personalizes emails per role · Human approval required before send</p>
        {eventName && <div style={{ marginTop: '12px', display: 'inline-block', background: 'rgba(74,144,255,0.1)', color: 'var(--blue)', padding: '4px 12px', borderRadius: '4px', fontSize: '13px', fontWeight: '600' }}>Active Data Source: {eventName}</div>}
      </div>

      <div className="tab-row">
        <button className={`tab-btn ${activeTab === 'compose' ? 'active' : ''}`} onClick={() => setActiveTab('compose')}>Compose</button>
        <button className={`tab-btn ${activeTab === 'history' ? 'active' : ''}`} onClick={() => setActiveTab('history')}>History</button>
      </div>

      {activeTab === 'compose' ? (
      <>
      <div style={{ display: 'flex', gap: '1.5rem', alignItems: 'flex-start' }}>
        {/* LEFT — Participant list */}
        <div className="agent-card" style={{ flex: 1 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '12px' }}>
            <h3>Participant List {participants.length > 0 ? `(${participants.length})` : ''}</h3>
          </div>

          {participants.length === 0 ? (
            <div className="empty-state">No participants yet.</div>
          ) : (
              <ParticipantTable participants={participants} setParticipants={updateParticipants} />
          )}
          {eventId && (
            <>
              {showAddForm && <AddParticipantForm onAdd={p => updateParticipants(prev => [...prev, p])} onClose={() => setShowAddForm(false)} />}
              {!showAddForm && <button className="add-row-btn" onClick={() => setShowAddForm(true)}>+ Add Participant</button>}
            </>
          )}

          {/* Template */}
          <div className="form-group" style={{ marginTop: '20px' }}>
            <label className="form-label">Email Template</label>
            <p style={{ fontSize: '11px', color: 'var(--text-muted)', marginBottom: '6px' }}>Use {'{'+'name}'}, {'{'+'role}'}, {'{'+'team_name}'} as placeholders</p>
            <textarea className="form-textarea" rows={7} value={template} onChange={e => setTemplate(e.target.value)} />
          </div>

          <button className="btn btn-primary" style={{ width: '100%' }} onClick={handleGenerate} disabled={genLoading || participants.length === 0}>
            {genLoading ? '⏳ Generating personalized emails...' : `✉️ Generate Emails (${participants.length})`}
          </button>
        </div>

        {/* RIGHT — Preview */}
        <div className="agent-card" style={{ flex: 1.4 }}>
          <h3>Email Preview</h3>
          {genLoading ? (
            <div className="spinner" style={{ margin: '40px auto' }} />
          ) : !result ? (
            <div className="empty-state">Load participants and click Generate to preview personalized emails</div>
          ) : (
            <>
              <div style={{ display: 'flex', gap: '1rem', marginBottom: '1rem', flexWrap: 'wrap' }}>
                {Object.entries(result.role_counts).filter(([, count]) => count > 0).map(([role, count]) => (
                  <div className="metric-card" key={role}><div className="metric-value">{count}</div><div className="metric-label">{role}s</div></div>
                ))}
              </div>
              <EmailBatch key={result.batch_id} initial={result} startOpen />
            </>
          )}
        </div>
    </div>

      </>) : (
        <EmailHistoryPanel />
      )}
    </div>
  )
}

function EmailHistoryPanel() {
  const [drafts, setDrafts] = useState([])
  const [loading, setLoading] = useState(true)
  useEffect(() => {
    api.get('/api/outputs/email-drafts')
      .then(r => setDrafts(r.data.drafts || []))
      .catch(err => toast.error(errorText(err, 'The history could not be loaded.')))
      .finally(() => setLoading(false))
  }, [])
  if (loading) return <div className="output-terminal" style={{ padding: 24, textAlign: 'center', color: 'var(--text-muted)' }}>Loading history…</div>
  if (!drafts.length) return <div className="output-terminal" style={{ padding: 24, textAlign: 'center', color: 'var(--text-muted)' }}>No email drafts yet. Use the Swarm Chat to draft emails.</div>
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
      {drafts.map((d, i) => (
        <div key={d.batch_id || i} className="history-card">
          <div className="history-meta">{new Date(d.timestamp).toLocaleString()} — <em>{d.trigger?.slice(0, 60)}</em></div>
          {d.batch_id ? <EmailBatch initial={d} /> : (
            <div className="history-body">
              <p><strong>{d.subject}</strong> ({d.total} people)</p>
              <p style={{ color: '#f59e0b' }}>An older version drafted this and did not record whether it was sent.</p>
            </div>
          )}
        </div>
      ))}
    </div>
  )
}
