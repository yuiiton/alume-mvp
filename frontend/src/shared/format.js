// Formatação de números e rótulos exibidos nas telas (idioma pt-BR).

const percentFormat = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 0 });

/** 92 -> "92%"; null (SUAP sem percentual) -> "—". */
export function formatPercent(value) {
  return value === null || value === undefined ? '—' : `${percentFormat.format(value)}%`;
}

/** Singular/plural: (1, 'falta', 'faltas') -> "1 falta". */
export function formatCount(value, singular, plural) {
  return `${value} ${value === 1 ? singular : plural}`;
}

/** Rótulos do risco de reprovação por falta, na forma como a API os envia. */
export const RISK_LABELS = {
  estavel: 'Estável',
  em_risco: 'Em risco',
  critico: 'Crítico',
};
