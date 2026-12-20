// Translates text already on screen into Hindi or Telugu.
// Components keep writing English; this swaps each text node and label for its
// entry in phrases.json / patterns.js, and restores it when English is chosen.
// Mark a subtree with data-no-translate to leave it untouched.
import phrases from './phrases.json';
import patterns from './patterns';

const COLUMN = { hi: 0, te: 1 };
const ATTRS = ['placeholder', 'title', 'aria-label', 'alt'];
const SKIP = 'script, style, textarea, [data-no-translate]';

export function translate(source, language) {
  const col = COLUMN[language];
  if (col === undefined) return source;

  const key = source.replace(/\s+/g, ' ').trim();
  if (!key) return source;

  if (Object.hasOwn(phrases, key)) {
    const lead = source.match(/^\s*/)[0];
    const trail = source.match(/\s*$/)[0];
    return lead + phrases[key][col] + trail;
  }

  return patterns.reduce(
    (text, [regex, hi, te]) => text.replace(regex, col === 0 ? hi : te),
    source
  );
}

export function startAutoTranslate(language, root = document.body) {
  // node -> { source, shown }, so React updates are told apart from our own.
  const texts = new WeakMap();
  const attrs = new WeakMap();

  const render = (record, current) => {
    const source = record && record.shown === current ? record.source : current;
    return { source, shown: translate(source, language) };
  };

  const doText = (node) => {
    if (node.parentElement?.closest(SKIP)) return;
    const next = render(texts.get(node), node.nodeValue);
    texts.set(node, next);
    if (node.nodeValue !== next.shown) node.nodeValue = next.shown;
  };

  const doAttrs = (el) => {
    if (el.closest('[data-no-translate]')) return;
    for (const name of ATTRS) {
      const current = el.getAttribute(name);
      if (current === null) continue;
      const records = attrs.get(el) || {};
      records[name] = render(records[name], current);
      attrs.set(el, records);
      if (current !== records[name].shown) el.setAttribute(name, records[name].shown);
    }
  };

  const walk = (node) => {
    if (node.nodeType === Node.TEXT_NODE) return doText(node);
    if (node.nodeType !== Node.ELEMENT_NODE) return;
    doAttrs(node);
    node.childNodes.forEach(walk);
  };

  walk(root);

  const observer = new MutationObserver((mutations) => {
    for (const m of mutations) {
      if (m.type === 'childList') m.addedNodes.forEach(walk);
      else if (m.type === 'characterData') doText(m.target);
      else doAttrs(m.target);
    }
  });
  observer.observe(root, {
    subtree: true,
    childList: true,
    characterData: true,
    attributes: true,
    attributeFilter: ATTRS,
  });

  return () => {
    observer.disconnect();
    // Put the English back before another language takes over.
    const restore = (node) => {
      const text = texts.get(node);
      if (text && node.nodeValue === text.shown) node.nodeValue = text.source;
      const records = attrs.get(node);
      if (records) {
        for (const [name, r] of Object.entries(records)) {
          if (node.getAttribute(name) === r.shown) node.setAttribute(name, r.source);
        }
      }
      node.childNodes.forEach(restore);
    };
    restore(root);
  };
}
