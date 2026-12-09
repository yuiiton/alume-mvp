/**
 * Renderiza Markdown básico para nós DOM usando exclusivamente createElement/createTextNode
 * (sem innerHTML), evitando qualquer risco de XSS em respostas de LLM.
 */

function parseInline(text) {
  const fragment = document.createDocumentFragment();
  const pattern = /(\*\*[^*]+\*\*|\*[^*\n]+\*|`[^`\n]+`)/g;
  let lastIndex = 0;
  let match;

  while ((match = pattern.exec(text)) !== null) {
    if (match.index > lastIndex) {
      fragment.append(document.createTextNode(text.slice(lastIndex, match.index)));
    }

    const token = match[0];
    if (token.startsWith('**') && token.endsWith('**') && token.length > 4) {
      const strong = document.createElement('strong');
      strong.append(parseInline(token.slice(2, -2)));
      fragment.append(strong);
    } else if (token.startsWith('*') && token.endsWith('*') && token.length > 2) {
      const em = document.createElement('em');
      em.append(parseInline(token.slice(1, -1)));
      fragment.append(em);
    } else if (token.startsWith('`') && token.endsWith('`') && token.length > 2) {
      const code = document.createElement('code');
      code.textContent = token.slice(1, -1);
      fragment.append(code);
    } else {
      fragment.append(document.createTextNode(token));
    }

    lastIndex = pattern.lastIndex;
  }

  if (lastIndex < text.length) {
    fragment.append(document.createTextNode(text.slice(lastIndex)));
  }

  return fragment;
}

export function renderMarkdown(markdownText) {
  const fragment = document.createDocumentFragment();
  const lines = String(markdownText ?? '').replace(/\r\n?/g, '\n').split('\n');

  let i = 0;
  while (i < lines.length) {
    const line = lines[i];
    const trimmed = line.trim();

    if (!trimmed) {
      i += 1;
      continue;
    }

    // Bloco de código ```
    if (trimmed.startsWith('```')) {
      const codeLines = [];
      i += 1;
      while (i < lines.length && !lines[i].trim().startsWith('```')) {
        codeLines.push(lines[i]);
        i += 1;
      }
      if (i < lines.length) i += 1;
      const pre = document.createElement('pre');
      const code = document.createElement('code');
      code.textContent = codeLines.join('\n');
      pre.append(code);
      fragment.append(pre);
      continue;
    }

    // Linha horizontal --- ou ***
    if (/^(-{3,}|\*{3,})$/.test(trimmed)) {
      fragment.append(document.createElement('hr'));
      i += 1;
      continue;
    }

    // Títulos (# .. ####)
    const headingMatch = /^(#{1,4})\s+(.+)$/.exec(trimmed);
    if (headingMatch) {
      const level = Math.min(headingMatch[1].length + 1, 6); // h2..h5 dentro do balão
      const h = document.createElement(`h${level}`);
      h.append(parseInline(headingMatch[2]));
      fragment.append(h);
      i += 1;
      continue;
    }

    // Citação (> ...)
    if (trimmed.startsWith('>')) {
      const quoteLines = [];
      while (i < lines.length && lines[i].trim().startsWith('>')) {
        quoteLines.push(lines[i].trim().replace(/^>\s?/, ''));
        i += 1;
      }
      const bq = document.createElement('blockquote');
      quoteLines.forEach((ql, idx) => {
        if (idx > 0) bq.append(document.createElement('br'));
        bq.append(parseInline(ql));
      });
      fragment.append(bq);
      continue;
    }

    // Lista não ordenada (* ou -)
    if (/^[-*]\s+/.test(trimmed)) {
      const ul = document.createElement('ul');
      while (i < lines.length && /^[-*]\s+/.test(lines[i].trim())) {
        const li = document.createElement('li');
        li.append(parseInline(lines[i].trim().replace(/^[-*]\s+/, '')));
        ul.append(li);
        i += 1;
      }
      fragment.append(ul);
      continue;
    }

    // Lista ordenada (1. )
    if (/^\d+\.\s+/.test(trimmed)) {
      const ol = document.createElement('ol');
      while (i < lines.length && /^\d+\.\s+/.test(lines[i].trim())) {
        const li = document.createElement('li');
        li.append(parseInline(lines[i].trim().replace(/^\d+\.\s+/, '')));
        ol.append(li);
        i += 1;
      }
      fragment.append(ol);
      continue;
    }

    // Parágrafo contínuo
    const paraLines = [];
    while (i < lines.length) {
      const cur = lines[i].trim();
      if (
        !cur ||
        cur.startsWith('```') ||
        /^(-{3,}|\*{3,})$/.test(cur) ||
        /^#{1,4}\s+/.test(cur) ||
        cur.startsWith('>') ||
        /^[-*]\s+/.test(cur) ||
        /^\d+\.\s+/.test(cur)
      ) {
        break;
      }
      paraLines.push(cur);
      i += 1;
    }

    const p = document.createElement('p');
    paraLines.forEach((pl, idx) => {
      if (idx > 0) p.append(document.createElement('br'));
      p.append(parseInline(pl));
    });
    fragment.append(p);
  }

  return fragment;
}
