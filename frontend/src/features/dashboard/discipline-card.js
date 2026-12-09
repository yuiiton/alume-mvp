import { routes } from '../../shared/auth-state.js';
import { el } from '../../shared/dom.js';
import { formatCount, formatPercent, RISK_LABELS } from '../../shared/format.js';

/** Cria o cartão de uma disciplina no dashboard. `discipline` é um item de /disciplines. */
export function createDisciplineCard(discipline) {
  const { sigla, nome, frequencia, faltas, risco } = discipline;
  const clamped = frequencia === null ? 0 : Math.min(Math.max(frequencia, 0), 100);

  const progressAttrs = {
    role: 'progressbar',
    'aria-label': `Frequência em ${nome}`,
    'aria-valuemin': '0',
    'aria-valuemax': '100',
  };
  if (frequencia !== null) progressAttrs['aria-valuenow'] = String(clamped);

  const bar = el('div', { class: 'progress-bar' });
  bar.style.width = `${clamped}%`;

  return el('article', { class: 'course', dataset: { risk: risco } }, [
    el('div', { class: 'course-head' }, [
      el('h2', { text: nome }),
      el('span', { class: 'badge-state', text: RISK_LABELS[risco] ?? risco }),
      el('span', { class: 'course-percent', text: formatPercent(frequencia) }),
    ]),
    el('div', { class: 'frequency-label', text: 'Frequência' }),
    el('div', { class: 'progress', attrs: progressAttrs }, [bar]),
    el('div', { class: 'course-bottom' }, [
      el('span', { text: formatCount(faltas, 'falta', 'faltas') }),
      el('a', { class: 'detail', attrs: { href: routes.detail(sigla) } }, [
        'Ver detalhes ',
        el('i', { class: 'bi bi-chevron-right' }),
      ]),
    ]),
  ]);
}
