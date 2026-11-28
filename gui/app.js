'use strict';

const $ = selector => document.querySelector(selector);
const esc = value => String(value ?? '').replace(/[&<>"']/g, character => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[character]));
const fmt = value => typeof value === 'number' ? value.toLocaleString() : '—';
const names = {
  compress_doc: 'Compress description',
  io_spec: 'Input / output format',
  edge_cases: 'Explain edge cases',
  scope_limit: 'Function-only response',
  complexity_hint: 'Complexity suggestion',
};

let data;
let pairId;
let reviewer = '';

function stored(key, fallback) {
  try { return JSON.parse(localStorage.getItem(key)) ?? fallback; } catch { return fallback; }
}

function persist(key, value) {
  try { localStorage.setItem(key, JSON.stringify(value)); } catch {}
}

async function api(url, body) {
  const response = await fetch(url, body ? {
    method: 'POST',
    headers: {'Content-Type': 'application/json', 'X-Review-Token': data.token},
    body: JSON.stringify(body),
  } : {});
  const value = await response.json();
  if (!response.ok) throw Error(value.error || 'Request failed');
  return value;
}

function notify(message) {
  $('#toast').textContent = message;
  $('#toast').hidden = false;
  clearTimeout(notify.timer);
  notify.timer = setTimeout(() => { $('#toast').hidden = true; }, 3500);
}

function currentReview(row) {
  return reviewer ? row.reviews[reviewer] : null;
}

function filteredRows() {
  const operator = $('#operator-filter').value;
  const status = $('#review-filter').value;
  return data.rows.filter(row => {
    const reviewed = Boolean(currentReview(row)?.label);
    return (operator === 'all' || row.operator === operator)
      && (status === 'all' || (status === 'reviewed' && reviewed) || (status === 'unreviewed' && !reviewed));
  });
}

function draftKey(row) {
  return `promptops-review-draft-${reviewer}-${row.pair_id}`;
}

function diffPane(title, parts) {
  const text = parts.map(part => part.kind === 'equal'
    ? esc(part.text)
    : `<mark class="${part.kind}">${esc(part.text)}</mark>`).join('');
  return `<section class="text-pane"><h2>${title}</h2><pre>${text}</pre></section>`;
}

function evidence(row) {
  const comparison = row.comparison;
  const original = comparison.original_usage.total_tokens;
  const rewritten = comparison.rewritten_usage.total_tokens;
  const change = comparison.delta_rewritten_minus_original.total_tokens;
  return `<details>
    <summary>Evidence and generated code</summary>
    <dl class="evidence-grid">
      <div><dt>Operator</dt><dd>${esc(names[row.operator])}</dd></div>
      <div><dt>Protected content</dt><dd>${row.signature_ok ? 'Preserved' : 'Failed'}</dd></div>
      <div><dt>Generation tokens</dt><dd>${fmt(original)} → ${fmt(rewritten)} (${change > 0 ? '+' : ''}${fmt(change)})</dd></div>
      <div><dt>Code correctness</dt><dd>Not tested</dd></div>
    </dl>
    <div class="code-grid">
      <section><h3>Code from original</h3><pre>${esc(row.original_code)}</pre></section>
      <section><h3>Code from rewrite</h3><pre>${esc(row.rewritten_code)}</pre></section>
    </div>
  </details>`;
}

function reviewForm(row) {
  const saved = currentReview(row) || {};
  const draft = reviewer ? stored(draftKey(row), saved) : saved;
  const disabled = reviewer ? '' : 'disabled';
  const checked = label => draft.label === label ? 'checked' : '';
  const state = reviewer
    ? (saved.reviewed_at ? `Saved ${new Date(saved.reviewed_at).toLocaleString()} to ${reviewer}'s file.` : `Not yet saved to ${reviewer}'s file.`)
    : 'Choose Greg or Max before annotating.';
  return `<section class="judgment">
    <h2>Do these prompts require the same behavior?</h2>
    <p>Compare requirements, inputs, outputs, and edge cases.</p>
    <fieldset ${disabled}>
      <legend>Judgment</legend>
      <div class="choices">
        <label><input type="radio" name="label" value="equivalent" ${checked('equivalent')}>Same meaning</label>
        <label><input type="radio" name="label" value="changed" ${checked('changed')}>Changed meaning</label>
        <label><input type="radio" name="label" value="uncertain" ${checked('uncertain')}>Uncertain</label>
      </div>
      <label for="notes">Notes <span>optional</span></label>
      <textarea id="notes" maxlength="4000" rows="3" placeholder="Name the requirement that changed, or why the pair is equivalent.">${esc(draft.notes || '')}</textarea>
      <button id="save-next" class="button primary" type="button">Save and next</button>
    </fieldset>
    <p id="save-state" class="status">${esc(state)}</p>
  </section>`;
}

function renderPair(row) {
  if (!row) {
    $('#pair').innerHTML = `<div class="empty"><h1 tabindex="-1">No pairs in this view</h1><p>Change the filters, or switch to All pairs when your queue is complete.</p></div>`;
    return;
  }
  const overall = data.rows.findIndex(item => item.pair_id === row.pair_id) + 1;
  $('#pair').innerHTML = `<header class="pair-head">
      <div><span>Pair ${overall} of ${data.rows.length}</span><h1 tabindex="-1">${esc(row.task_id)}</h1></div>
      <div class="pair-nav"><button type="button" data-move="-1">Previous</button><button type="button" data-move="1">Next</button></div>
    </header>
    <div class="legend"><span class="removed">Removed</span><span class="added">Added</span></div>
    <div class="diff-grid">${diffPane('Original', row.diff.original)}${diffPane('Rewrite', row.diff.rewritten)}</div>
    ${reviewForm(row)}
    ${evidence(row)}`;
}

function render() {
  const rows = filteredRows();
  const reviewed = reviewer ? data.rows.filter(row => currentReview(row)?.label).length : 0;
  $('#progress').value = reviewed;
  $('#progress-text').textContent = `${reviewed} of ${data.rows.length} annotated`;
  $('#queue-count').textContent = `${rows.length} in this view`;
  if (!rows.some(row => row.pair_id === pairId)) pairId = rows[0]?.pair_id;
  $('#pair-list').innerHTML = rows.map(row => {
    const number = data.rows.findIndex(item => item.pair_id === row.pair_id) + 1;
    const done = Boolean(currentReview(row)?.label);
    return `<button class="queue-item ${row.pair_id === pairId ? 'active' : ''}" data-pair="${row.pair_id}" aria-pressed="${row.pair_id === pairId}">
      <span><strong>Pair ${number}</strong><small>${esc(row.task_id)}</small></span><span class="review-state ${done ? 'done' : ''}">${done ? 'Reviewed' : 'Open'}</span>
    </button>`;
  }).join('');
  renderPair(rows.find(row => row.pair_id === pairId));
}

function rememberDraft() {
  if (!reviewer) return;
  const row = data.rows.find(item => item.pair_id === pairId);
  const label = document.querySelector('[name="label"]:checked')?.value || '';
  persist(draftKey(row), {label, notes: $('#notes').value});
  $('#save-state').textContent = `Draft only. Save to write to ${reviewer}'s file.`;
}

function move(step) {
  const rows = filteredRows();
  if (!rows.length) return;
  const index = Math.max(0, rows.findIndex(row => row.pair_id === pairId));
  pairId = rows[(index + step + rows.length) % rows.length].pair_id;
  render();
  $('#pair h1').focus({preventScroll: true});
  window.scrollTo({top: 0, behavior: 'smooth'});
}

async function saveAndNext() {
  if (!reviewer) return notify('Choose Greg or Max first.');
  const row = data.rows.find(item => item.pair_id === pairId);
  const label = document.querySelector('[name="label"]:checked')?.value;
  if (!label) return notify('Choose a judgment.');
  const before = filteredRows();
  const position = Math.max(0, before.findIndex(item => item.pair_id === pairId));
  const button = $('#save-next');
  button.disabled = true;
  try {
    const saved = await api('/api/review', {task_id: row.task_id, operator: row.operator, reviewer, label, notes: $('#notes').value});
    row.reviews[reviewer] = saved;
    try { localStorage.removeItem(draftKey(row)); } catch {}
    const after = filteredRows();
    pairId = after.length ? after[Math.min(position, after.length - 1)].pair_id : saved.pair_id;
    render();
    $('#pair h1').focus();
    notify(`Saved to reviews-${reviewer.toLowerCase()}.jsonl`);
  } catch (error) {
    notify(error.message);
    button.disabled = false;
  }
}

function setReviewer(value) {
  reviewer = value;
  persist('promptops-reviewer', reviewer);
  const link = $('#export-reviews');
  if (reviewer) {
    link.href = `/api/reviews/export?reviewer=${encodeURIComponent(reviewer)}`;
    link.classList.remove('disabled');
    link.setAttribute('aria-disabled', 'false');
  } else {
    link.removeAttribute('href');
    link.classList.add('disabled');
    link.setAttribute('aria-disabled', 'true');
  }
  render();
}

document.addEventListener('click', event => {
  const target = event.target.closest('button');
  if (!target) return;
  if (target.dataset.pair) { pairId = target.dataset.pair; render(); $('#pair h1').focus(); }
  else if (target.dataset.move) move(Number(target.dataset.move));
  else if (target.id === 'save-next') saveAndNext();
});

document.addEventListener('input', event => {
  if (event.target.id === 'notes' || event.target.name === 'label') rememberDraft();
});

document.addEventListener('change', event => {
  if (event.target.id === 'reviewer') setReviewer(event.target.value);
  if (event.target.id === 'operator-filter' || event.target.id === 'review-filter') render();
});

api('/api/bootstrap').then(value => {
  data = value;
  $('#reviewer').insertAdjacentHTML('beforeend', data.reviewers.map(name => `<option value="${esc(name)}">${esc(name)}</option>`).join(''));
  const operators = [...new Set(data.rows.map(row => row.operator))];
  $('#operator-filter').insertAdjacentHTML('beforeend', operators.map(name => `<option value="${name}">${esc(names[name])}</option>`).join(''));
  pairId = data.rows[0]?.pair_id;
  $('#loading').hidden = true;
  $('#app').hidden = false;
  const savedReviewer = stored('promptops-reviewer', '');
  $('#reviewer').value = data.reviewers.includes(savedReviewer) ? savedReviewer : '';
  setReviewer($('#reviewer').value);
}).catch(error => {
  $('#loading').hidden = true;
  $('#error').hidden = false;
  $('#error').textContent = `Unable to load prompt pairs: ${error.message}`;
});
