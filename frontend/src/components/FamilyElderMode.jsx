import React, { useState, useEffect } from 'react';
import { Volume2, VolumeX, Eye, PhoneCall, ShieldCheck, HelpCircle, CheckCircle2 } from 'lucide-react';
import { speak, stopSpeaking, speechSupported as canSpeakHere } from '../utils/speech';

export default function FamilyElderMode({
  isElderMode,
  setIsElderMode,
  language = 'en',
  onCheckMessage = null,
  onEmergency = null,
  onHelp = null,
  activeVerdict = null,
  activeAdvice = null,
  hideListen = false
}) {
  const [isPlaying, setIsPlaying] = useState(false);
  const [speechProblem, setSpeechProblem] = useState(false);
  const speechSupported = canSpeakHere();

  const speakText = (textToRead) => {
    if (!speechSupported || !textToRead) return;
    if (isPlaying) { stopSpeaking(); setIsPlaying(false); return; }
    setSpeechProblem(false);
    setIsPlaying(true);
    speak(textToRead, language, {
      onEnd: () => setIsPlaying(false),
      onError: () => { setIsPlaying(false); setSpeechProblem(true); },
    });
  };

  // Elder Mode reads each new result aloud by itself.
  useEffect(() => {
    if (isElderMode && activeVerdict) {
      const readout = language === 'hi'
        ? `सावधान: परिणाम है ${activeVerdict}. ${activeAdvice || 'कोई भी पिन दर्ज न करें।'}`
        : (language === 'te'
          ? `హెచ్చరిక: విశ్లేషణ ఫలితం ${activeVerdict}. ${activeAdvice || 'పిన్ ఎంటర్ చేయవద్దు.'}`
          : `Warning: Verdict is ${activeVerdict}. ${activeAdvice || 'Never enter your UPI PIN.'}`);
      setIsPlaying(true);
      speak(readout, language, {
        onEnd: () => setIsPlaying(false),
        onError: () => { setIsPlaying(false); setSpeechProblem(true); },
      });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeVerdict, isElderMode]);

  useEffect(() => () => stopSpeaking(), []);

  const labels = {
    en: {
      toggle: "Elder Mode",
      btn1: "Check a Message",
      btn2: "Call 1930 Helpline",
      btn3: "Is This Safe?",
      listen: "Read Aloud",
      stop: "Stop Voice",
      sub: "Simplified high-contrast view for elders",
      speechProblem: "Could not play the voice. Check the media volume and that this phone has a voice for this language."
    },
    hi: {
      toggle: "बुज़ुर्ग मोड",
      btn1: "संदेश की जांच करें",
      btn2: "1930 पर तुरंत कॉल करें",
      btn3: "क्या यह सुरक्षित है?",
      listen: "आवाज़ में सुनें",
      stop: "आवाज़ रोकें",
      sub: "बुजुर्गों के लिए सरल और बड़ा डिस्प्ले",
      speechProblem: "आवाज़ नहीं चल सकी। मीडिया वॉल्यूम देखें और जांचें कि फ़ोन में इस भाषा की आवाज़ है।"
    },
    te: {
      toggle: "పెద్దల మోడ్",
      btn1: "మెసేజ్ తనిఖీ చేయండి",
      btn2: "1930 కు కాల్ చేయండి",
      btn3: "ఇది సురక్షితమేనా?",
      listen: "వాయిస్ వినండి",
      stop: "ఆపండి",
      sub: "పెద్దవారి కోసం సరళమైన డిస్ప్లే",
      speechProblem: "వాయిస్ ప్లే కాలేదు. మీడియా వాల్యూమ్ చూడండి, ఈ భాషకు ఫోన్‌లో వాయిస్ ఉందో సరిచూడండి."
    }
  };

  const l = labels[language] || labels.en;

  return (
    <div className="w-full select-none">
      {/* Top Elder Mode Bar */}
      <div className="flex items-center justify-between p-2 rounded-xl bg-navy-surface border border-border">
        <div className="flex items-center gap-2">
          <button
            onClick={() => setIsElderMode(!isElderMode)}
            className={`flex items-center gap-2 px-3 py-1.5 rounded-lg text-xs font-bold transition-all min-h-[44px] ${
              isElderMode
                ? 'bg-gradient-to-r from-gold-500 to-gold-400 text-navy-deep shadow-md font-mono'
                : 'bg-navy text-ink-muted hover:bg-navy-raised border border-border'
            }`}
          >
            <Eye className="w-4 h-4" />
            <span>{l.toggle}: {isElderMode ? 'ON' : 'OFF'}</span>
          </button>
          <span className="text-[11px] text-ink-muted hidden sm:inline">{l.sub}</span>
        </div>

        {speechSupported && !hideListen && (
          <button
            onClick={() => speakText(activeAdvice || (language === 'hi' ? "नमस्ते। मैं रक्षक हूँ। मदद के लिए 1930 डायल करें।" : "Hello. I am Rakshak. Dial 1930 for cyber fraud help."))}
            className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-bold border transition-all min-h-[44px] ${
              isPlaying
                ? 'bg-verdict-danger text-white border-verdict-danger animate-pulse'
                : 'bg-navy text-gold-400 border border-gold-500/40 hover:bg-navy-raised'
            }`}
          >
            {isPlaying ? <VolumeX className="w-4 h-4" /> : <Volume2 className="w-4 h-4" />}
            <span>{isPlaying ? l.stop : l.listen}</span>
          </button>
        )}
      </div>

      {speechProblem && (
        <p role="status" className="mt-2 text-xs text-ink-muted">{l.speechProblem}</p>
      )}

      {/* Simplified 3-Button Elder Home Grid (Active when Elder Mode is ON) */}
      {isElderMode && (
        <div className="mt-3 p-3 bg-navy-surface border-2 border-gold-500 rounded-2xl animate-fadeIn space-y-3">
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
            {/* Big Action 1: Check Message */}
            <button
              onClick={onCheckMessage}
              className="p-3.5 rounded-xl bg-navy border-2 border-teal text-ink font-bold text-sm sm:text-base flex items-center justify-center gap-2 hover:bg-navy-raised transition-all min-h-[48px] shadow-lg shadow-teal-950/40"
            >
              <ShieldCheck className="w-5 h-5 text-teal shrink-0" />
              <span>{l.btn1}</span>
            </button>

            {/* Big Action 2: Call 1930 */}
            <a
              href="tel:1930"
              className="p-3.5 rounded-xl bg-verdict-danger hover:bg-[#E11D48] text-white font-bold text-sm sm:text-base flex items-center justify-center gap-2 transition-all min-h-[48px] shadow-lg shadow-rose-950/50"
            >
              <PhoneCall className="w-5 h-5 shrink-0" />
              <span>{l.btn2}</span>
            </a>

            {/* Big Action 3: Is This Safe */}
            <button
              onClick={onHelp}
              className="p-3.5 rounded-xl bg-navy border-2 border-gold-500 text-ink font-bold text-sm sm:text-base flex items-center justify-center gap-2 hover:bg-navy-raised transition-all min-h-[48px] shadow-lg shadow-amber-950/40"
            >
              <HelpCircle className="w-5 h-5 text-gold-400 shrink-0" />
              <span>{l.btn3}</span>
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
