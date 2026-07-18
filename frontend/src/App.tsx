import { useState } from 'react'
import './index.css'

interface LogEvent {
  iteration: number
  step: string
  explanation: string
  details: any
}

function App() {
  const [draft, setDraft] = useState('')
  const [events, setEvents] = useState<LogEvent[]>([])
  const [finalStory, setFinalStory] = useState('')
  const [loading, setLoading] = useState(false)

  const handleRunLoop = async () => {
    setLoading(true)
    setEvents([])
    setFinalStory('')
    try {
      const response = await fetch('http://localhost:8000/run-loop', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ draft }),
      })
      
      if (!response.body) throw new Error("No readable stream available")
      
      const reader = response.body.getReader()
      const decoder = new TextDecoder()
      let buffer = ''
      
      while (true) {
        const { value, done } = await reader.read()
        if (done) break
        
        buffer += decoder.decode(value, { stream: true })
        const lines = buffer.split('\n')
        
        buffer = lines.pop() || '' // Keep the incomplete line in the buffer
        
        for (const line of lines) {
          if (line.trim()) {
            try {
              const data = JSON.parse(line)
              if (data.type === 'event') {
                setEvents(prev => [...prev, data])
              } else if (data.type === 'final_story') {
                setFinalStory(data.content)
              }
            } catch(e) {
              console.error("Failed to parse JSON line", line)
            }
          }
        }
      }
      
    } catch (error) {
      setEvents(prev => [...prev, { iteration: 0, step: 'FATAL', explanation: String(error), details: {} }])
    } finally {
      setLoading(false)
    }
  }

  const getStepColor = (step: string) => {
    switch(step) {
      case 'PERCEIVE': return '#38bdf8' // light blue
      case 'REASON': return '#a78bfa' // purple
      case 'ACT': return '#f472b6' // pink
      case 'REFLECT': return '#fbbf24' // amber
      case 'FATAL': return '#ef4444' // red
      default: return '#ffffff'
    }
  }

  return (
    <div className="app">
      <header>
        <h1>Agentic Story Refiner</h1>
        <p className="subtitle">Iterative Perceive-Reason-Act-Reflect Loop</p>
      </header>

      <main>
        <div className="glass-container">
          <textarea
            className="glass-input"
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            placeholder="Enter your story draft here..."
          />
          <button 
            className="glass-button" 
            onClick={handleRunLoop} 
            disabled={loading}
          >
            {loading ? 'Refining...' : 'Start Refinement Loop'}
          </button>

          {events.length > 0 && (
            <div className="timeline-container">
              {events.map((ev, i) => (
                <div key={i} className="timeline-event" style={{ borderColor: getStepColor(ev.step) }}>
                  <div className="event-header">
                    <span className="event-step" style={{ color: getStepColor(ev.step) }}>
                      [{ev.iteration > 0 ? `Iteration ${ev.iteration} - ` : ''}{ev.step}]
                    </span>
                    <span className="event-explanation">{ev.explanation}</span>
                  </div>
                  {Object.keys(ev.details || {}).length > 0 && (
                    <pre className="event-details">
                      {JSON.stringify(ev.details, null, 2)}
                    </pre>
                  )}
                </div>
              ))}
            </div>
          )}

          {finalStory && (
            <div className="final-story-container">
              <h2>Final Refined Story</h2>
              <div className="highlighted-text">
                {finalStory}
              </div>
            </div>
          )}
        </div>
      </main>
    </div>
  )
}

export default App
