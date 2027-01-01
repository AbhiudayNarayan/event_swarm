import React, { useState, useRef, useEffect } from 'react'
import { toast } from 'react-hot-toast'
import { api, errorText } from '../api'
import EmailBatch from '../components/EmailBatch'
import PostDrafts from '../components/PostDrafts'
import ReactMarkdown from 'react-markdown'
import { useEventConfig } from '../EventContext'

// ── Constants ───────────────────────────────────────────────────────────────
const AGENT_META = {
  scheduler_agent: { icon: '📅', label: 'Scheduler Agent' },
  content_agent:   { icon: '🎨', label: 'Content Agent' },
  email_agent:     { icon: '📧', label: 'Email Agent' },
  budget_agent:    { icon: '💰', label: 'Budget Agent' },
  logistics_agent: { icon: '📦', label: 'Logistics Agent' },
}

// ── Main Component ──────────────────────────────────────────────────────────
export default function SwarmPage() {
  const textareaRef = useRef(null)
  const chatEndRef = useRef(null)
  const { eventName, swarmEvents, setSwarmEvents, refresh } = useEventConfig()

  const [messages, setMessages]       = useState([])
  const [input, setInput]             = useState('')
  const [thinking, setThinking]       = useState(false)
  const [ctxStatus, setCtxStatus]     = useState(null)
  const [expandedIds, setExpandedIds] = useState({})
  const [isListening, setIsListening] = useState(false)

  // ── Scroll to bottom whenever messages change ────────────────────────────
  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, thinking])

  // ── Load persisted chat history from MongoDB on mount ────────────────────
  useEffect(() => {
    api.get('/api/outputs/chat-history')
      .then(r => {
        const history = r.data.history || []
        if (history.length > 0) {
          const loaded = history.map((h, i) => ({
            id: i,
            role: h.role,
            text: h.content,
          }))
          setMessages(loaded)
        }
      })
      .catch(err => toast.error(errorText(err, 'The chat history could not be loaded.')))
  }, [])

  // ── Fetch context status on mount ────────────────────────────────────────
  useEffect(() => {
    api.get('/api/setup/context/status', { params: { event_name: eventName } })
      .then(r => setCtxStatus(r.data))
      .catch(() => setCtxStatus({ loaded: false }))
  }, [eventName])

  // ── Auto-resize textarea ─────────────────────────────────────────────────
  const handleInputChange = (e) => {
    setInput(e.target.value)
    e.target.style.height = 'auto'
    e.target.style.height = Math.min(e.target.scrollHeight, 120) + 'px'
  }

  const startVoice = () => {
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SR) { toast.error('Voice not supported in this browser'); return; }
    const recognition = new SR();
    recognition.lang = 'en-US';
    recognition.interimResults = false;
    setIsListening(true);
    recognition.start();
    recognition.onresult = (e) => {
      const transcript = e.results[0][0].transcript;
      setInput(prev => prev + transcript);
      setIsListening(false);
    };
    recognition.onerror = () => setIsListening(false);
    recognition.onend = () => setIsListening(false);
  };


  const sendMessage = async (text) => {
    const msg = text.trim()
    if (!msg || thinking) return

    const userMsg = { id: Date.now(), role: 'user', text: msg }
    setMessages(prev => [...prev, userMsg])
    setInput('')
    if (textareaRef.current) {
      textareaRef.current.style.height = '48px'
    }
    setThinking(true)

    // Build history for API (last 10 turns)
    const history = messages.slice(-10).map(m => ({
      role: m.role === 'user' ? 'user' : 'assistant',
      content: m.text,
    }))

    const payload = {
      message: msg,
      event_name: eventName || 'default',
      history
    }
    
    try {
      const res = await api.post('/api/swarm/chat', payload)
      const data = res.data
      const botMsg = {
        id: Date.now() + 1,
        role: 'bot',
        text: data.display_message || data.understood || 'The server sent an empty answer.',
        data,
      }
      setMessages(prev => [...prev, botMsg])
      if (data.agents_fired?.includes('scheduler_agent')) refresh()
    } catch (err) {
      setMessages(prev => [...prev, {
        id: Date.now() + 1,
        role: 'bot',
        text: `❌ ${errorText(err)}`,
        data: null,
      }])
    } finally {
      setThinking(false)
    }
  }

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      sendMessage(input)
    }
  }

  const toggleExpand = (id) => {
    setExpandedIds(prev => ({ ...prev, [id]: !prev[id] }))
  }

  // ── Render ───────────────────────────────────────────────────────────────
  return (
    <div>
      {/* Page header */}
      <div className="page-header-card">
        <div>
          <h2 className="page-header">💬 Swarm Orchestrator</h2>
          <p className="page-subtitle" style={{ margin: 0 }}>
            Say what happened. You approve every email before it is sent.
          </p>
        </div>
      </div>

      <div className="chat-outer">
        {/* ── Context bar ── */}
        <ContextBar 
          eventName={eventName} 
          status={ctxStatus} 
          onClear={() => {
            setMessages([])
            setSwarmEvents([])
          }}
          hasMessages={messages.length > 0}
        />

        {/* ── Messages ── */}
        <div className="chat-window">
          {messages.length === 0 && !thinking ? (
            <EmptyState />
          ) : (
            messages.map(msg =>
              msg.role === 'user'
                ? <UserBubble key={msg.id} text={msg.text} />
                : <BotBubble
                    key={msg.id}
                    msg={msg}
                    expanded={expandedIds[msg.id]}
                    onToggleExpand={() => toggleExpand(msg.id)}
                  />
            )
          )}

          {/* Typing indicator */}
          {thinking && (
            <div className="chat-bubble-wrap">
              <div className="chat-avatar">🤖</div>
              <div className="chat-bubble bot" style={{ padding: '14px 18px' }}>
                <div className="typing-dots">
                  <span /><span /><span />
                </div>
              </div>
            </div>
          )}
          <div ref={chatEndRef} />
        </div>

        {/* ── Suggestion chips (visible only when chat is empty) ── */}
        {messages.length === 0 && (
          <div style={{display:'flex', flexWrap:'wrap', gap:'8px', padding:'0 24px 12px'}}>
            {[
              "Delay opening keynote by 20 mins and notify participants",
              "Generate a sponsor announcement post and email everyone",
              "What is the current event schedule?",
              "Give me a full event status report"
            ].map(chip => (
              <button key={chip} className="btn"
                style={{borderRadius:'20px', fontSize:'12px', padding:'5px 14px', background:'var(--bg-card)', border:'1px solid var(--border)'}}
                onClick={() => sendMessage(chip)}>
                {chip}
              </button>
            ))}
          </div>
        )}

        {/* ── Input bar ── */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', padding: '0 24px 24px' }}>
          <div className="chat-input-bar" style={{ margin: 0, padding: 0 }}>
            <textarea
              ref={textareaRef}
              value={input}
              onChange={handleInputChange}
              onKeyDown={handleKeyDown}
              placeholder={
                ctxStatus?.loaded
                  ? 'Type a command… (Enter to send, Shift+Enter for newline)'
                  : 'Create or activate an event first…'
              }
              disabled={thinking}
              rows={1}
            />
            <button
              className="btn"
              onClick={startVoice}
              title="Voice input"
              style={{
                padding: '8px 12px',
                borderRadius: '8px',
                background: isListening ? 'var(--green)' : 'transparent',
                border: '1px solid var(--border)',
                transition: 'background 0.2s'
              }}>
              {isListening ? '🔴' : '🎤'}
            </button>
            <button
              className="chat-send-btn"
              onClick={() => sendMessage(input)}
              disabled={!input.trim() || thinking}
              title="Send"
            >
              ↑
            </button>
          </div>
        </div>

        {/* ── Live Agent Feed ── */}
        <div style={{ padding: '0 24px 24px' }}>
          <div className="swarm-event-log">
            <h4 style={{ margin: 0, fontSize: '13px', color: 'var(--text-primary)', marginBottom: 8, display: 'flex', alignItems: 'center', gap: 6 }}>
              <span className="material-symbols-outlined" style={{ fontSize: 16, color: 'var(--green)' }}>stream</span>
              Live Agent Feed
            </h4>
            {swarmEvents.length === 0 ? (
              <div style={{ fontSize: '12px', color: 'var(--text-muted)' }}>No recent activity.</div>
            ) : (
              swarmEvents.map((e, i) => (
                <div key={i} className={`swarm-event-item swarm-event--${e.status}`}>
                  <span className="swarm-event-agent">{e.agent}</span>
                  <span className="swarm-event-msg">{e.message}</span>
                  <span className="swarm-event-time">{new Date(e.timestamp).toLocaleTimeString('en-US', { hour12: false })}</span>
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  )
}

// ── Sub-components ──────────────────────────────────────────────────────────

function ContextBar({ eventName, status, onClear, hasMessages }) {
  const loaded = status?.loaded
  return (
    <div className="chat-context-bar">
      <span style={{ fontWeight: 700, color: 'var(--text-primary)', marginRight: 4 }}>
        {eventName || 'No event configured'}
      </span>
      {loaded ? (
        <>
          <span className="ctx-pill ready">✓ {status.events_count} events</span>
          <span className="ctx-pill ready">✓ {status.participants_count} participants</span>
          <span className="ctx-pill ready" style={{ marginLeft: 'auto' }}>Context Ready</span>
        </>
      ) : (
        <span className="ctx-pill warn" style={{ marginLeft: 'auto' }}>
          ⚠ No active event. Go to Events first.
        </span>
      )}
      {hasMessages && (
        <button 
          onClick={onClear}
          className="btn"
          style={{ 
            background: 'transparent', 
            border: '1px solid var(--border)', 
            padding: '4px 10px', 
            fontSize: '11px', 
            borderRadius: '6px',
            marginLeft: '12px',
            color: 'var(--text-muted)'
          }}
          title="Clear Chat"
        >
          <span className="material-symbols-outlined" style={{ fontSize: 14, verticalAlign: 'middle', marginRight: 4 }}>delete</span>
          Clear
        </button>
      )}
    </div>
  )
}

function EmptyState() {
  return (
    <div style={{
      textAlign: 'center',
      padding: '60px 20px 20px',
      color: 'var(--text-secondary)'
    }}>
      <p style={{
        fontSize: '22px',
        fontWeight: '500',
        color: 'var(--text-primary)',
        marginBottom: '8px'
      }}>
        Hello 👋
      </p>
      <p style={{fontSize: '14px'}}>
        I have full context of your event. What can I do for you?
      </p>
    </div>
  )
}

function UserBubble({ text }) {
  return (
    <div className="chat-bubble-wrap user">
      <div className="chat-avatar">👤</div>
      <div className="chat-bubble user">
        {text}
      </div>
    </div>
  )
}

function BotBubble({ msg, expanded, onToggleExpand }) {
  const { data, text } = msg
  const agentsFired = data?.agents_fired || []
  const results = data?.results || {}
  const understood = data?.understood

  // Build expandable details
  const hasDetails = agentsFired.length > 0 && Object.keys(results).length > 0

  const detailText = buildDetailText(results)

  return (
    <div className="chat-bubble-wrap">
      <div className="chat-avatar">🤖</div>
      <div className="chat-bubble bot">

        {/* Understood line */}
        {understood && (
          <div className="chat-understood">🎯 {understood}</div>
        )}

        {/* Display message */}
        <div style={{ fontSize: 14, color: 'var(--text-primary)', lineHeight: '1.6' }}>
          <ReactMarkdown>{text}</ReactMarkdown>
        </div>


        {/* Agent activity cards */}
        {agentsFired.map(agentKey => {
          const meta = AGENT_META[agentKey] || { icon: '🔧', label: agentKey }
          const r = results[agentKey.replace('_agent', '')] || {}
          const hasError = !!r.error
          return (
            <div className="agent-activity-card" key={agentKey}>
              <span className="agent-icon">{meta.icon}</span>
              <div className="agent-info">
                <div className="agent-name">{meta.label}</div>
                <div className="agent-summary">
                  {hasError ? `⚠ ${r.error}` : r.summary}
                </div>
              </div>
              <span className={hasError ? 'agent-status-err' : 'agent-status-ok'}>
                {hasError ? '✗' : '✓'}
              </span>
            </div>
          )
        })}

        {data?.email_batch && <EmailBatch initial={data.email_batch} />}
        {results.content?.posts && <PostDrafts posts={results.content.posts} runId={data.run_id} />}

        {/* Expandable full output */}
        {hasDetails && (
          <>
            <button className="chat-expand-btn" onClick={onToggleExpand}>
              {expanded ? '▲ Hide details' : '▼ See full outputs'}
            </button>
            {expanded && (
              <div className="chat-expanded-content">{detailText}</div>
            )}
          </>
        )}
      </div>
    </div>
  )
}

function buildDetailText(results) {
  const lines = []
  if (results.content?.posts) {
    const p = results.content.posts
    if (p.twitter)   lines.push('── Twitter ──\n' + p.twitter)
    if (p.linkedin)  lines.push('── LinkedIn ──\n' + p.linkedin)
    if (p.instagram) lines.push('── Instagram ──\n' + p.instagram)
    if (p.announcement) lines.push('── Announcement ──\n' + p.announcement)
  }
  if (results.scheduler?.changes?.length) {
    lines.push('── Schedule Changes ──\n' + results.scheduler.changes.join('\n'))
  }
  for (const name of ['budget', 'logistics']) {
    const r = results[name]
    if (!r) continue
    const notes = [r.insights, ...(r.risks || []), ...(r.actions || []), ...(r.suggestions || [])].filter(Boolean)
    if (notes.length) lines.push(`── ${name === 'budget' ? 'Budget' : 'Logistics'} ──\n` + notes.join('\n'))
  }
  return lines.join('\n\n') || 'No extra details.'
}
