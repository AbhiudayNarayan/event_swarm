import React, { useState, useEffect } from 'react'
import { api, errorText } from '../api'
import PostDrafts from '../components/PostDrafts'
import { StatusBadge } from '../shared'
import { toast } from 'react-hot-toast'
import { useEventConfig } from '../EventContext'

function SavedDrafts() {
  const [posts, setPosts] = useState([])
  const [loading, setLoading] = useState(true)
  const [problem, setProblem] = useState('')

  useEffect(() => {
    api.get('/api/outputs/posts')
      .then(r => setPosts(r.data.posts || []))
      .catch(err => setProblem(errorText(err, 'The drafts could not be loaded.')))
      .finally(() => setLoading(false))
  }, [])

  const note = loading ? 'Loading drafts…' : problem || (!posts.length && 'No drafts yet. Ask for a post in the Swarm chat.')
  if (note) return <div className="output-terminal" style={{ padding: 24, textAlign: 'center', color: 'var(--text-muted)' }}>{note}</div>

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      {posts.map(p => (
        <div key={p.run_id} className="history-card">
          <div className="history-meta">{new Date(p.timestamp).toLocaleString()} — <em>{p.triggered_by?.slice(0, 60)}</em></div>
          <PostDrafts posts={p.posts || {}} runId={p.run_id} initiallyApproved={Boolean(p.approved)} />
        </div>
      ))}
    </div>
  )
}

export default function ContentPage() {
  const { eventId, isLoading } = useEventConfig()
  return isLoading && !eventId ? null : <ContentWorkspace key={eventId} />
}

function ContentWorkspace() {
  const { activeEvent } = useEventConfig()
  const [tab, setTab] = useState('generate')
  const [eventName, setEventName] = useState(activeEvent?.event_name || '')
  const [description, setDescription] = useState(activeEvent?.description || '')
  const [audience, setAudience] = useState(activeEvent?.target_audience || '')
  const [status, setStatus] = useState('idle')
  const [results, setResults] = useState(null)

  const handleGenerate = async () => {
    if (!eventName || !description) return toast.error('Fill required fields')
    setStatus('running')
    setResults(null)
    try {
      const payload = { event_name: eventName, raw_text: description, target_audience: audience }
      const response = await api.post('/api/content', payload)
      setResults(response.data)
      setStatus('done')
      toast.success('Content Generated')
    } catch (err) {
      setStatus('error')
      toast.error(errorText(err, 'The posts could not be written.'))
    }
  }

  return (
    <div>
      <div className="page-header-card">
        <div>
          <h2 className="page-header">Content Strategist</h2>
          <p className="page-subtitle" style={{ margin: 0 }}>Create compelling copy tailored to your audience.</p>
        </div>
        <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'flex-end', gap: '8px' }}>
          <StatusBadge status={status} />
        </div>
      </div>

      <div className="tab-row">
        <button className={`tab-btn ${tab === 'generate' ? 'active' : ''}`} onClick={() => setTab('generate')}>Generate</button>
        <button className={`tab-btn ${tab === 'analytics' ? 'active' : ''}`} onClick={() => setTab('analytics')}>Saved drafts</button>
      </div>

      {tab === 'generate' ? (
        <>
          {activeEvent && <div className="prefill-banner">✓ Pre-filled from your Event Setup — edit if needed</div>}
          <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0,1fr) minmax(0,1.2fr)', gap: '32px' }}>
            <div className="agent-card" style={{ height: 'fit-content' }}>
              <div className="form-group">
                <label className="form-label">Event Name</label>
                <input className="form-input" value={eventName} onChange={e => setEventName(e.target.value)} placeholder="e.g. Neurathon '26" />
              </div>
              <div className="form-group">
                <label className="form-label">Target Audience</label>
                <input className="form-input" value={audience} onChange={e => setAudience(e.target.value)} placeholder="e.g. AI Researchers, Developers" />
              </div>
              <div className="form-group">
                <label className="form-label">Event Description & Brief</label>
                <textarea className="form-textarea" value={description} onChange={e => setDescription(e.target.value)} placeholder="Provide key details, dates, and selling points..." />
              </div>
              <button className="btn-primary" style={{ width: '100%', marginTop: '8px' }} onClick={handleGenerate} disabled={status === 'running'}>
                <span className="material-symbols-outlined">play_arrow</span>
                {status === 'running' ? 'Generating...' : 'Generate Content'}
              </button>
            </div>
            <div>
              <h3 className="section-title">Generation Results</h3>
              {results ? (
                <>
                  <PostDrafts posts={results} />
                  {results.posting_schedule && (
                    <div className="output-terminal" style={{ marginTop: '12px' }}>
                      <p style={{ fontWeight: 600, fontSize: '12px', marginBottom: '8px' }}>Suggested times</p>
                      <pre style={{ whiteSpace: 'pre-wrap', margin: 0, fontFamily: 'inherit', fontSize: '13px' }}>
                        {typeof results.posting_schedule === 'object' ? Object.entries(results.posting_schedule).map(([k, v]) => `${k}: ${Array.isArray(v) ? v.join(', ') : typeof v === 'object' ? JSON.stringify(v) : v}`).join('\n') : results.posting_schedule}
                      </pre>
                    </div>
                  )}
                </>
              ) : (
                <div className="output-terminal" style={{ height: '100%', minHeight: '300px', display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'var(--text-muted)' }}>
                  {status === 'running' ? 'Running agent...' : 'Awaiting input payload...'}
                </div>
              )}
            </div>
          </div>
        </>
      ) : (
        <SavedDrafts />
      )}
    </div>
  )
}
