import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.jsx'
import { bootstrapWorkspace } from './workspace.js'

const root = createRoot(document.getElementById('root'))

try {
  if (window.location.pathname === '/google/callback') {
    const callback = new URLSearchParams(window.location.search)
    callback.set('response', 'json')
    const response = await fetch(
      `${import.meta.env.VITE_API_BASE_URL}/google/callback?${callback.toString()}`,
      { credentials: 'include' },
    )
    if (!response.ok) throw new Error('Google Drive authorization could not be completed.')
    window.history.replaceState({}, '', '/?connected=true')
  }
  await bootstrapWorkspace()
  root.render(<StrictMode><App /></StrictMode>)
} catch (error) {
  root.render(
    <main role="alert">
      <p>{error.message || 'Could not open your workspace. Check the API connection and browser cookies.'}</p>
      <button onClick={() => window.location.reload()}>Retry</button>
    </main>,
  )
}
