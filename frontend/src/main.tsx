import '@fontsource-variable/inter';
import './index.css';
import './i18n';

import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';

import App from './App';
import { registerPwaUpdater, signalPwaNeedRefresh } from './components/layout/pwaUpdate';

const container = document.getElementById('root');
if (!container) throw new Error('index.html must contain <div id="root">.');

createRoot(container).render(
  <StrictMode>
    <App />
  </StrictMode>,
);

// Service worker (production builds only): app shell precached, API never cached.
if (import.meta.env.PROD) {
  void import('virtual:pwa-register').then(({ registerSW }) => {
    registerPwaUpdater(registerSW({ onNeedRefresh: signalPwaNeedRefresh }));
  });
}
