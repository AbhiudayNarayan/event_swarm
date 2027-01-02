import React, { useEffect, useState } from 'react'
import { toast } from 'react-hot-toast'
import { api, errorText } from '../api'

const STATE_TEXT = {
  pending: 'Not sent yet',
  attempting: 'Sending…',
  sent: '✓ Sent',
  failed: '✗ Failed',
  unknown: '? Unknown',
}
const STATE_COLOUR = { sent: 'var(--green)', failed: 'var(--red)', unknown: '#f59e0b' }

/** One batch of emails: who gets what, approval, and what really happened to each one. */
export default function EmailBatch({ initial, startOpen = false }) {
  const [batch, setBatch] = useState(initial)
  const [open, setOpen] = useState(startOpen)
  const [busy, setBusy] = useState(false)
  const url = `/api/email/batches/${batch.batch_id}`

  useEffect(() => {
    if (batch.status !== 'sending') return
    const timer = setInterval(() => {
      api.get(url).then(r => setBatch(r.data)).catch(err => toast.error(errorText(err)))
    }, 2000)
    return () => clearInterval(timer)
  }, [batch.status, url])

  const act = async (path, body) => {
    setBusy(true)
    try {
      setBatch((await api.post(`${url}/${path}`, body)).data)
    } catch (err) {
      toast.error(errorText(err, 'That did not work. Nothing more was sent.'))
    } finally {
      setBusy(false)
    }
  }

  const { counts, total, first_names: names, notes, recipients, status } = batch
  const toRetry = counts.failed + (status === 'interrupted' ? counts.pending : 0)
  const results = ['sent', 'failed', 'unknown', 'attempting', 'pending'].filter(s => counts[s] > 0)

  return (
    <div className="agent-card" style={{ marginTop: '12px', padding: '16px' }}>
      <p style={{ fontWeight: 600 }}>{batch.subject}</p>
      <p style={{ fontSize: '13px', margin: '4px 0' }}>
        <strong>{total}</strong> {total === 1 ? 'person' : 'people'}: {names.join(', ')}{total > names.length && ` and ${total - names.length} more`}
      </p>
      {notes.map((note, i) => <p key={i} style={{ fontSize: '12px', color: '#f59e0b' }}>⚠ {note}</p>)}

      {status !== 'draft' && (
        <p role="status" style={{ fontSize: '13px', margin: '8px 0' }}>
          {status === 'sending' && 'Sending… '}
          {status === 'interrupted' && 'The app stopped while sending. '}
          {results.map(s => (
            <span key={s} style={{ color: STATE_COLOUR[s], marginRight: '12px' }}>{counts[s]} {STATE_TEXT[s].replace(/^\W+/, '').toLowerCase()}</span>
          ))}
        </p>
      )}

      <button className="chat-expand-btn" onClick={() => setOpen(!open)}>
        {open ? '▲ Hide emails' : `▼ Read ${total === 1 ? 'the email' : `all ${total} emails`}`}
      </button>
      {open && (
        <div style={{ maxHeight: '380px', overflowY: 'auto', marginTop: '8px' }}>
          {recipients.map(person => (
            <div key={person.email} style={{ background: 'var(--bg-input)', borderRadius: '10px', padding: '12px', marginBottom: '8px' }}>
              <p style={{ fontWeight: 600 }}>{person.name} <span style={{ color: 'var(--text-muted)', fontWeight: 400, fontSize: '12px' }}>{person.email}</span></p>
              {status !== 'draft' && (
                <p style={{ fontSize: '12px', color: STATE_COLOUR[person.state] }}>
                  {STATE_TEXT[person.state]}{person.at && person.state === 'sent' && ` ${new Date(person.at).toLocaleString()}`}{person.error && ` — ${person.error}`}
                </p>
              )}
              {person.state === 'unknown' && status !== 'sending' && (
                <p style={{ fontSize: '12px', display: 'flex', gap: '8px', alignItems: 'center' }}>
                  Did it arrive?
                  <button className="btn-sm" disabled={busy} onClick={() => act('decide', { email: person.email, state: 'sent' })}>Yes</button>
                  <button className="btn-sm" disabled={busy} onClick={() => act('decide', { email: person.email, state: 'failed' })}>No, allow sending again</button>
                </p>
              )}
              <p style={{ fontSize: '13px', whiteSpace: 'pre-wrap', lineHeight: 1.6, marginTop: '6px' }}>{person.body}</p>
            </div>
          ))}
        </div>
      )}

      {status === 'draft' && (
        <button className="btn btn-approve" style={{ marginTop: '12px' }} disabled={busy} onClick={() => act('approve')}>
          {busy ? 'Sending…' : `Approve and send to ${total} ${total === 1 ? 'person' : 'people'}`}
        </button>
      )}
      {status !== 'draft' && status !== 'sending' && toRetry > 0 && (
        <button className="btn btn-primary" style={{ marginTop: '12px' }} disabled={busy} onClick={() => act('retry')}>
          {busy ? 'Sending…' : `Send again to ${toRetry}`}
        </button>
      )}
    </div>
  )
}
