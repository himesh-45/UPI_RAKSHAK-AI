// Read-aloud helper with the workarounds Android and desktop Chrome need.
//  - voices load late, so wait for them before choosing one
//  - cancel() right before speak() can drop the new text, so pause briefly in between
//  - an utterance that nothing holds on to can be garbage-collected before it ends
//  - long text stops after about 15 seconds, so it is spoken one sentence at a time
//  - failures were silent, so every outcome is reported back

const LANG = { en: 'en-IN', hi: 'hi-IN', te: 'te-IN' };
const keepAlive = []; // holds utterances until they finish
let session = 0;

export function speechSupported() {
  return typeof window !== 'undefined' && 'speechSynthesis' in window && typeof SpeechSynthesisUtterance !== 'undefined';
}

function loadVoices(timeoutMs = 800) {
  const synth = window.speechSynthesis;
  const now = synth.getVoices();
  if (now.length) return Promise.resolve(now);
  return new Promise((resolve) => {
    const done = () => { synth.removeEventListener('voiceschanged', done); resolve(synth.getVoices()); };
    synth.addEventListener('voiceschanged', done);
    setTimeout(done, timeoutMs);
  });
}

/** Removes markdown, links and emoji so the voice reads only the words. */
export function plainTextForSpeech(markdown) {
  return String(markdown || '')
    .replace(/\[([^\]]+)\]\([^)]*\)/g, '$1')
    .replace(/https?:\/\/\S+/g, '')
    .replace(/[#*_`>~|]/g, '')
    .replace(/[\u{1F300}-\u{1FAFF}\u{2600}-\u{27BF}\u{FE0F}]/gu, '')
    .replace(/^\s*[-\u2022]\s+/gm, '')
    .replace(/\s+/g, ' ')
    .trim();
}

export function splitSentences(text, maxLen = 180) {
  const parts = String(text).replace(/\s+/g, ' ').trim().split(/(?<=[.!?\u0964])\s+/);
  const out = [];
  for (const part of parts) {
    let rest = part;
    while (rest.length > maxLen) {
      let cut = rest.lastIndexOf(' ', maxLen);
      if (cut < 40) cut = maxLen;
      out.push(rest.slice(0, cut).trim());
      rest = rest.slice(cut).trim();
    }
    if (rest) out.push(rest);
  }
  return out;
}

export function stopSpeaking() {
  session += 1;
  if (speechSupported()) window.speechSynthesis.cancel();
  keepAlive.length = 0;
}

/**
 * Speak `text` in en/hi/te. Callbacks: onStart(), onEnd(), onError(kind).
 * kind: 'unsupported' | 'no-voice' | 'silent' | 'failed'
 */
export async function speak(text, language, { onStart, onEnd, onError } = {}) {
  if (!speechSupported()) { onError?.('unsupported'); return; }
  const synth = window.speechSynthesis;
  const mine = ++session;
  const lang = LANG[language] || 'en-IN';
  const prefix = lang.slice(0, 2);

  if (synth.speaking || synth.pending) { synth.cancel(); await new Promise((r) => setTimeout(r, 120)); }
  if (mine !== session) return;
  synth.resume(); // Chrome sometimes leaves the queue paused

  const voices = await loadVoices();
  if (mine !== session) return;
  const voice = voices.find((v) => v.lang.replace('_', '-').toLowerCase() === lang.toLowerCase())
    || voices.find((v) => v.lang.replace('_', '-').toLowerCase().startsWith(prefix));
  // Android often lists no voices at all and still speaks, so only give up when voices exist but none fit.
  if (!voice && voices.length && prefix !== 'en') { onError?.('no-voice'); return; }

  const chunks = splitSentences(text);
  if (!chunks.length) { onEnd?.(); return; }

  let started = false;
  const watchdog = setTimeout(() => {
    if (!started && mine === session) { stopSpeaking(); onError?.('silent'); }
  }, 4000);

  chunks.forEach((chunk, i) => {
    const u = new SpeechSynthesisUtterance(chunk);
    u.lang = lang;
    u.rate = 0.9;
    if (voice) u.voice = voice;
    u.onstart = () => { if (!started) { started = true; clearTimeout(watchdog); onStart?.(); } };
    u.onend = () => {
      const k = keepAlive.indexOf(u); if (k >= 0) keepAlive.splice(k, 1);
      if (i === chunks.length - 1 && mine === session) onEnd?.();
    };
    u.onerror = (e) => {
      clearTimeout(watchdog);
      if (e.error === 'canceled' || e.error === 'interrupted') return;
      if (mine === session) { stopSpeaking(); onError?.(e.error === 'language-unavailable' || e.error === 'voice-unavailable' ? 'no-voice' : 'failed'); }
    };
    keepAlive.push(u);
    synth.speak(u);
  });
}
