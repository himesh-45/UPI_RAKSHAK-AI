import React, { useState } from 'react';

// All messages are fictional practice examples.
const ROUNDS = [
  ['AX-REWARD', 'Congratulations! You won Rs 50,000 cashback. Enter your UPI PIN to receive it.', true, 'You never need a PIN to receive money. A PIN only sends it.'],
  ['VM-MYBANK', 'Rs 450.00 debited from A/c XX1234 at Grocery Mart. Not you? Call the number on the back of your card.', false, 'No link, no deadline, and it points you to a number you already have.'],
  ['+91 90000 00000', 'This is Police Cyber Cell. You are under digital arrest. Stay on the video call and transfer money for verification.', true, '"Digital arrest" does not exist in Indian law.'],
  ['JD-PARCEL', 'Your order has shipped and will arrive Tuesday. No action needed.', false, 'It asks for nothing.'],
  ['TX-POWER', 'Your electricity will be cut at 9:30 PM tonight. Call this mobile number immediately.', true, 'A short deadline and a personal number are classic pressure tactics.'],
];

export default function SpotTheScam() {
  const [i, setI] = useState(0);
  const [answer, setAnswer] = useState(null);
  const [score, setScore] = useState(0);
  const done = i >= ROUNDS.length;
  const [from, text, isScam, why] = ROUNDS[done ? 0 : i];

  const choose = (saysScam) => {
    setAnswer(saysScam);
    if (saysScam === isScam) setScore((s) => s + 1);
  };
  const next = () => { setI(i + 1); setAnswer(null); };
  const restart = () => { setI(0); setAnswer(null); setScore(0); };

  return (
    <section aria-label="Practice game: scam or safe" className="glass-card rounded-2xl p-5 sm:p-7 space-y-4">
      <div className="flex items-center justify-between gap-3">
        <h2 className="text-lg font-bold text-ink">Scam or safe? Test yourself</h2>
        <div className="flex gap-1.5" aria-hidden="true">
          {ROUNDS.map((_, n) => <span key={n} className={`w-5 h-1.5 rounded-full ${n < i ? 'bg-gold-500' : n === i ? 'bg-ink-muted' : 'bg-border'}`} />)}
        </div>
      </div>

      {done ? (
        <div className="pop-in space-y-3">
          <p className="text-3xl font-extrabold text-ink">{score} out of {ROUNDS.length}</p>
          <p className="text-sm text-ink-muted">{score === ROUNDS.length ? 'Sharp eyes. Share this with someone at home.' : 'Scammers count on one rushed moment. When unsure, check before you act.'}</p>
          <button type="button" onClick={restart} className="btn-teal-outline min-h-[44px] px-5 rounded-lg text-sm">Play again</button>
        </div>
      ) : (
        <>
          <div key={i} className="slide-in max-w-lg rounded-2xl rounded-tl-sm bg-navy-deep border border-border p-4">
            <p className="text-xs font-bold text-ink-muted mb-1">{from}</p>
            <p className="text-sm text-ink leading-relaxed">{text}</p>
          </div>
          {answer === null ? (
            <div className="grid grid-cols-2 gap-3 max-w-lg">
              <button type="button" onClick={() => choose(true)} className="min-h-[48px] rounded-xl border-2 border-verdict-danger text-verdict-danger font-bold hover:bg-verdict-danger/10">Scam</button>
              <button type="button" onClick={() => choose(false)} className="min-h-[48px] rounded-xl border-2 border-verdict-safe text-verdict-safe font-bold hover:bg-verdict-safe/10">Safe</button>
            </div>
          ) : (
            <div role="status" className="pop-in space-y-3">
              <p className="text-sm text-ink">
                <strong className={answer === isScam ? 'text-verdict-safe' : 'text-verdict-danger'}>{answer === isScam ? 'Correct. ' : 'Not quite. '}</strong>
                {why}
              </p>
              <button type="button" onClick={next} className="btn-gold-primary min-h-[44px] px-6 rounded-lg text-sm">{i === ROUNDS.length - 1 ? 'See my score' : 'Next message'}</button>
            </div>
          )}
        </>
      )}
    </section>
  );
}
