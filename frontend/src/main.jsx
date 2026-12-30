import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.jsx'
import LearningHubApp from './LearningHubApp.jsx'

const invoiceRoot = document.getElementById('invoice-react-root');
const learningRoot = document.getElementById('learning-hub-root');
const rootElement = document.getElementById('root');

if (invoiceRoot) {
  createRoot(invoiceRoot).render(
    <StrictMode>
      <App />
    </StrictMode>,
  )
} else if (learningRoot) {
  createRoot(learningRoot).render(
    <StrictMode>
      <LearningHubApp />
    </StrictMode>,
  )
} else if (rootElement) {
  createRoot(rootElement).render(
    <StrictMode>
      <App />
    </StrictMode>,
  )
} else {
  console.error("React root element not found.");
}
