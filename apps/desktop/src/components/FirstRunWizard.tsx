import React, { useState, useEffect } from 'react';
import { Dialog, DialogHeader } from '@astryxdesign/core/Dialog';
import { Card } from '@astryxdesign/core/Card';
import { Badge } from '@astryxdesign/core/Badge';
import { Button } from '@astryxdesign/core/Button';
import { Icon } from '@astryxdesign/core/Icon';
import { ProgressBar } from '@astryxdesign/core/ProgressBar';
import { Switch } from '@astryxdesign/core/Switch';
import { TextInput } from '@astryxdesign/core/TextInput';
import { StatusDot } from '@astryxdesign/core/StatusDot';
import { Kbd } from '@astryxdesign/core/Kbd';
import { VStack, HStack } from '@astryxdesign/core/Stack';
import { Text } from '@astryxdesign/core/Text';
import { ArrowLeftIcon, ArrowRightIcon, CheckIcon } from '@heroicons/react/24/outline';
import { apiFetch } from '../utils/api';

interface FirstRunWizardProps {
  onComplete: () => void;
}

export const FirstRunWizard: React.FC<FirstRunWizardProps> = ({ onComplete }) => {
  const [step, setStep] = useState<number>(1);

  const [pythonStatus, setPythonStatus] = useState<'checking' | 'ok' | 'error'>('checking');
  const [ollamaStatus, setOllamaStatus] = useState<'checking' | 'ok' | 'error'>('checking');

  const [nvidiaKey, setNvidiaKey] = useState<string>('');
  const [telegramToken, setTelegramToken] = useState<string>('');
  const [telegramOwnerId, setTelegramOwnerId] = useState<string>('');
  const [gmailAddress, setGmailAddress] = useState<string>('');
  const [gmailPassword, setGmailPassword] = useState<string>('');
  const [calendarToken, setCalendarToken] = useState<string>('');

  const [indexDocuments, setIndexDocuments] = useState<boolean>(true);
  const [indexDownloads, setIndexDownloads] = useState<boolean>(true);
  const [indexPhotos, setIndexPhotos] = useState<boolean>(true);
  const [saveError, setSaveError] = useState<string | null>(null);

  useEffect(() => {
    apiFetch('/health')
      .then((res) => setPythonStatus(res.ok ? 'ok' : 'error'))
      .catch(() => {
        if (window.phenom?.getSessionToken()) setPythonStatus('ok');
        else setPythonStatus('error');
      });

    fetch('http://127.0.0.1:11434/api/tags')
      .then((res) => setOllamaStatus(res.ok ? 'ok' : 'error'))
      .catch(() => setOllamaStatus('error'));
  }, []);

  const handleFinish = async () => {
    setSaveError(null);
    try {
      if (nvidiaKey.trim() || telegramToken.trim() || telegramOwnerId.trim() || calendarToken.trim()) {
        await apiFetch('/api/system/credentials', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            nvidia_api_key: nvidiaKey.trim() || undefined,
            telegram_token: telegramToken.trim() || undefined,
            telegram_owner_id: telegramOwnerId.trim() || undefined,
            google_calendar_token: calendarToken.trim() || undefined,
          }),
        });
      }
      if (telegramToken && telegramOwnerId) {
        await apiFetch('/api/telegram/config', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ token: telegramToken, owner_id: telegramOwnerId }),
        });
      }
      if (gmailAddress && gmailPassword) {
        await apiFetch('/api/workspace/gmail/config', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ address: gmailAddress, password: gmailPassword }),
        });
      }
      if (calendarToken) {
        await apiFetch('/api/workspace/calendar/config', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ token: calendarToken }),
        });
      }
      await apiFetch('/api/system/indexed-folders', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          documents: indexDocuments,
          downloads: indexDownloads,
          photos: indexPhotos,
        }),
      });
    } catch (e) {
      console.error('Failed to save wizard config:', e);
      setSaveError('Could not persist all settings to backend — you can re-enter them in Settings.');
    }
    try {
      await apiFetch('/api/system/complete-setup', { method: 'POST' });
    } catch {
      // ignore
    }
    localStorage.setItem('phenom_first_run_done', 'true');
    (window as any).phenom?.setFirstRunDone?.();
    onComplete();
  };

  return (
    <Dialog isOpen={true} onOpenChange={() => {}} purpose="required" width={580} padding={5}>
      <VStack gap={4}>
        <DialogHeader
          title="Phenom Sovereign Setup"
          subtitle={`Step ${step} of 5`}
          endContent={<Badge label="First-Run Wizard" variant="cyan" />}
        />

        <ProgressBar label={`Setup progress (Step ${step} of 5)`} value={step} max={5} hasValueLabel />

        {step === 1 && (
          <Card variant="muted" padding={4}>
            <VStack gap={3}>
              <Text weight="semibold">1. Local Engine & Daemon Check</Text>
              <HStack hAlign="between" vAlign="center">
                <HStack vAlign="center" gap={2}>
                  <StatusDot
                    variant={pythonStatus === 'ok' ? 'success' : pythonStatus === 'checking' ? 'warning' : 'error'}
                    label="Python Backend"
                  />
                  <Text size="sm">FastAPI Sovereign Backend (127.0.0.1:8000)</Text>
                </HStack>
                <Badge label={pythonStatus.toUpperCase()} variant={pythonStatus === 'ok' ? 'green' : 'orange'} />
              </HStack>
              <HStack hAlign="between" vAlign="center">
                <HStack vAlign="center" gap={2}>
                  <StatusDot
                    variant={ollamaStatus === 'ok' ? 'success' : ollamaStatus === 'checking' ? 'warning' : 'error'}
                    label="Ollama Daemon"
                  />
                  <Text size="sm">Local Ollama Inference (127.0.0.1:11434)</Text>
                </HStack>
                <Badge label={ollamaStatus.toUpperCase()} variant={ollamaStatus === 'ok' ? 'green' : 'orange'} />
              </HStack>
            </VStack>
          </Card>
        )}

        {step === 2 && (
          <Card variant="muted" padding={4}>
            <VStack gap={3}>
              <Text weight="semibold">2. Cloud & Remote Credentials (Optional)</Text>
              <TextInput
                label="NVIDIA API Key (Nemotron Cloud)"
                type="password"
                placeholder="nvapi-..."
                value={nvidiaKey}
                onChange={setNvidiaKey}
              />
              <HStack gap={2}>
                <TextInput
                  label="Telegram Bot Token"
                  type="password"
                  placeholder="123456:ABC..."
                  value={telegramToken}
                  onChange={setTelegramToken}
                />
                <TextInput
                  label="Telegram Owner ID"
                  placeholder="Numeric User ID"
                  value={telegramOwnerId}
                  onChange={setTelegramOwnerId}
                />
              </HStack>
            </VStack>
          </Card>
        )}

        {step === 3 && (
          <Card variant="muted" padding={4}>
            <VStack gap={3}>
              <Text weight="semibold">3. Gmail Drafts & Google Calendar (Optional)</Text>
              <HStack gap={2}>
                <TextInput
                  label="Gmail Address"
                  placeholder="you@gmail.com"
                  value={gmailAddress}
                  onChange={setGmailAddress}
                />
                <TextInput
                  label="Gmail App Password"
                  type="password"
                  placeholder="16-char app password"
                  value={gmailPassword}
                  onChange={setGmailPassword}
                />
              </HStack>
              <TextInput
                label="Google Calendar Token"
                type="password"
                placeholder="OAuth access token"
                value={calendarToken}
                onChange={setCalendarToken}
              />
            </VStack>
          </Card>
        )}

        {step === 4 && (
          <Card variant="muted" padding={4}>
            <VStack gap={3}>
              <Text weight="semibold">4. Local Memory Indexing Scope</Text>
              <Switch
                label="Index Documents Folder"
                description="Allow read-only RAG indexing of local Documents"
                value={indexDocuments}
                onChange={setIndexDocuments}
              />
              <Switch
                label="Index Downloads Folder"
                description="Allow searching downloaded PDFs and notes"
                value={indexDownloads}
                onChange={setIndexDownloads}
              />
              <Switch
                label="Index Photos (Read-Only)"
                description="Searchable metadata only — never moves, renames, or deletes"
                value={indexPhotos}
                onChange={setIndexPhotos}
              />
            </VStack>
          </Card>
        )}

        {step === 5 && (
          <Card variant="muted" padding={4}>
            <VStack gap={3}>
              <Text weight="semibold">5. Sovereign Controls & Ready to Launch</Text>
              <HStack hAlign="between" vAlign="center">
                <Text size="sm">Command Palette</Text>
                <Kbd keys="Ctrl+K" />
              </HStack>
              <HStack hAlign="between" vAlign="center">
                <Text size="sm">Spotlight Search</Text>
                <Kbd keys="Alt+Space" />
              </HStack>
              <HStack hAlign="between" vAlign="center">
                <Text size="sm">Guardian Kill Switch</Text>
                <Kbd keys="Ctrl+Alt+Pause" />
              </HStack>
              {saveError && (
                <Text size="sm" color="secondary">{saveError}</Text>
              )}
            </VStack>
          </Card>
        )}

        <HStack hAlign="between" vAlign="center">
          <Button
            label="Back"
            variant="secondary"
            icon={<Icon icon={ArrowLeftIcon} size="sm" />}
            isDisabled={step === 1}
            onClick={() => setStep((s) => Math.max(1, s - 1))}
          />
          {step < 5 ? (
            <Button
              label="Next"
              variant="primary"
              icon={<Icon icon={ArrowRightIcon} size="sm" />}
              onClick={() => setStep((s) => Math.min(5, s + 1))}
            />
          ) : (
            <Button
              label="Complete Setup"
              variant="primary"
              icon={<Icon icon={CheckIcon} size="sm" />}
              onClick={handleFinish}
            />
          )}
        </HStack>
      </VStack>
    </Dialog>
  );
};
