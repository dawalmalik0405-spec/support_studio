import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.jsx'
import { bootstrapWorkspace } from './workspace.js'

const root = createRoot(document.getElementById('root'))

try {
  await bootstrapWorkspace()
  root.render(<StrictMode><App /></StrictMode>)
} catch {
  root.render(
    <main role="alert">
      <p>Could not open your workspace. Check the local API and browser cookies.</p>
      <button onClick={() => window.location.reload()}>Retry</button>
    </main>,
  )
}
