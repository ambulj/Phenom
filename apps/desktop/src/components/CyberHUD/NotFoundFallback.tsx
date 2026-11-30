import React from 'react';
import { Button } from '@fluentui/react-components';
import {
  DismissCircleRegular,
  HomeRegular,
  CallRegular,
  MailRegular
} from '@fluentui/react-icons';

interface NotFoundFallbackProps {
  invalidPath?: string;
  onReturnHome: () => void;
}

export const NotFoundFallback: React.FC<NotFoundFallbackProps> = ({
  invalidPath = 'Unknown Route',
  onReturnHome
}) => {
  return (
    <div
      style={{
        position: 'fixed',
        inset: 0,
        zIndex: 50,
        background: 'rgba(8, 11, 16, 0.94)',
        backdropFilter: 'blur(24px)',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        padding: 24,
        color: '#f8fafc'
      }}
      role="main"
      aria-label="Route Not Found"
    >
      <div
        style={{
          maxWidth: 480,
          width: '100%',
          background: 'rgba(13, 17, 26, 0.9)',
          border: '1px solid rgba(0, 82, 255, 0.35)',
          borderRadius: 12,
          boxShadow: '0 0 32px rgba(0, 82, 255, 0.25), 0 16px 48px rgba(0, 0, 0, 0.8)',
          padding: 32,
          textAlign: 'center',
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          gap: 16
        }}
      >
        {/* Neon 404 Badge */}
        <div
          style={{
            display: 'inline-flex',
            alignItems: 'center',
            gap: 8,
            padding: '6px 14px',
            borderRadius: 20,
            background: 'rgba(239, 68, 68, 0.12)',
            border: '1px solid rgba(239, 68, 68, 0.35)',
            color: '#ef4444',
            fontSize: 13,
            fontWeight: 700,
            letterSpacing: '1px'
          }}
        >
          <DismissCircleRegular style={{ fontSize: 16 }} />
          <span>ERROR 404 • ROUTE UNRESOLVED</span>
        </div>

        <h2
          style={{
            fontSize: 26,
            fontWeight: 800,
            letterSpacing: '1px',
            background: 'linear-gradient(135deg, #0052FF 0%, #38bdf8 50%, #CCFF00 100%)',
            WebkitBackgroundClip: 'text',
            WebkitTextFillColor: 'transparent',
            margin: 0
          }}
        >
          Spatial Waypoint Lost
        </h2>

        <p style={{ fontSize: 14, color: '#94a3b8', lineHeight: 1.6, margin: 0 }}>
          The requested interface sector <code style={{ color: '#00f0ff', background: 'rgba(0, 240, 255, 0.1)', padding: '2px 6px', borderRadius: 4 }}>{invalidPath}</code> could not be located in Phenom's active memory matrix.
        </p>

        {/* Primary Action Button */}
        <Button
          appearance="primary"
          icon={<HomeRegular />}
          onClick={onReturnHome}
          style={{
            marginTop: 8,
            backgroundColor: '#0052ff',
            color: '#ffffff',
            fontWeight: 700,
            padding: '10px 24px',
            fontSize: 14,
            borderRadius: 6
          }}
        >
          Return to Command Center
        </Button>

        {/* Clickable Support Contact Links */}
        <div
          style={{
            marginTop: 16,
            paddingTop: 16,
            borderTop: '1px solid rgba(255, 255, 255, 0.08)',
            width: '100%',
            display: 'flex',
            justifyContent: 'center',
            gap: 20,
            flexWrap: 'wrap'
          }}
        >
          <a
            href="tel:+18005550199"
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: 6,
              color: '#38bdf8',
              fontSize: 12,
              textDecoration: 'none'
            }}
            title="Dial Phenom support"
          >
            <CallRegular style={{ fontSize: 14 }} />
            <span>+1 (800) 555-0199</span>
          </a>
          <a
            href="mailto:assistant@phenom.local"
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: 6,
              color: '#a78bfa',
              fontSize: 12,
              textDecoration: 'none'
            }}
            title="Email Phenom support"
          >
            <MailRegular style={{ fontSize: 14 }} />
            <span>assistant@phenom.local</span>
          </a>
        </div>

        <div style={{ fontSize: 11, color: '#64748b' }}>
          © 2026 Phenom AI • Sovereign Desktop Assistant
        </div>
      </div>
    </div>
  );
};
