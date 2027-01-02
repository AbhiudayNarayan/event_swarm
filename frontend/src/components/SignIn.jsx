import React, { useState } from 'react'
import { api, errorText, saveToken } from '../api'

export default function SignIn({ onSignedIn }) {
  const [token, setToken] = useState('')
  const [problem, setProblem] = useState('')
  const [checking, setChecking] = useState(false)

  const submit = async (e) => {
    e.preventDefault()
    setChecking(true)
    setProblem('')
    try {
      await api.get('/api/events', { headers: { Authorization: `Bearer ${token.trim()}` } })
      saveToken(token.trim())
      onSignedIn()
    } catch (error) {
      setProblem(error.response?.status === 401 ? 'That password is not right.' : errorText(error))
    } finally {
      setChecking(false)
    }
  }

  return (
    <div style={{ minHeight: '100vh', display: 'grid', placeItems: 'center', padding: '24px' }}>
      <form className="agent-card" style={{ width: '100%', maxWidth: '380px' }} onSubmit={submit}>
        <h1 style={{ fontSize: '22px', marginBottom: '8px' }}>EL Swarm</h1>
        <p className="page-subtitle" style={{ marginBottom: '20px' }}>Enter the organiser password to continue.</p>
        <div className="form-group">
          <label className="form-label" htmlFor="token">Password</label>
          <input id="token" type="password" className="form-input" autoComplete="current-password" autoFocus
            value={token} onChange={e => setToken(e.target.value)} />
        </div>
        {problem && <p role="alert" style={{ color: 'var(--red)', fontSize: '13px', marginBottom: '12px' }}>{problem}</p>}
        <button className="btn btn-primary" style={{ width: '100%' }} disabled={!token.trim() || checking}>
          {checking ? 'Checking…' : 'Sign in'}
        </button>
      </form>
    </div>
  )
}
