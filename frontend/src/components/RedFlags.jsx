import React from 'react';

// Instant keyword hints while typing. These are not the verdict: the server does the real analysis.
const RULES = [
  ['Rushing you', /\b(urgent(ly)?|immediately|today|tonight|within \d+|last chance|expires?)\b|तुरंत|వెంటనే/gi],
  ['Threat', /\b(block(ed)?|suspend(ed)?|deactivat\w*|arrest\w*|legal action|disconnect\w*|penalty)\b|ब्लॉक|गिरफ्तार|బ్లాక్|అరెస్ట్/gi],
  ['Asks for secrets', /\b(otp|pin|cvv|password)\b|ओटीपी|ఓటీపీ/gi],
  ['Link', /(https?:\/\/|www\.)\S+/gi],
  ['Money bait', /\b(prize|won|winner|lottery|cashback|refund|reward|free)\b|इनाम|లాటరీ/gi],
  ['Asks you to act', /\b(click|call|verify|update|pay|send|download|install|scan)\b/gi],
];

export default function RedFlags({ text }) {
  if (!text.trim()) return null;
  const found = RULES.map(([label, re]) => [label, text.match(re)]).filter(([, m]) => m);
  return (
    <div aria-live="polite" className="flex flex-wrap items-center gap-2 text-xs">
      <span className="text-ink-muted">{found.length ? 'Quick hints:' : 'No obvious warning words yet. Run the check to be sure.'}</span>
      {found.map(([label, m]) => (
        <span key={label} className="pop-in px-2.5 py-1 rounded-full font-semibold border border-verdict-danger/30 bg-verdict-danger/10 text-verdict-danger">
          {label}: <span className="font-normal break-all">{m[0].slice(0, 28)}</span>
        </span>
      ))}
    </div>
  );
}
