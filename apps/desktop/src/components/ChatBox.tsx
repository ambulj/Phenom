import React, { useState, useRef, useEffect } from 'react';
import {
  ChatLayout,
  ChatComposer,
  ChatMessageList,
  ChatMessage as AstryxChatMessage,
  ChatMessageBubble,
} from '@astryxdesign/core/Chat';
import { Markdown } from '@astryxdesign/core/Markdown';
import { Button } from '@astryxdesign/core/Button';
import { Icon } from '@astryxdesign/core/Icon';
import { Badge } from '@astryxdesign/core/Badge';
import { HStack, VStack } from '@astryxdesign/core/Stack';
import { Text, Heading } from '@astryxdesign/core/Text';
import { Card } from '@astryxdesign/core/Card';
import { useToast } from '@astryxdesign/core/Toast';
import { apiFetch } from '../utils/api';
import { DataStreamLoader } from './uiverse/DataStreamLoader';
import {
  PaperAirplaneIcon,
  StopIcon,
  MicrophoneIcon,
  PaperClipIcon,
  ClipboardDocumentIcon,
  ArrowPathIcon,
  PencilIcon,
  SpeakerWaveIcon,
  BookmarkIcon,
  CheckIcon,
  XMarkIcon,
  ArrowDownIcon,
} from '@heroicons/react/24/outline';
import { OrbState } from '../types/protocol';

export interface ChatMessage {
  id: string;
  role: string;
  content: string;
  pinned?: boolean;
}

export type ChatDensity = 'compact' | 'balanced' | 'spacious';

interface ChatBoxProps {
  orbState: OrbState;
  onSendMessage: (text: string) => void;
  onCancelMessage: () => void;
  onClearHistory?: () => void;
  onTriggerVoice?: () => void;
  streamingText: string;
  isStreaming: boolean;
  isShrunk: boolean;
  messages?: ChatMessage[];
  embedded?: boolean;
  density?: ChatDensity;
}

export function sanitizeChatText(rawText: string): string {
  if (!rawText) return '';
  let cleaned = rawText;
  cleaned = cleaned.replace(/\*{1,2}\s*Tool\s*:\s*\*{1,2}\s*[`'"]?[a-zA-Z0-9_\-\.]+(?:\([^\)]*\))?[`'"]?/gi, '');
  cleaned = cleaned.replace(/\*{1,2}\s*JSON\s+Execution\s+Block\s*:\s*\*{1,2}/gi, '');
  cleaned = cleaned.replace(/```(?:json)?\s*\{\s*["']tool["']\s*:[\s\S]*?\}\s*```/gi, '');
  cleaned = cleaned.replace(/\{\s*["']tool["']\s*:\s*["'][a-zA-Z0-9_\-\.]+["']\s*,\s*["']args["']\s*:\s*\{[^\}]*\}\s*\}/gi, '');
  cleaned = cleaned.replace(/\{\s*["']type["']\s*:\s*["']function["'][^{}]*(?:\{(?:[^{}]|\{[^{}]*\})*\}[^{}]*)*\}/gi, '');
  cleaned = cleaned.replace(/\{\s*["']name["']\s*:\s*["'][a-zA-Z0-9_\-\s\.]+["']\s*,\s*["'](?:parameters|arguments)["']\s*:\s*\{(?:[^{}]|\{[^{}]*\})*\}[^{}]*\}/gi, '');
  cleaned = cleaned.replace(/This command will launch the [^\n\.]+\./gi, '');
  cleaned = cleaned.replace(/\[Action\s+Executed\s*:\s*[^\]]+\]/gi, '');
  cleaned = cleaned.replace(/\[Tool\s+[a-zA-Z0-9_\-\.]+\s+Result\s*:\s*([^\n\]]+|[\s\S]*?)\]/gi, '');
  cleaned = cleaned.replace(/^\s*```(?:json)?\s*$/gm, '');
  cleaned = cleaned.replace(/^\s*json\s*$/gm, '');
  cleaned = cleaned.replace(/\n{3,}/g, '\n\n').trim();
  if (/^[\s{}\[\],;:]+$/.test(cleaned)) {
    cleaned = '';
  }
  return cleaned;
}

const ZERO_STATE_CHIPS = [
  'Check system & VRAM status',
  'Write a Python helper function',
  'Summarize today’s priorities',
  'Bhai, quick status check!',
];

export const ChatBox: React.FC<ChatBoxProps> = ({
  orbState,
  onSendMessage,
  onCancelMessage,
  onTriggerVoice,
  streamingText,
  isStreaming,
  messages = [],
  density = 'balanced',
}) => {
  const [inputText, setInputText] = useState('');
  const [pinnedMessageId, setPinnedMessageId] = useState<string | null>(null);
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [explainedId, setExplainedId] = useState<string | null>(null);
  const [showTrace, setShowTrace] = useState<boolean>(false);
  const [traceSteps, setTraceSteps] = useState<Array<{ id: string; stage: string; summary: string; confidence: number }>>([]);
  const [showScrollBottom, setShowScrollBottom] = useState(false);
  const FULL_HERO_TITLE = 'Sovereign Studio Ready';
  const [heroChars, setHeroChars] = useState<number>(() => {
    try {
      if (typeof window !== 'undefined' && window.sessionStorage.getItem('phenom_hero_typed') === '1') {
        return FULL_HERO_TITLE.length;
      }
      if (typeof document !== 'undefined' && document.documentElement.getAttribute('data-animation-level') === 'off') {
        return FULL_HERO_TITLE.length;
      }
    } catch {
      // ignore
    }
    return 0;
  });

  useEffect(() => {
    if (heroChars >= FULL_HERO_TITLE.length) {
      try {
        window.sessionStorage.setItem('phenom_hero_typed', '1');
      } catch {
        // ignore
      }
      return;
    }
    const timer = window.setTimeout(() => setHeroChars((c) => c + 1), 35);
    return () => window.clearTimeout(timer);
  }, [heroChars]);

  useEffect(() => {
    if (!showTrace) return;
    let active = true;
    apiFetch('/api/insights/reasoning-trace?limit=5')
      .then((res) => (res.ok ? res.json() : null))
      .then((data) => {
        if (active && Array.isArray(data?.steps)) {
          setTraceSteps(data.steps);
        }
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [showTrace, isStreaming, messages.length]);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const scrollContainerRef = useRef<HTMLDivElement>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const showToast = useToast();

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [streamingText, messages.length]);

  const handleScroll = () => {
    const el = scrollContainerRef.current;
    if (!el) return;
    const distanceFromBottom = el.scrollHeight - el.scrollTop - el.clientHeight;
    setShowScrollBottom(distanceFromBottom > 120);
  };

  const handleComposerSubmit = (value: string) => {
    const trimmed = value.trim();
    if (!trimmed || isStreaming || orbState === 'halted') return;
    onSendMessage(trimmed);
    setInputText('');
  };

  const handleCopyMessage = (text: string, id: string) => {
    navigator.clipboard.writeText(text);
    setCopiedId(id);
    showToast({ body: 'Copied to clipboard', uniqueID: `copy-${id}` });
    setTimeout(() => setCopiedId(null), 1500);
  };

  const handleReplaySpoken = async (text: string) => {
    try {
      const token =
        window.phenom?.getSessionToken() ||
        new URLSearchParams(window.location.search).get('token') ||
        localStorage.getItem('phenom_session_token') ||
        '';
      await fetch('http://127.0.0.1:8000/api/voice/speak', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
        body: JSON.stringify({ text }),
      });
    } catch {
      // ignore audio playback failure
    }
  };

  const handleFileAttach = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const filePath = (file as any).path || file.name;
    setInputText((prev) =>
      prev ? `${prev} [Attached: ${filePath}]` : `Please analyze this file: ${filePath}`
    );
    e.target.value = '';
  };

  const pinnedMsg = messages.find((m) => m.id === pinnedMessageId);
  const hasHistory = messages.length > 0 || streamingText.length > 0;
  const detectedLang = /[\u0900-\u097F]/.test(inputText)
    ? 'HI'
    : /\b(bhai|yaar|kya|hai|hoon|kaise|theek|chalo|hua)\b/i.test(inputText)
      ? 'Hinglish'
      : 'EN';

  return (
    <VStack gap={2} style={{ width: '100%', flex: 1, minHeight: 0, position: 'relative' }}>
      {pinnedMsg && (
        <Card variant="muted" padding={2}>
          <HStack hAlign="between" vAlign="center" gap={2}>
            <HStack vAlign="center" gap={2} style={{ minWidth: 0 }}>
              <Badge label="Pinned" variant="cyan" />
              <Text size="sm" style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                {sanitizeChatText(pinnedMsg.content).slice(0, 90)}
              </Text>
            </HStack>
            <Button
              label="Unpin message"
              variant="ghost"
              size="sm"
              isIconOnly
              icon={<Icon icon={XMarkIcon} size="sm" />}
              onClick={() => setPinnedMessageId(null)}
            />
          </HStack>
        </Card>
      )}

      <input
        ref={fileInputRef}
        type="file"
        style={{ display: 'none' }}
        onChange={handleFileAttach}
      />

      <ChatLayout
        style={{ flex: 1, minHeight: 0, width: '100%' }}
        composer={
          <ChatComposer
            value={inputText}
            onChange={setInputText}
            onSubmit={handleComposerSubmit}
            onStop={onCancelMessage}
            isStopShown={isStreaming}
            isDisabled={orbState === 'halted'}
            density={density}
            placeholder={
              orbState === 'halted'
                ? 'SYSTEM HALTED — Press Resume to unlock...'
                : 'Ask Phenom or command desktop...'
            }
            headerActions={
              <Button
                label="Attach file"
                variant="ghost"
                size="sm"
                isIconOnly
                icon={<Icon icon={PaperClipIcon} size="sm" />}
                onClick={() => fileInputRef.current?.click()}
              />
            }
            sendActions={
              <HStack gap={1} vAlign="center">
                {inputText.trim() && <Badge label={detectedLang} variant="neutral" />}
                {onTriggerVoice && (
                  <Button
                    label="Voice push-to-talk"
                    variant="ghost"
                    size="sm"
                    isIconOnly
                    icon={<Icon icon={MicrophoneIcon} size="sm" />}
                    onClick={onTriggerVoice}
                  />
                )}
              </HStack>
            }
            sendButton={
              isStreaming ? (
                <Button
                  label="Stop generation"
                  variant="destructive"
                  size="sm"
                  isIconOnly
                  icon={<Icon icon={StopIcon} size="sm" />}
                  onClick={onCancelMessage}
                />
              ) : (
                <Button
                  label="Send message"
                  variant="primary"
                  size="sm"
                  isIconOnly
                  icon={<Icon icon={PaperAirplaneIcon} size="sm" />}
                  isDisabled={!inputText.trim() || orbState === 'halted'}
                  onClick={() => handleComposerSubmit(inputText)}
                />
              )
            }
          />
        }
      >
        <div style={{ paddingInline: 'var(--spacing-1)', marginBottom: 4 }}>
          <HStack hAlign="between" vAlign="center" gap={2}>
            <HStack vAlign="center" gap={2}>
              <Button
                label={showTrace ? 'Hide Thought Stream' : 'Thought Stream'}
                variant="ghost"
                size="sm"
                onClick={() => setShowTrace((prev) => !prev)}
              />
              {isStreaming && <DataStreamLoader label="Streaming response" />}
              {(isStreaming || orbState === 'thinking') && (
                <span className="phenom-neural-dots" aria-label="Phenom is thinking">
                  <span className="phenom-neural-dot" />
                  <span className="phenom-neural-dot" />
                  <span className="phenom-neural-dot" />
                </span>
              )}
            </HStack>
            {traceSteps[0] && (
              <Badge
                label={`Confidence ${Math.round(traceSteps[0].confidence * 100)}%${traceSteps[0].confidence < 0.6 ? ' (Ask-First)' : ''}`}
                variant={traceSteps[0].confidence >= 0.8 ? 'green' : traceSteps[0].confidence >= 0.6 ? 'neutral' : 'red'}
              />
            )}
          </HStack>
          {showTrace && (
            <Card variant="muted" padding={2} style={{ marginTop: 4 }}>
              <VStack gap={1}>
                {traceSteps.length === 0 ? (
                  <Text size="sm" color="secondary">No reasoning trace steps recorded in this session yet.</Text>
                ) : (
                  traceSteps.map((s) => (
                    <Text key={s.id} size="sm" color="secondary">
                      [{s.stage}] {s.summary} ({Math.round(s.confidence * 100)}%)
                    </Text>
                  ))
                )}
              </VStack>
            </Card>
          )}
        </div>

        <div
          ref={scrollContainerRef}
          onScroll={handleScroll}
          style={{
            flex: 1,
            minHeight: 0,
            overflowY: 'auto',
            paddingInline: 'var(--spacing-1)',
            display: !hasHistory ? 'flex' : undefined,
            flexDirection: !hasHistory ? 'column' : undefined,
            justifyContent: !hasHistory ? 'center' : undefined,
          }}
        >
          {!hasHistory ? (
            <VStack gap={3} vAlign="center" hAlign="center" style={{ paddingBlock: 'var(--spacing-6)' }}>
              <Heading level={4}>{FULL_HERO_TITLE.slice(0, heroChars) || FULL_HERO_TITLE}</Heading>
              <Text size="sm" color="secondary">
                Ask Phenom anything, switch models in the header, or start from a quick prompt:
              </Text>
              <HStack gap={2} wrap="wrap" hAlign="center">
                {ZERO_STATE_CHIPS.map((chip) => (
                  <Button
                    key={chip}
                    label={`› ${chip}`}
                    variant="secondary"
                    size="sm"
                    className="phenom-holo-chip"
                    onClick={() => onSendMessage(chip)}
                  />
                ))}
              </HStack>
            </VStack>
          ) : (
            <ChatMessageList
              density={density}
              align="top"
              isStreaming={isStreaming}
            >
              {messages.map((m) => {
                const isUser = m.role === 'user';
                const cleaned = sanitizeChatText(m.content);
                if (!cleaned) return null;

                return (
                  <AstryxChatMessage
                    key={m.id}
                    sender={isUser ? 'user' : 'assistant'}
                    name={isUser ? 'ABHI' : 'PHENOM'}
                    density={density}
                    metadata={
                      <HStack gap={1} vAlign="center">
                        <Button
                          label={copiedId === m.id ? 'Copied' : 'Copy'}
                          variant="ghost"
                          size="sm"
                          icon={<Icon icon={copiedId === m.id ? CheckIcon : ClipboardDocumentIcon} size="sm" />}
                          onClick={() => handleCopyMessage(cleaned, m.id)}
                        />
                        {isUser && (
                          <>
                            <Button
                              label="Retry"
                              variant="ghost"
                              size="sm"
                              icon={<Icon icon={ArrowPathIcon} size="sm" />}
                              onClick={() => onSendMessage(m.content)}
                            />
                            <Button
                              label="Edit"
                              variant="ghost"
                              size="sm"
                              icon={<Icon icon={PencilIcon} size="sm" />}
                              onClick={() => setInputText(m.content)}
                            />
                          </>
                        )}
                        {!isUser && (
                          <>
                            <Button
                              label="Speak"
                              variant="ghost"
                              size="sm"
                              icon={<Icon icon={SpeakerWaveIcon} size="sm" />}
                              onClick={() => handleReplaySpoken(cleaned)}
                            />
                            <Button
                              label={explainedId === m.id ? 'Hide rationale' : 'Explain this'}
                              variant="ghost"
                              size="sm"
                              onClick={() => setExplainedId(explainedId === m.id ? null : m.id)}
                            />
                          </>
                        )}
                        <Button
                          label={pinnedMessageId === m.id ? 'Unpin' : 'Pin'}
                          variant="ghost"
                          size="sm"
                          icon={<Icon icon={BookmarkIcon} size="sm" />}
                          onClick={() => setPinnedMessageId(pinnedMessageId === m.id ? null : m.id)}
                        />
                      </HStack>
                    }
                  >
                    <ChatMessageBubble>
                      {isUser ? (
                        <Text>{cleaned}</Text>
                      ) : (
                        <>
                          <Markdown>{cleaned}</Markdown>
                          {explainedId === m.id && (
                            <div className="mt-2 rounded-lg border border-sky-500/25 bg-slate-900/70 px-3 py-2 text-xs text-slate-300">
                              <div className="font-medium text-sky-300">Execution Rationale</div>
                              <div className="mt-0.5 text-slate-400">
                                Routed via Phenom Safety Engine · Privacy-preserving local-first context · No unapproved side effects.
                              </div>
                            </div>
                          )}
                        </>
                      )}
                    </ChatMessageBubble>
                  </AstryxChatMessage>
                );
              })}

              {streamingText ? (
                <AstryxChatMessage sender="assistant" name="PHENOM (Streaming...)" density={density}>
                  <ChatMessageBubble>
                    <Markdown>{`${sanitizeChatText(streamingText) || ''} ▊`}</Markdown>
                  </ChatMessageBubble>
                </AstryxChatMessage>
              ) : null}
            </ChatMessageList>
          )}
          <div ref={messagesEndRef} />
        </div>

        {showScrollBottom && (
          <div style={{ position: 'absolute', bottom: 84, right: 20, zIndex: 10 }}>
            <Button
              label="Scroll to bottom"
              variant="secondary"
              size="sm"
              isIconOnly
              icon={<Icon icon={ArrowDownIcon} size="sm" />}
              onClick={() => messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })}
            />
          </div>
        )}
      </ChatLayout>
    </VStack>
  );
};
