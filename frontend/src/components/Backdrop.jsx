import React from 'react';
import { Component as GradientBackground } from './ui/gradient-background-4';

// Quiet page background that stays behind all content.
export default function Backdrop() {
  return (
    <div className="fixed inset-0 -z-10 pointer-events-none" aria-hidden="true">
      <GradientBackground />
    </div>
  );
}
