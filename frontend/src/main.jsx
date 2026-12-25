import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { Analytics } from '@vercel/analytics/react'
import { MotionConfig } from 'motion/react'
import App from './App.jsx'
import './styles.css'

// The part after # is the username being viewed. Don't send who visitors look up.
const hideUsername = (event) => ({ ...event, url: event.url.split('#')[0] })

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <MotionConfig reducedMotion="user">
      <App />
    </MotionConfig>
    <Analytics beforeSend={hideUsername} />
  </StrictMode>,
)
