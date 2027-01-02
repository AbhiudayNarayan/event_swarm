import React, { createContext, useContext, useState, useEffect, useCallback, useRef } from 'react'
import { API, api, getToken } from './api'

const EventContext = createContext(null)

const EMPTY_SCHEDULER = { changes: [], delayResult: null, activeTab: 'plan' }
const EMPTY_BUDGET = { overview: null, expenses: [], alerts: [], analyses: [], activeTab: 'overview' }
const EMPTY_LOGISTICS = { items: [], issues: [], activeTab: 'equipment' }

export function EventProvider({ children }) {
  const [activeEvent, setActiveEvent] = useState(null)
  const [eventName, setEventName] = useState('')
  const [eventId, setEventId] = useState(null)
  const [isLoaded, setIsLoaded] = useState(false)
  const [isLoading, setIsLoading] = useState(true)
  const [isConnected, setIsConnected] = useState(null)
  const [generatedImages, setGeneratedImages] = useState([])
  
  const [swarmEvents, setSwarmEvents] = useState([])
  const [agentStatuses, setAgentStatuses] = useState({})
  const [hasSeenOnboarding, setHasSeenOnboarding] = useState(
    () => localStorage.getItem('el_swarm_onboarded') === 'true'
  )
  const [participants, setParticipants] = useState([])
  const [schedulerState, setSchedulerState] = useState(EMPTY_SCHEDULER)
  const [budgetState, setBudgetState] = useState(EMPTY_BUDGET)
  const [logisticsState, setLogisticsState] = useState(EMPTY_LOGISTICS)
  const shownEventId = useRef(null)

  const fetchActiveEvent = useCallback(async () => {
    setIsLoading(true)
    try {
      const { data } = await api.get('/api/events/active')
      setIsConnected(true)
      const id = data.loaded ? data.event_id : null
      if (shownEventId.current !== id) {
        // Another event: nothing from the previous one may stay, above all not its people.
        shownEventId.current = id
        setParticipants(data.participants || [])
        setSchedulerState(EMPTY_SCHEDULER)
        setBudgetState(EMPTY_BUDGET)
        setLogisticsState(EMPTY_LOGISTICS)
      }
      if (data.loaded) {
        setActiveEvent(data)
        setEventName(data.event_name || '')
        setEventId(data.event_id || null)
        setIsLoaded(true)
      } else {
        setActiveEvent(null)
        setEventName('')
        setEventId(null)
        setIsLoaded(false)
      }
    } catch (err) {
      console.error('EventContext: failed to fetch active event', err)
      setIsConnected(Boolean(err.response))
      setActiveEvent(null)
      setEventName('')
      setEventId(null)
      setIsLoaded(false)
    } finally {
      setIsLoading(false)
    }
  }, [])

  useEffect(() => {
    fetchActiveEvent()
  }, [fetchActiveEvent])

  useEffect(() => {
    const ws = new WebSocket(API.replace(/^http/, 'ws') + '/ws/swarm');
    ws.onopen = () => ws.send(getToken());

    ws.onmessage = (event) => {
        try {
            const data = JSON.parse(event.data);
            setSwarmEvents(prev => [...prev, data]);
            // Update agent status map
            setAgentStatuses(prev => ({
                ...prev,
                [data.agent]: data.status
            }));
        } catch (e) {
            console.error("WS parse error", e);
        }
    };

    ws.onerror = () => console.warn("Swarm WebSocket error");
    ws.onclose = () => console.log("Swarm WebSocket closed");

    return () => ws.close();
  }, [])

  const value = {
    activeEvent,
    eventName,
    eventId,
    isLoaded,
    isLoading,
    isConnected,
    refresh: fetchActiveEvent,
    // Add backward compatible fields for SetupPage until we rewrite it
    eventDate: activeEvent?.dates?.start || '',
    venue: activeEvent?.venue || '',
    expectedParticipants: activeEvent?.expected_footfall || '',
    eventDescription: activeEvent?.description || '',
    targetAudience: activeEvent?.target_audience || '',
    emailTemplate: activeEvent?.email_template || '',
    eventSetupComplete: isLoaded,
    generatedImages,
    setGeneratedImages,
    participants,
    setParticipants,
    schedulerState,
    setSchedulerState,
    budgetState,
    setBudgetState,
    logisticsState,
    setLogisticsState,
    swarmEvents,
    setSwarmEvents,
    agentStatuses,
    setAgentStatuses,
    hasSeenOnboarding,
    setHasSeenOnboarding,
  }

  return <EventContext.Provider value={value}>{children}</EventContext.Provider>
}

// eslint-disable-next-line react-refresh/only-export-components
export function useEventConfig() {
  const ctx = useContext(EventContext)
  if (!ctx) throw new Error('useEventConfig must be used inside <EventProvider>')
  return ctx
}
