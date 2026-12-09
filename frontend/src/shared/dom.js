/**
 * Cria um elemento sem usar innerHTML, evitando injeção de HTML (XSS) com dados vindos do servidor.
 * @param {string} tag
 * @param {{class?: string, text?: string, attrs?: Record<string, string>, dataset?: Record<string, string>}} [options]
 * @param {(Node|string)[]} [children]
 */
export function el(tag, { class: className, text, attrs = {}, dataset = {} } = {}, children = []) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  for (const [name, value] of Object.entries(attrs)) node.setAttribute(name, value);
  for (const [name, value] of Object.entries(dataset)) node.dataset[name] = value;
  node.append(...children);
  return node;
}
