const form = document.getElementById('question-form');
const input = document.getElementById('question');
const button = document.getElementById('ask-button');
const error = document.getElementById('error');
const loading = document.getElementById('loading');
const result = document.getElementById('result');
const sources = document.getElementById('sources');

fetch('/api/ready').then(r => r.json()).then(data => {
  document.getElementById('server-id').textContent = data.server;
  document.getElementById('document-status').textContent = data.ready ? 'Handbook ready to explore' : 'Handbook setup needed';
  document.getElementById('status-dot').classList.toggle('ready', Boolean(data.ready));
}).catch(() => { document.getElementById('document-status').textContent = 'Status unavailable'; });

document.querySelectorAll('[data-question]').forEach(b => b.addEventListener('click', () => {
  input.value = b.dataset.question;
  input.focus();
}));

form.addEventListener('submit', async event => {
  event.preventDefault();
  if (button.disabled) return;
  const question = input.value.trim();
  error.hidden = true;
  if (!question) { error.textContent = 'Please enter a question.'; error.hidden = false; return; }
  loading.hidden = false; result.hidden = true;
  document.getElementById('empty-state').hidden = true;
  button.disabled = true;
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 110000);
  try {
    const response = await fetch('/api/ask', { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({question}), signal: controller.signal });
    if (response.status === 429) throw new Error('A few questions arrived too quickly. Please wait a minute and try again.');
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || 'The service is unavailable. Please try again.');
    document.getElementById('answer').textContent = data.answer;
    document.getElementById('server-id').textContent = data.server;
    sources.replaceChildren();
    if (data.sources.length) {
      const label = document.createElement('p'); label.className = 'sources-label'; label.textContent = 'SUPPORTING PASSAGES'; sources.append(label);
    }
    data.sources.forEach(source => {
      const details = document.createElement('details'); details.className = 'source';
      const summary = document.createElement('summary'); summary.textContent = `${source.title} · Page ${source.page}`;
      const passage = document.createElement('p'); passage.textContent = source.content;
      const link = document.createElement('a'); link.href = `/api/handbook#page=${source.page}`; link.target = '_blank'; link.rel = 'noopener'; link.textContent = 'Read in handbook ↗';
      details.append(summary, passage, link); sources.append(details);
    });
    result.hidden = false;
  } catch (e) {
    error.textContent = e.name === 'AbortError' ? 'The answer took too long. Please try again.' : e.message;
    error.hidden = false;
  } finally { clearTimeout(timeout); loading.hidden = true; button.disabled = false; }
});
