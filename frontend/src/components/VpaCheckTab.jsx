import React, { useRef, useState } from 'react';
import { ShieldCheck, ShieldAlert, AlertTriangle, ArrowRight, Info } from 'lucide-react';
import { analyzeVpa, lookupReputation } from '../api/client';
import { upiFormatProblem, MAX_UPI_ID_LENGTH } from '../utils/upiId';

export default function VpaCheckTab() {
  const [vpa, setVpa] = useState('');
  const [payeeName, setPayeeName] = useState('');
  const [amount, setAmount] = useState('');
  const [isCollect, setIsCollect] = useState(false);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');           // the check could not be completed (technical)
  const [fieldError, setFieldError] = useState('');  // what is wrong with the typed UPI ID
  const checking = useRef(false);

  const handleVerify = async (e) => {
    e.preventDefault();
    if (checking.current) return; // one check at a time
    const problem = upiFormatProblem(vpa);
    if (problem) {
      setFieldError(problem);
      setError('');
      setResult(null);
      return;
    }
    checking.current = true;
    setFieldError('');
    setError('');
    setLoading(true);
    setResult(null);

    try {
      const [data, repData] = await Promise.all([
        analyzeVpa(vpa.trim(), payeeName.trim(), amount, isCollect),
        lookupReputation('vpa', vpa.trim()).catch(() => null)
      ]);
      setResult({ ...data, community_reputation: repData });
    } catch (err) {
      setError(err.message || 'The UPI ID could not be checked. Please try again.');
    } finally {
      checking.current = false;
      setLoading(false);
    }
  };

  const handleQuickFill = (demoVpa, demoName, demoAmt, demoCollect) => {
    setVpa(demoVpa);
    setPayeeName(demoName);
    setAmount(demoAmt);
    setIsCollect(demoCollect);
    setError('');
    setFieldError('');
    setResult(null);
  };

  return (
    <div className="space-y-6 text-ink">
      {/* Introduction Card */}
      <div className="bg-navy-surface/90 p-5 rounded-2xl border border-border">
        <div className="flex items-start gap-3">
          <div className="p-2.5 rounded-xl bg-navy text-teal border border-border">
            <ShieldCheck className="w-6 h-6" />
          </div>
          <div>
            <h3 className="text-base font-bold text-ink">
              UPI ID (VPA) Pre-Payment Safe-Check
            </h3>
            <p className="text-xs text-ink-muted mt-1 leading-relaxed">
              Verify unknown UPI IDs and payment requests before authorizing transactions. We audit the banking PSP handle, flag brand impersonation tricks in personal handles, and alert you against dangerous collect-request scams.
            </p>
          </div>
        </div>

        {/* Quick Demo Buttons */}
        <div className="mt-4 pt-3 border-t border-border flex flex-wrap gap-2 items-center text-xs">
          <span className="text-ink-muted text-[11px] font-medium">Quick Demo Samples:</span>
          <button
            onClick={() => handleQuickFill('sbi-helpline-refund@ybl', 'SBI Customer Support', '15000', true)}
            className="px-2.5 py-1 rounded-lg bg-verdict-danger/15 hover:bg-verdict-danger/25 text-rose-600 dark:text-rose-300 border border-verdict-danger/30 font-medium transition-colors"
          >
            Impersonation Collect Trap
          </button>
          <button
            onClick={() => handleQuickFill('rahul.verma@okhdfcbank', 'Rahul Verma', '450', false)}
            className="px-2.5 py-1 rounded-lg bg-verdict-safe/15 hover:bg-verdict-safe/25 text-verdict-safe border border-verdict-safe/30 font-medium transition-colors"
          >
            Ordinary Personal ID
          </button>
        </div>
      </div>

      {/* Verification Form */}
      <form onSubmit={handleVerify} className="bg-navy-surface/90 p-6 rounded-2xl border border-border space-y-4">
        <div>
          <label className="text-xs font-semibold text-ink-muted block mb-1.5">
            UPI ID / VPA <span className="text-verdict-danger">*</span>
          </label>
          <input
            type="text"
            autoCapitalize="none"
            autoCorrect="off"
            spellCheck="false"
            value={vpa}
            onChange={(e) => { setVpa(e.target.value); if (fieldError) setFieldError(''); }}
            maxLength={MAX_UPI_ID_LENGTH + 40}
            aria-invalid={Boolean(fieldError)}
            aria-describedby={fieldError ? 'vpa-field-error' : undefined}
            placeholder="e.g. name@oksbi, phonepe-support@ybl, 9876543210@paytm"
            className={`w-full bg-navy border rounded-xl px-4 py-2.5 text-sm text-ink placeholder:text-ink-faint focus:outline-none font-mono ${fieldError ? 'border-verdict-suspicious focus:border-verdict-suspicious' : 'border-border focus:border-teal'}`}
          />
          {fieldError && (
            <p id="vpa-field-error" role="alert" className="mt-1.5 text-xs font-semibold text-verdict-suspicious">{fieldError}</p>
          )}
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="text-xs font-semibold text-ink-muted block mb-1.5">
              Claimed Payee / Display Name (Optional)
            </label>
            <input
              type="text"
              value={payeeName}
              onChange={(e) => setPayeeName(e.target.value)}
              placeholder="e.g. SBI Customer Support, OLX Buyer"
              className="w-full bg-navy border border-border rounded-xl px-4 py-2 text-sm text-ink placeholder:text-ink-faint focus:outline-none focus:border-teal"
            />
          </div>

          <div>
            <label className="text-xs font-semibold text-ink-muted block mb-1.5">
              Requested Amount in ₹ (Optional)
            </label>
            <input
              type="number"
              inputMode="numeric"
              min="0"
              value={amount}
              onChange={(e) => setAmount(e.target.value)}
              placeholder="e.g. 5000"
              className="w-full bg-navy border border-border rounded-xl px-4 py-2 text-sm text-ink placeholder:text-ink-faint focus:outline-none focus:border-teal font-mono"
            />
          </div>
        </div>

        {/* Collect Request Checkbox */}
        <div className="bg-navy p-4 rounded-xl border border-border flex items-start gap-3">
          <input
            type="checkbox"
            id="isCollectReq"
            checked={isCollect}
            onChange={(e) => setIsCollect(e.target.checked)}
            className="mt-1 w-4 h-4 rounded border-border bg-navy text-verdict-danger focus:ring-verdict-danger/20"
          />
          <label htmlFor="isCollectReq" className="text-xs text-ink-muted cursor-pointer">
            <span className="font-bold text-ink block">
              Is someone asking YOU to pay, through a "payment request" in your UPI app?
            </span>
            Tick this only if your UPI app shows "Payment request from…" or asks you to approve and enter your PIN. If you are simply sending money to this ID, leave it unticked.
          </label>
        </div>

        {error && (
          <div role="alert" className="p-3 rounded-lg bg-verdict-danger/15 border border-verdict-danger/30 text-xs text-rose-600 dark:text-rose-300">
            <span className="font-bold block">The check could not be completed</span>
            {error}
          </div>
        )}

        <button
          type="submit"
          disabled={loading}
          className="btn-gold-primary w-full py-3 rounded-xl text-sm font-bold shadow-lg transition-all flex items-center justify-center gap-2"
        >
          {loading ? 'Analyzing UPI Handle...' : 'Safe-Check This UPI ID'}
          <ArrowRight className="w-4 h-4" />
        </button>
      </form>

      {/* Analysis Results */}
      {result && (() => {
        const invalid = result.outcome === 'invalid_format' || result.is_valid_format === false;
        const tone = invalid
          ? { card: 'border-border border-t-2 border-t-verdict-suspicious', chip: 'bg-verdict-suspicious/15 text-verdict-suspicious border border-verdict-suspicious/40', banner: 'bg-verdict-suspicious/10 text-ink border border-verdict-suspicious/40', Icon: Info, icon: 'text-verdict-suspicious' }
          : result.verdict === 'HIGH RISK'
          ? { card: 'border-verdict-danger/60 border-t-2 border-t-verdict-danger', chip: 'bg-verdict-danger/15 text-verdict-danger border border-verdict-danger/40', banner: 'bg-verdict-danger/15 text-rose-600 dark:text-rose-300 border border-verdict-danger/40', Icon: ShieldAlert, icon: 'text-verdict-danger' }
          : result.verdict === 'SUSPICIOUS'
          ? { card: 'border-verdict-suspicious/60 border-t-2 border-t-verdict-suspicious', chip: 'bg-verdict-suspicious/15 text-verdict-suspicious border border-verdict-suspicious/40', banner: 'bg-verdict-suspicious/15 text-verdict-suspicious border border-verdict-suspicious/40', Icon: AlertTriangle, icon: 'text-verdict-suspicious' }
          // Valid format and nothing found: neutral, never a green "safe".
          : { card: 'border-border border-t-2 border-t-teal', chip: 'bg-navy text-ink border border-border', banner: 'bg-navy text-ink border border-border', Icon: Info, icon: 'text-teal' };
        const chipText = invalid ? 'NOT A VALID UPI ID' : result.verdict === 'NO INDICATORS' ? 'NO SUSPICIOUS INDICATORS FOUND' : result.verdict;
        return (
        <div className={`p-6 rounded-2xl border bg-navy-surface transition-all animate-fade-in ${tone.card}`}>
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-4 border-b border-border">
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <span className={`px-3 py-1 rounded-full text-xs font-black tracking-wider ${tone.chip}`}>{chipText}</span>
                {!invalid && (
                  <span className="text-xs text-ink-muted font-mono">Indicator score: {result.risk_score} / 100</span>
                )}
              </div>
              <h4 className="text-lg font-bold text-ink font-mono mt-2 break-all">{result.vpa}</h4>
            </div>

            {!invalid && (
              <div className="sm:text-right sm:border-l sm:border-border sm:pl-4">
                <span className="text-[11px] text-ink-muted uppercase tracking-wider block">Handle</span>
                <span className="text-xs font-semibold text-ink">{result.provider}</span>
              </div>
            )}
          </div>

          <div className={`mt-4 p-3.5 rounded-xl text-xs font-medium flex items-start gap-2.5 ${tone.banner}`}>
            <tone.Icon className={`w-5 h-5 shrink-0 ${tone.icon}`} />
            <span>{result.warning_notice}</span>
          </div>

          {/* Community Consensus Reputation Banner */}
          {!invalid && result.community_reputation && (
            <div className="mt-3 p-3 rounded-xl bg-navy border border-border flex items-center justify-between text-xs">
              <div className="flex items-center gap-2">
                <span className="text-ink-muted font-semibold">Community Reputation:</span>
                <span className={`px-2 py-0.5 rounded text-[10px] font-bold uppercase ${
                  result.community_reputation.reputation_status === 'KNOWN_SCAM'
                    ? 'bg-verdict-danger/15 text-verdict-danger border border-verdict-danger/40'
                    : result.community_reputation.reputation_status === 'WHITELISTED'
                    ? 'bg-verdict-safe/15 text-verdict-safe border border-verdict-safe/40'
                    : result.community_reputation.reputation_status === 'PENDING_CONSENSUS'
                    ? 'bg-verdict-suspicious/15 text-verdict-suspicious border border-verdict-suspicious/40'
                    : 'bg-navy-raised text-ink-muted'
                }`}>
                  {result.community_reputation.reputation_status}
                </span>
              </div>
              <span className="text-[11px] text-ink-muted">
                {result.community_reputation.distinct_reporters || 0} distinct reporters
              </span>
            </div>
          )}

          {/* Reasons List */}
          <div className="mt-4 space-y-2">
            <span className="text-xs font-bold text-ink-muted block">{invalid ? 'What is wrong:' : 'What we looked at:'}</span>
            <ul className="space-y-1.5">
              {result.reasons.map((r, i) => (
                <li key={i} className="text-xs text-ink flex items-start gap-2">
                  <span className="text-teal font-bold">•</span>
                  <span>{r}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>
        );
      })()}
    </div>
  );
}
