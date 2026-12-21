import React, { useEffect, useRef, useState } from 'react';
import { Mic, Loader2, Square } from 'lucide-react';
import { useTranslation } from '../i18n/useTranslation';

// Speech recognition language for each app language.
export const RECOGNITION_LANG = { en: 'en-IN', hi: 'hi-IN', te: 'te-IN' };

const WORDS = {
  en: {
    start: 'Start voice input', stop: 'Stop listening', listening: 'Listening… speak now', processing: 'Processing…',
    unsupported: 'Voice input is not supported in this browser. Please type your message, or try Chrome.',
    denied: 'Microphone access is blocked. Allow the microphone for this site, then try again.',
    noMic: 'No microphone was found on this device.',
    noSpeech: 'I did not hear anything. Tap the microphone and try again.',
    network: 'Voice input needs an internet connection. Check your connection and try again.',
    langUnsupported: 'This browser cannot recognise this language by voice. Please type your message.',
    failed: 'Voice input stopped unexpectedly. Please try again.',
  },
  hi: {
    start: 'आवाज़ से लिखें', stop: 'सुनना बंद करें', listening: 'सुन रहा हूँ… अब बोलें', processing: 'प्रोसेस हो रहा है…',
    unsupported: 'इस ब्राउज़र में आवाज़ से लिखना उपलब्ध नहीं है। कृपया संदेश टाइप करें, या Chrome आज़माएं।',
    denied: 'माइक्रोफ़ोन की अनुमति बंद है। इस साइट के लिए माइक्रोफ़ोन की अनुमति दें और फिर कोशिश करें।',
    noMic: 'इस डिवाइस पर माइक्रोफ़ोन नहीं मिला।',
    noSpeech: 'कुछ सुनाई नहीं दिया। माइक्रोफ़ोन दबाकर फिर बोलें।',
    network: 'आवाज़ से लिखने के लिए इंटरनेट चाहिए। कनेक्शन जांचकर फिर कोशिश करें।',
    langUnsupported: 'यह ब्राउज़र इस भाषा को आवाज़ से नहीं पहचान सकता। कृपया संदेश टाइप करें।',
    failed: 'आवाज़ इनपुट अचानक रुक गया। कृपया फिर कोशिश करें।',
  },
  te: {
    start: 'వాయిస్‌తో టైప్ చేయండి', stop: 'వినడం ఆపండి', listening: 'వింటున్నాను… ఇప్పుడు మాట్లాడండి', processing: 'ప్రాసెస్ అవుతోంది…',
    unsupported: 'ఈ బ్రౌజర్‌లో వాయిస్ ఇన్‌పుట్ లేదు. దయచేసి మెసేజ్ టైప్ చేయండి, లేదా Chrome ప్రయత్నించండి.',
    denied: 'మైక్రోఫోన్ అనుమతి లేదు. ఈ సైట్‌కు మైక్రోఫోన్ అనుమతి ఇచ్చి మళ్లీ ప్రయత్నించండి.',
    noMic: 'ఈ పరికరంలో మైక్రోఫోన్ కనిపించలేదు.',
    noSpeech: 'ఏమీ వినబడలేదు. మైక్రోఫోన్ నొక్కి మళ్లీ మాట్లాడండి.',
    network: 'వాయిస్ ఇన్‌పుట్‌కు ఇంటర్నెట్ కావాలి. కనెక్షన్ చూసి మళ్లీ ప్రయత్నించండి.',
    langUnsupported: 'ఈ బ్రౌజర్ ఈ భాషను వాయిస్‌తో గుర్తించలేదు. దయచేసి మెసేజ్ టైప్ చేయండి.',
    failed: 'వాయిస్ ఇన్‌పుట్ అకస్మాత్తుగా ఆగింది. దయచేసి మళ్లీ ప్రయత్నించండి.',
  },
};

const ERROR_KEY = {
  'not-allowed': 'denied', 'service-not-allowed': 'denied', 'audio-capture': 'noMic',
  'no-speech': 'noSpeech', network: 'network', 'language-not-supported': 'langUnsupported',
};

const LANGUAGE_NAMES = { en: 'English', hi: 'हिंदी', te: 'తెలుగు' };

/**
 * Language picker and microphone button. The language is the app-wide language, so the
 * spoken language, the assistant's answers and the read-aloud voice always agree.
 *
 * Props: onTranscript(text) gets the words heard so far (interim and final);
 *        onStateChange({ state: 'idle' | 'listening' | 'processing', message }) reports status.
 */
export default function VoiceInput({ onTranscript, onStateChange, onListeningStart, showLanguage = true, controlRef = null }) {
  const { language, setLanguage } = useTranslation();
  const w = WORDS[language] || WORDS.en;
  const [state, setState] = useState('idle');
  const recogRef = useRef(null);
  const heardRef = useRef(false);
  const callbacks = useRef({});
  callbacks.current = { onTranscript, onStateChange, onListeningStart };

  // Lets the page stop the microphone, for example when the message is sent.
  const abort = () => {
    const current = recogRef.current;
    recogRef.current = null; // anything heard after this is ignored
    current?.abort?.();
    setState('idle');
    callbacks.current.onStateChange?.({ state: 'idle', message: '' });
  };
  if (controlRef) controlRef.current = { abort };

  const SpeechRecognition = typeof window !== 'undefined' && (window.SpeechRecognition || window.webkitSpeechRecognition);

  const report = (nextState, message = '') => {
    setState(nextState);
    callbacks.current.onStateChange?.({ state: nextState, message });
  };

  // Changing language while listening would keep the old language, so stop first.
  useEffect(() => () => { recogRef.current?.abort?.(); }, [language]);
  useEffect(() => () => { recogRef.current?.abort?.(); }, []);

  const start = () => {
    if (!SpeechRecognition) { report('idle', w.unsupported); return; }
    const recog = new SpeechRecognition();
    recog.lang = RECOGNITION_LANG[language] || 'en-IN';
    recog.continuous = false;
    recog.interimResults = true;
    recog.maxAlternatives = 1;
    heardRef.current = false;
    let failed = false;

    recog.onstart = () => { callbacks.current.onListeningStart?.(); report('listening'); };
    recog.onresult = (event) => {
      if (recogRef.current !== recog) return;
      let text = '';
      for (let i = 0; i < event.results.length; i += 1) text += event.results[i][0].transcript;
      text = text.trim();
      if (text) { heardRef.current = true; callbacks.current.onTranscript?.(text); }
      if (event.results[event.results.length - 1]?.isFinal) report('processing');
    };
    recog.onerror = (event) => {
      if (recogRef.current !== recog) return;
      failed = true;
      if (event.error === 'aborted') { report('idle'); return; }
      report('idle', w[ERROR_KEY[event.error] || 'failed']);
    };
    recog.onend = () => {
      if (recogRef.current !== recog) return;
      recogRef.current = null;
      if (!failed) report('idle', heardRef.current ? '' : w.noSpeech);
    };

    recogRef.current = recog;
    try { recog.start(); } catch { report('idle', w.failed); }
  };

  const stop = () => {
    if (!recogRef.current) return;
    report('processing');
    recogRef.current.stop();
  };

  const busy = state !== 'idle';
  const label = state === 'listening' ? w.stop : state === 'processing' ? w.processing : w.start;

  return (
    <div className="flex items-center gap-2">
      {showLanguage && (
        <select
          aria-label="Language"
          value={language}
          onChange={(e) => setLanguage(e.target.value)}
          className="h-11 rounded-xl border border-border bg-navy px-3 text-sm font-medium text-ink focus:border-teal-400 focus:outline-none focus:ring-1 focus:ring-teal-400"
        >
          {Object.entries(LANGUAGE_NAMES).map(([code, name]) => (
            <option key={code} value={code}>{name}</option>
          ))}
        </select>
      )}

      <button
        type="button"
        onClick={state === 'listening' ? stop : start}
        disabled={state === 'processing'}
        aria-label={label}
        aria-pressed={state === 'listening'}
        title={label}
        className={`h-11 w-11 shrink-0 rounded-xl border flex items-center justify-center transition ${
          state === 'listening'
            ? 'bg-verdict-danger border-verdict-danger text-white ring-2 ring-verdict-danger/40'
            : 'bg-navy border-border text-ink-muted hover:text-ink hover:border-teal-400/50'
        } ${busy ? '' : ''} disabled:opacity-70`}
      >
        {state === 'processing' ? <Loader2 className="w-5 h-5 animate-spin" />
          : state === 'listening' ? <Square className="w-4 h-4 fill-current" />
          : <Mic className="w-5 h-5" />}
      </button>
    </div>
  );
}

export function voiceStatusText(language, state) {
  const w = WORDS[language] || WORDS.en;
  return state === 'listening' ? w.listening : state === 'processing' ? w.processing : '';
}
