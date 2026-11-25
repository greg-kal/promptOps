const $ = selector => document.querySelector(selector);
let state, index = 0, visibleMs = 0, since = performance.now(), saving = false;

// Time on an item counts only while the tab is visible.
document.addEventListener('visibilitychange', () => {
  if (document.hidden) visibleMs += performance.now() - since;
  else since = performance.now();
});

function showError(message) {
  $('#error').textContent = message;
  $('#error').hidden = !message;
}

function diffInto(element, parts) {
  element.replaceChildren(...parts.map(part => {
    const node = document.createElement(part.kind === 'equal' ? 'span' : 'mark');
    node.className = part.kind;
    node.textContent = part.text;
    return node;
  }));
}

const firstUnlabeled = () => state.items.findIndex(item => !state.saved[item.item_id]);

function render() {
  const item = state.items[index];
  const done = state.items.filter(i => state.saved[i.item_id]).length;
  const saved = state.saved[item.item_id];
  $('#progress').textContent = `${state.reviewer}: ${done} of ${state.items.length} labeled. Item ${index + 1}` +
    (saved ? `, saved as "${saved.label}".` : '.') + (done === state.items.length ? ' All items labeled.' : '');
  diffInto($('#original'), item.diff.original);
  diffInto($('#rewritten'), item.diff.rewritten);
  $('#prior').hidden = !item.prior;
  $('#prior').textContent = item.prior ? Object.entries(item.prior)
    .map(([who, r]) => `${who}: ${r.label}${r.note ? ` (${r.note})` : ''}`).join('\n') : '';
  $('#note').value = saved?.note ?? '';
  for (const box of document.querySelectorAll('#fields input')) box.checked = Boolean(saved?.fields_affected.includes(box.value));
  for (const button of document.querySelectorAll('#labels button')) button.setAttribute('aria-pressed', String(saved?.label === button.value));
  visibleMs = 0;
  since = performance.now();
}

function go(target) {
  index = Math.max(0, Math.min(state.items.length - 1, target));
  showError('');
  render();
  window.scrollTo(0, 0);
}

async function save(label) {
  if (saving) return;
  saving = true;
  const id = state.items[index].item_id;
  try {
    const response = await fetch('/api/review', {
      method: 'POST',
      headers: {'Content-Type': 'application/json', 'X-Review-Token': state.token},
      body: JSON.stringify({
        item_id: id,
        label,
        note: $('#note').value,
        fields_affected: [...document.querySelectorAll('#fields input:checked')].map(box => box.value),
        elapsed_ms: Math.round(visibleMs + performance.now() - since),
      }),
    });
    const record = await response.json();
    if (!response.ok) throw new Error(record.error);
    state.saved[id] = record;
    const after = state.items.findIndex((item, i) => i > index && !state.saved[item.item_id]);
    const fallback = firstUnlabeled();
    go(after >= 0 ? after : fallback >= 0 ? fallback : index);
  } catch (error) {
    showError(`Not saved: ${error.message}`);
  } finally {
    saving = false;
  }
}

async function start() {
  const response = await fetch('/api/state');
  state = await response.json();
  if (!response.ok) throw new Error(state.error);
  if (!state.items.length) {
    $('#progress').textContent = 'Nothing to review.';
    return;
  }
  $('#rubric').textContent = state.rubric.split('\n').filter(line => line.startsWith('Label each')).join('\n') || state.rubric;
  for (const field of state.fields) {
    const label = document.createElement('label');
    const box = Object.assign(document.createElement('input'), {type: 'checkbox', value: field});
    label.append(box, ` ${field}`);
    $('#fields').append(label);
  }
  state.labels.forEach((name, i) => {
    const button = Object.assign(document.createElement('button'), {type: 'button', value: name, textContent: `${i + 1} ${name}`});
    button.addEventListener('click', () => save(name));
    $('#labels').append(button);
  });
  $('#back').addEventListener('click', () => go(index - 1));
  $('#next').addEventListener('click', () => go(index + 1));
  $('#unlabeled').addEventListener('click', () => go(Math.max(0, firstUnlabeled())));
  document.addEventListener('keydown', event => {
    if (event.repeat || event.metaKey || event.ctrlKey || event.altKey || event.target.matches?.('textarea')) return;
    const name = state.labels[Number(event.key) - 1];
    if (name) save(name);
  });
  go(Math.max(0, firstUnlabeled()));
}

start().catch(error => showError(`Could not load the review: ${error.message}`));
