import React, { useState, useRef, useEffect } from 'react'
import { api, errorText } from '../api'
import { useEventConfig } from '../EventContext'

export default function QAPage() {
  const { eventId, eventName } = useEventConfig()
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const [isSending, setIsSending] = useState(false)
  const messagesEndRef = useRef(null)

  useEffect(() => {
    if (messagesEndRef.current) {
      messagesEndRef.current.scrollIntoView({ behavior: 'smooth' })
    }
  }, [messages])

  const handleSend = async (textOverride) => {
    const textToSend = typeof textOverride === 'string' ? textOverride : input.trim()
    if (!textToSend || isSending || !eventId) return

    const userMsg = { role: 'user', text: textToSend }
    setMessages(prev => [...prev, userMsg])
    setInput('')
    setIsSending(true)

    try {
      const { data } = await api.post('/api/qa', { question: textToSend, event_id: eventId })
      setMessages(prev => [...prev, { role: 'bot', text: data.answer, sources: data.sources }])
    } catch (err) {
      setMessages(prev => [...prev, { role: 'bot', text: errorText(err, 'The question could not be answered.') }])
    } finally {
      setIsSending(false)
    }
  }

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      handleSend()
    }
  }

  return (
    <div style={{ maxWidth: '800px', margin: '0 auto' }}>
      <div className="page-header-card" style={{ marginBottom: '24px' }}>
        <div>
          <h2 className="page-header">Participant Q&A Bot</h2>
          <p className="page-subtitle" style={{ margin: 0 }}>Answers come only from the saved schedule, rooms and venue of the active event.</p>
        </div>
      </div>

      <div className="chat-window">
        {messages.length === 0 ? (
          <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', height: '100%', color: 'var(--text-muted)' }}>
            <span className="material-symbols-outlined" style={{ fontSize: '48px', marginBottom: '16px' }}>forum</span>
            <p style={{ fontSize: '13px' }}>{eventId ? 'Ask what an attendee would ask.' : 'Create or activate an event first.'}</p>
          </div>
        ) : (
          messages.map((msg, i) => (
            <div key={i} className={`chat-bubble ${msg.role}`}>
              {msg.text}
              {msg.sources?.map(s => (
                <div key={s.id} style={{ fontSize: '11px', color: 'var(--text-muted)', marginTop: '6px' }}>
                  From the schedule: {s.name}, day {s.day}, {s.time}, {s.room}
                </div>
              ))}
            </div>
          ))
        )}
        
        {isSending && (
          <div className="chat-bubble bot" style={{ padding: 0 }}>
            <div className="typing-dots">
              <span></span><span></span><span></span>
            </div>
          </div>
        )}
        <div ref={messagesEndRef} />
      </div>

      {messages.length <= 1 && (
        <div className="suggestion-chips">
          <div className="chip" onClick={() => handleSend("What time does the keynote start?")}>What time does the keynote start?</div>
          <div className="chip" onClick={() => handleSend("Where is the venue?")}>Where is the venue?</div>
          <div className="chip" onClick={() => handleSend("What is the submission format?")}>What is the submission format?</div>
          <div className="chip" onClick={() => handleSend("Who are the judges?")}>Who are the judges?</div>
          <div className="chip" onClick={() => handleSend("What's the prize pool?")}>What's the prize pool?</div>
        </div>
      )}

      <div className="chat-input-row">
        <textarea 
          className="form-textarea" 
          value={input} 
          onChange={e => setInput(e.target.value)} 
          onKeyDown={handleKeyDown}
          placeholder={eventId ? `Ask a question about ${eventName}…` : 'No active event'}
          style={{ flexGrow: 1 }}
        />
        <button 
          className="btn-primary" 
          onClick={handleSend} 
          disabled={isSending || !eventId}
          style={{ padding: '0 24px' }}
        >
          <span className="material-symbols-outlined">send</span>
        </button>
      </div>
    </div>
  )
}
