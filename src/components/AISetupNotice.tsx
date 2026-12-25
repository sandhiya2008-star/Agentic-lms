import { useEffect, useState } from 'react'
import axios from 'axios'

type AIHealth = {
  ai: 'configured' | 'not-configured'
}

export default function AISetupNotice() {
  const [status, setStatus] = useState<'loading' | 'configured' | 'missing-key' | 'error'>('loading')

  useEffect(() => {
    axios.get<AIHealth>('/api/health')
      .then(({ data }) => setStatus(data.ai === 'configured' ? 'configured' : 'missing-key'))
      .catch(() => setStatus('error'))
  }, [])

  if (status === 'loading') return <p role="status">Checking AI setup...</p>
  if (status === 'configured') return <p>Gemini is configured for AI learning features.</p>
  if (status === 'error') return <p role="alert">AI setup status could not be checked. Confirm that the backend is running.</p>
  return (
    <div role="status">
      <p>AI features need a Gemini API key. Add <code>GEMINI_API_KEY</code> and <code>GEMINI_MODEL</code> to <code>backend/.env</code>, then restart the backend.</p>
    </div>
  )
}
