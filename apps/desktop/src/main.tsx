import React from 'react';
import ReactDOM from 'react-dom/client';
import '@astryxdesign/core/reset.css';
import '@astryxdesign/core/astryx.css';
import { Theme } from '@astryxdesign/core/theme';
import { FluentProvider } from '@fluentui/react-components';
import { themes, defaultThemeSlug, themeModes } from './astryx-themes';
import { phenomCyberTheme } from './theme';
import './styles/tokens.css';
import './theme.css';
import App from './App';

ReactDOM.createRoot(document.getElementById('root') as HTMLElement).render(
  <React.StrictMode>
    <Theme theme={themes[defaultThemeSlug]} mode={themeModes[defaultThemeSlug] ?? 'system'}>
      <FluentProvider theme={phenomCyberTheme}>
        <App />
      </FluentProvider>
    </Theme>
  </React.StrictMode>
);
