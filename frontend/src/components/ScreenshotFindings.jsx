import React from 'react';
import { AlertTriangle, FileSearch, ImageOff } from 'lucide-react';

const ENTITY_LABELS = [
  ['urls', 'Links'],
  ['phone_numbers', 'Phone numbers'],
  ['upi_vpas', 'UPI IDs'],
  ['amounts', 'Amounts'],
  ['keywords', 'Warning words'],
];

// Shown instead of a verdict when the screenshot had nothing readable. It must not look like "safe".
export function UnreadableScreenshot({ report, onTryAgain }) {
  const info = report.image_analysis;
  return (
    <section role="alert" className="glass-card rounded-2xl p-5 sm:p-7 space-y-4 border border-verdict-suspicious/50">
      <div className="flex items-start gap-3">
        <ImageOff className="w-6 h-6 text-verdict-suspicious shrink-0 mt-1" />
        <div>
          <h2 className="text-xl sm:text-2xl font-extrabold text-ink">
            {info.status === 'ocr_unavailable' ? 'This server cannot read images right now' : 'We could not read this screenshot'}
          </h2>
          <p className="mt-1 text-sm text-ink-muted">{info.message}</p>
        </div>
      </div>
      <p className="text-sm text-ink font-semibold">No verdict was given. That is not the same as "safe".</p>
      <ul className="text-sm text-ink-muted list-disc pl-5 space-y-1">
        {(report.recommended_actions || []).map((a) => <li key={a}>{a}</li>)}
      </ul>
      {onTryAgain && (
        <button type="button" onClick={onTryAgain} className="min-h-[44px] px-5 rounded-xl text-sm font-semibold border border-border bg-navy-surface text-ink hover:border-gold-500">
          Choose another screenshot
        </button>
      )}
    </section>
  );
}

// Shows what was actually read from the picture, so the verdict can be checked against its basis.
export default function ScreenshotFindings({ report }) {
  const info = report?.image_analysis;
  if (!info || info.status !== 'analyzed') return null;
  const found = ENTITY_LABELS.filter(([key]) => (info.entities?.[key] || []).length > 0);
  const lowText = info.characters_read < 40 && !info.qr_found;
  return (
    <section className="glass-card rounded-2xl p-5 sm:p-6 space-y-4">
      <div className="flex items-center gap-2">
        <FileSearch className="w-5 h-5 text-teal" />
        <h3 className="text-base font-bold text-ink">What we read from your screenshot</h3>
      </div>

      {lowText && (
        <p className="flex items-start gap-2 text-xs text-ink bg-verdict-suspicious/10 border border-verdict-suspicious/40 rounded-lg p-3">
          <AlertTriangle className="w-4 h-4 text-verdict-suspicious shrink-0 mt-0.5" />
          <span>Only a little text could be read, so this result may be incomplete. A sharper, full screenshot gives a better check.</span>
        </p>
      )}

      {found.length > 0 ? (
        <dl className="grid sm:grid-cols-2 gap-3 text-sm">
          {found.map(([key, label]) => (
            <div key={key}>
              <dt className="text-xs font-bold text-ink-muted">{label}</dt>
              <dd className="mt-1 flex flex-wrap gap-1.5">
                {info.entities[key].slice(0, 6).map((v) => (
                  <span key={v} className="px-2 py-0.5 rounded-md bg-navy-deep border border-border text-xs font-mono text-ink break-all">{v}</span>
                ))}
              </dd>
            </div>
          ))}
        </dl>
      ) : (
        <p className="text-sm text-ink-muted">No links, phone numbers, UPI IDs or amounts were found in the readable text.</p>
      )}

      {info.extracted_text && (
        <details className="text-sm">
          <summary className="cursor-pointer font-semibold text-ink-muted">Show the text we read ({info.characters_read} characters)</summary>
          <pre className="mt-2 p-3 rounded-lg bg-navy-deep border border-border text-xs text-ink whitespace-pre-wrap break-words max-h-56 overflow-auto">{info.extracted_text}</pre>
        </details>
      )}

      <p className="text-[11px] text-ink-faint leading-relaxed">{info.method} Reading is by OCR, so small or blurry text can be missed.</p>
    </section>
  );
}
