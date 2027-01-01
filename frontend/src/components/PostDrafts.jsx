import React, { useState } from 'react'
import { toast } from 'react-hot-toast'
import { api, errorText } from '../api'
import { NETWORKS, postLength } from '../posts'

/** Drafts for each network. They are copied by hand: this app is not connected to any network. */
export default function PostDrafts({ posts, runId, initiallyApproved = false }) {
  const [approved, setApproved] = useState(initiallyApproved)

  const approve = async () => {
    try {
      await api.post('/api/swarm/approve-post', { run_id: runId })
      setApproved(true)
    } catch (err) {
      toast.error(errorText(err, 'The draft was not approved.'))
    }
  }

  const copy = async (text) => {
    try {
      await navigator.clipboard.writeText(text)
      toast.success('Copied')
    } catch {
      toast.error('The browser did not allow copying. Select the text instead.')
    }
  }

  return (
    <div style={{ marginTop: '12px' }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '12px', marginBottom: '12px' }}>
        <span className="badge">{approved ? 'Approved, not posted' : 'Draft, not posted'}</span>
        {runId && !approved && <button className="btn-sm save" onClick={approve}>Approve</button>}
      </div>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '12px' }}>
        {Object.entries(NETWORKS).filter(([key]) => posts[key]).map(([key, network]) => {
          const length = postLength(key, posts[key])
          const tooLong = length > network.limit
          return (
            <div key={key} style={{ background: 'var(--bg-card)', padding: '12px', borderRadius: '8px', border: '1px solid var(--border)' }}>
              <p style={{ fontWeight: 600, fontSize: '12px', marginBottom: '8px' }}>{network.name}</p>
              <p style={{ fontSize: '13px', whiteSpace: 'pre-wrap', maxHeight: '160px', overflow: 'auto' }}>{posts[key]}</p>
              <p style={{ fontSize: '12px', margin: '8px 0', color: tooLong ? 'var(--red)' : 'var(--text-muted)' }}>
                {length} of {network.limit} characters{tooLong && `: ${length - network.limit} too many`}
              </p>
              <div style={{ display: 'flex', gap: '8px' }}>
                <button className="btn-sm" onClick={() => copy(posts[key])}>Copy</button>
                <a className="btn-sm" href={network.url} target="_blank" rel="noreferrer">Open {network.name}</a>
              </div>
            </div>
          )
        })}
      </div>
    </div>
  )
}
