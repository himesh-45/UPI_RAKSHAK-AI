import React, { useEffect, useState } from 'react';
import { KeyRound, Volume2, VolumeX, MessageCircle } from 'lucide-react';
import { speak, stopSpeaking, speechSupported } from '../utils/speech';

// Words for the three helpers, in the three languages the app supports.
const WORDS = {
  en: {
    pinTitle: 'Do not enter your PIN',
    pinBody: 'Entering your UPI PIN sends money out of your account. You never need a PIN to receive money. If a request asks you to approve it or enter your PIN to get money, decline it.',
    scam: 'This looks like a scam.',
    caution: 'Be careful with this.',
    unsure: 'Not enough to judge.',
    listen: 'Listen',
    stop: 'Stop',
    family: 'Warn my family',
    noVoice: 'This phone has no English voice installed. Add one in the phone settings under text-to-speech.',
    silent: 'No sound came out. Turn up the media volume and check that a text-to-speech engine is installed.',
    shareIntro: 'UPI Rakshak warning:',
    shareBody: 'A message I received looks like a scam',
    shareAdvice: 'Do not enter your PIN, open the link or share an OTP. If money is lost, call 1930 straight away.',
    shareCheck: 'Check a message here:',
  },
  hi: {
    pinTitle: 'अपना PIN न डालें',
    pinBody: 'UPI PIN डालने से आपके खाते से पैसे कट जाते हैं। पैसे पाने के लिए PIN की ज़रूरत कभी नहीं होती। अगर कोई अनुरोध पैसे पाने के लिए उसे मंज़ूर करने या PIN डालने को कहे, तो उसे अस्वीकार करें।',
    scam: 'यह धोखाधड़ी लगती है।',
    caution: 'इससे सावधान रहें।',
    unsure: 'पक्का कहना मुश्किल है।',
    listen: 'सुनें',
    stop: 'रोकें',
    family: 'परिवार को चेतावनी भेजें',
    noVoice: 'इस फ़ोन में हिंदी आवाज़ नहीं है। फ़ोन की सेटिंग में टेक्स्ट-टू-स्पीच से हिंदी आवाज़ जोड़ें।',
    silent: 'आवाज़ नहीं आई। मीडिया वॉल्यूम बढ़ाएं और देखें कि टेक्स्ट-टू-स्पीच इंजन इंस्टॉल है।',
    shareIntro: 'UPI रक्षक की चेतावनी:',
    shareBody: 'मुझे मिला एक संदेश धोखाधड़ी जैसा लगता है',
    shareAdvice: 'अपना PIN न डालें, लिंक न खोलें और OTP न बताएं। पैसे कट जाएं तो तुरंत 1930 पर कॉल करें।',
    shareCheck: 'यहाँ संदेश जाँचें:',
  },
  te: {
    pinTitle: 'మీ PIN ఎంటర్ చేయవద్దు',
    pinBody: 'UPI PIN ఎంటర్ చేస్తే మీ ఖాతా నుండి డబ్బు వెళ్తుంది. డబ్బు అందుకోవడానికి PIN అవసరం ఉండదు. డబ్బు కోసం దానిని ఆమోదించమని లేదా PIN ఎంటర్ చేయమని అడిగితే, తిరస్కరించండి.',
    scam: 'ఇది మోసంలా ఉంది.',
    caution: 'దీని పట్ల జాగ్రత్తగా ఉండండి.',
    unsure: 'ఖచ్చితంగా చెప్పలేం.',
    listen: 'వినండి',
    stop: 'ఆపండి',
    family: 'కుటుంబానికి హెచ్చరిక పంపండి',
    noVoice: 'ఈ ఫోన్‌లో తెలుగు వాయిస్ లేదు. ఫోన్ సెట్టింగ్స్‌లో టెక్స్ట్-టు-స్పీచ్ నుండి తెలుగు వాయిస్ జోడించండి.',
    silent: 'శబ్దం రాలేదు. మీడియా వాల్యూమ్ పెంచండి, టెక్స్ట్-టు-స్పీచ్ ఇంజిన్ ఉందో చూడండి.',
    shareIntro: 'UPI రక్షక్ హెచ్చరిక:',
    shareBody: 'నాకు వచ్చిన ఒక మెసేజ్ మోసంలా ఉంది',
    shareAdvice: 'మీ PIN ఎంటర్ చేయవద్దు, లింక్ తెరవవద్దు, OTP చెప్పవద్దు. డబ్బు పోతే వెంటనే 1930 కు కాల్ చేయండి.',
    shareCheck: 'ఇక్కడ మెసేజ్ తనిఖీ చేయండి:',
  },
};

/** True when the result is about being asked to approve or enter a PIN to receive money. */
export function needsPinWarning(report) {
  if (!report || report.verdict === 'SAFE') return false;
  if (report.detected_category === 'collect_request_fraud') return true;
  return (report.evidence || []).some((e) =>
    /collect|upi pin|enter (?:a |your )?pin|\bpin\b.*receive/i.test(e.signal || ''));
}

export function PinWarning({ language = 'en' }) {
  const w = WORDS[language] || WORDS.en;
  return (
    <div role="alert" className="rounded-xl border-2 border-verdict-danger bg-verdict-danger/10 p-4 flex items-start gap-3">
      <KeyRound className="w-6 h-6 text-verdict-danger shrink-0 mt-0.5" />
      <div>
        <p className="text-base font-extrabold text-verdict-danger">{w.pinTitle}</p>
        <p className="text-sm text-ink mt-1 leading-snug">{w.pinBody}</p>
      </div>
    </div>
  );
}

export default function ResultHelpers({ report, language = 'en' }) {
  const w = WORDS[language] || WORDS.en;
  const [speaking, setSpeaking] = useState(false);
  const [problem, setProblem] = useState('');
  const canSpeak = speechSupported();

  // Stop talking when a new result arrives, the language changes, or the card goes away.
  useEffect(() => {
    stopSpeaking();
    const reset = setTimeout(() => { setSpeaking(false); setProblem(''); }, 0);
    return () => { clearTimeout(reset); stopSpeaking(); };
  }, [report?.id, language]);

  if (!report) return null;
  const verdictLine = report.verdict === 'HIGH RISK' ? w.scam : report.verdict === 'SUSPICIOUS' ? w.caution : w.unsure;
  const pin = needsPinWarning(report);
  const spoken = pin ? `${verdictLine} ${w.pinTitle}. ${w.pinBody}` : `${verdictLine} ${report.recommended_actions?.[0] || ''}`;

  const toggleSpeech = () => {
    if (speaking) { stopSpeaking(); setSpeaking(false); return; }
    setProblem('');
    setSpeaking(true); // show Stop straight away; speak() reports back if it cannot start
    speak(spoken, language, {
      onEnd: () => setSpeaking(false),
      onError: (kind) => { setSpeaking(false); setProblem(kind === 'no-voice' ? w.noVoice : w.silent); },
    });
  };

  const category = (report.detected_category || '').replace(/_/g, ' ');
  const warnText = `${w.shareIntro} ${w.shareBody}${category ? ` (${category})` : ''}. ${w.shareAdvice}\n${w.shareCheck} ${window.location.origin}`;
  const warnHref = `https://wa.me/?text=${encodeURIComponent(warnText)}`;
  const shown = report.verdict !== 'SAFE';

  return (
    <div className="space-y-2">
      <div className="flex flex-wrap gap-2">
        {canSpeak && (
          <button type="button" onClick={toggleSpeech} className="btn-teal-outline min-h-[44px] px-4 rounded-lg text-sm flex items-center gap-2">
            {speaking ? <VolumeX className="w-4 h-4" /> : <Volume2 className="w-4 h-4" />}
            <span>{speaking ? w.stop : w.listen}</span>
          </button>
        )}
        {shown && (
          <a href={warnHref} target="_blank" rel="noopener noreferrer" className="btn-teal-outline min-h-[44px] px-4 rounded-lg text-sm flex items-center gap-2">
            <MessageCircle className="w-4 h-4" />
            <span>{w.family}</span>
          </a>
        )}
      </div>
      {problem && <p role="status" className="text-xs text-ink-muted">{problem}</p>}
    </div>
  );
}
