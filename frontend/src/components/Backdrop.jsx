import React, { useEffect, useRef } from 'react';

// Decorative only. The faded messages are made-up examples of common scam lines.
const BUBBLES = [
  ['You won Rs 50,000! Enter PIN', 'left', 14, 0],
  ['KYC expires today', 'right', 20, 2.5],
  ['Share the OTP now', 'left', 46, 5],
  ['Your power will be cut', 'right', 52, 1],
  ['You are under digital arrest', 'left', 76, 3.5],
  ['Scan this QR to get refund', 'right', 80, 6],
];

export default function Backdrop({ showBubbles }) {
  const ref = useRef(null);

  useEffect(() => {
    const move = (e) => {
      ref.current?.style.setProperty('--mx', `${e.clientX}px`);
      ref.current?.style.setProperty('--my', `${e.clientY}px`);
    };
    window.addEventListener('pointermove', move, { passive: true });
    return () => window.removeEventListener('pointermove', move);
  }, []);

  return (
    <div ref={ref} className="backdrop" aria-hidden="true">
      <div className="bd-wash bd-wash-1" />
      <div className="bd-wash bd-wash-2" />
      <div className="bd-dots" />
      <div className="bd-dots bd-spot" />
      <div className="bd-radar" />
      {showBubbles && BUBBLES.map(([text, side, top, delay]) => (
        <span key={text} className="bd-bubble" style={{ [side]: '1.5%', top: `${top}%`, animationDelay: `-${delay}s` }}>
          <b>!</b>{text}
        </span>
      ))}
    </div>
  );
}
