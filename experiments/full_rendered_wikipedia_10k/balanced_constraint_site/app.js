const fmt = new Intl.NumberFormat('en-IN');
const fmt4 = new Intl.NumberFormat('en-IN', { maximumFractionDigits: 4, minimumFractionDigits: 4 });
const fmt2 = new Intl.NumberFormat('en-IN', { maximumFractionDigits: 2, minimumFractionDigits: 2 });

let metrics = null;
let tokenizer = null;
let filteredTokens = [];

function byId(id) { return document.getElementById(id); }
function esc(s) {
  return String(s).replace(/[&<>'"]/g, ch => ({'&':'&amp;','<':'&lt;','>':'&gt;',"'":'&#39;','"':'&quot;'}[ch]));
}
function displayNumber(x, decimals = 2) {
  if (x === null || x === undefined || Number.isNaN(x)) return '∞';
  if (!Number.isFinite(x)) return '∞';
  return decimals === 4 ? fmt4.format(x) : fmt2.format(x);
}

async function loadData() {
  const [m, t] = await Promise.all([
    fetch('data/metrics.json', { cache: 'no-store' }).then(r => r.json()),
    fetch('data/tokenizer.json', { cache: 'no-store' }).then(r => r.json()),
  ]);
  metrics = m;
  tokenizer = t;
  renderAll();
}

function renderAll() {
  renderWarning();
  renderSummary();
  renderLanguages();
  renderBars();
  renderQuotaSearch();
  renderHeldoutDiagnostics();
  renderMethod();
  renderTokens();
}

function renderWarning() {
  const warning = byId('warning');
  const notes = [];
  if (String(metrics.build_mode || '').includes('fallback')) {
    notes.push('<strong>Offline sample mode.</strong> These are debug-only sample numbers and are not valid for submission. The normal build is strict-live and fails unless it fetches real Wikipedia pages.');
  }
  if (metrics.evaluation_mode === 'assignment_full_article_text') {
    notes.push('<strong>Live full-page mode.</strong> The submitted score is computed from full cleaned Wikipedia pages fetched at build time.');
  }
  if (notes.length) {
    warning.classList.remove('hidden');
    warning.innerHTML = notes.join('<br><br>');
  } else {
    warning.classList.add('hidden');
  }
}

function renderSummary() {
  const s = metrics.summary;
  byId('score').textContent = s.score_display || displayNumber(s.score, 2);
  byId('builtAt').textContent = `Built: ${new Date(metrics.built_at_utc).toLocaleString()}`;
  const cards = [
    ['Vocab size', fmt.format(s.actual_vocab_size), `${s.special_token_count} special + ${fmt.format(s.learned_token_count)} learned/reserved`],
    ['Merge rules', fmt.format(s.merge_count), 'BPE merge operations learned'],
    ['Max − Min X', displayNumber(s.delta_x, 4), `max ${displayNumber(s.max_x, 4)} / min ${displayNumber(s.min_x, 4)}`],
    ['Sort order', s.sorted_by_x_desc.join(' → '), 'highest fertility to lowest fertility'],
  ];
  byId('summaryCards').innerHTML = cards.map(([label, value, note]) => `
    <div class="card"><span class="label">${esc(label)}</span><strong>${esc(value)}</strong><span>${esc(note)}</span></div>
  `).join('');
}

function renderLanguages() {
  const sorted = [...metrics.per_language].sort((a, b) => b.fertility_x - a.fertility_x);
  const tbody = byId('languageTable').querySelector('tbody');
  tbody.innerHTML = sorted.map((row, idx) => `
    <tr>
      <td>#${idx + 1}</td>
      <td><strong>${esc(row.language)}</strong><br><span class="mini">${esc(row.code)}</span></td>
      <td><a class="lang-link" href="${esc(row.source_url)}" target="_blank" rel="noreferrer">${esc(row.wiki_title)}</a></td>
      <td>${fmt.format(row.word_units)}<br><span class="mini">real page</span></td>
      <td>${fmt.format(row.unique_word_types)}</td>
      <td>${fmt.format(row.bpe_tokens)}</td>
      <td>${fmt.format(row.unique_bpe_tokens_used)}</td>
      <td>${displayNumber(row.char_baseline_x, 4)}</td>
      <td class="x-value">${displayNumber(row.fertility_x, 4)}</td>
    </tr>
  `).join('');
}

function renderBars() {
  const rows = [...metrics.per_language].sort((a, b) => b.fertility_x - a.fertility_x);
  const max = Math.max(...rows.map(r => r.fertility_x), 1);
  byId('bars').innerHTML = rows.map(r => {
    const pct = Math.max(2, (r.fertility_x / max) * 100);
    return `
      <div class="bar-row">
        <strong>${esc(r.language)}</strong>
        <div class="bar-track"><div class="bar-fill" style="width:${pct}%"></div></div>
        <span>${displayNumber(r.fertility_x, 4)}</span>
      </div>
    `;
  }).join('');
}


function renderQuotaSearch() {
  const panel = byId('quotaPanel');
  const box = byId('quotaSummary');
  const q = metrics.optimizer_diagnostics || metrics.quota_search_diagnostics;
  if (!panel || !box || !q) {
    if (panel) panel.classList.add('hidden');
    return;
  }
  panel.classList.remove('hidden');
  const xs = q.selected_x_by_language || {};
  const pass = (q.selected_english_constraint_pass ?? q.english_constraint_pass) ? 'PASS' : 'FAIL';
  const xText = Object.entries(xs).map(([k,v]) => `${k}: ${displayNumber(v, 4)}`).join(' · ');
  const hp = q.hyperparameters || {};
  const hpText = Object.keys(hp).length ? Object.entries(hp).map(([k,v]) => `${k}: ${v}`).join(' · ') : '—';
  const cards = [
    ['English constraint', pass, `English X ≤ ${displayNumber(q.english_max_x_constraint || 1.2, 2)}`],
    ['Selected config', q.config_name || metrics.summary.selected_config || '—', esc(q.strategy || metrics.summary.optimization_strategy || '')],
    ['Candidate search', fmt.format(q.searched_candidate_count || 1), `${fmt.format(q.exact_checked_count || 1)} exact-checked`],
    ['Selected X values', xText || '—', `delta ${displayNumber(q.selected_delta_x, 4)}`],
  ];
  box.innerHTML = cards.map(([label, value, note]) => `
    <div class="card"><span class="label">${esc(label)}</span><strong>${esc(value)}</strong><span>${esc(note)}</span></div>
  `).join('') + `
    <div class="card wide"><span class="label">Hyperparameters</span><strong>${esc(hpText)}</strong><span>objective-guided merge scoring</span></div>
  `;
}

function renderHeldoutDiagnostics() {
  const table = byId('heldoutTable');
  if (!table) return;
  const rows = [...(metrics.heldout_diagnostic_per_language || [])].sort((a, b) => b.fertility_x - a.fertility_x);
  const tbody = table.querySelector('tbody');
  tbody.innerHTML = rows.map(row => `
    <tr>
      <td><strong>${esc(row.language)}</strong><br><span class="mini">${esc(row.code)}</span></td>
      <td>${fmt.format(row.word_units)}</td>
      <td>${fmt.format(row.bpe_tokens)}</td>
      <td>${displayNumber(row.char_baseline_x, 4)}</td>
      <td class="x-value">${displayNumber(row.fertility_x, 4)}</td>
    </tr>
  `).join('');
}

function renderMethod() {
  const m = metrics.method;
  byId('methodNotes').innerHTML = `
    <p>${esc(m.corpus)}</p>
    <ul>
      <li><strong>Languages:</strong> ${m.languages.map(l => `${esc(l.language)} (${esc(l.wiki_title)})`).join(', ')}</li>
      <li><strong>Initial units:</strong> ${esc(m.initial_units || 'not specified')}</li>
      <li><strong>Training:</strong> ${esc(m.training_weighting)}</li>
      <li><strong>Optimization strategy:</strong> ${esc(m.optimization_strategy || 'not specified')}</li>
      <li><strong>Split:</strong> ${esc(m.train_eval_split || 'not specified')}</li>
      <li><strong>Why held-out:</strong> ${esc(m.why_holdout || '')}</li>
      <li><strong>Vocabulary:</strong> ${esc(m.vocab_budget)}</li>
      <li><strong>Ratio:</strong> ${esc(m.ratio_definition)}</li>
      <li><strong>Score:</strong> ${esc(m.score_formula)}</li>
    </ul>
  `;
}

function tokenType(t) {
  if (t.is_special) return 'special';
  if (t.frequency > 0) return 'used';
  return 'unused';
}

function renderTokens() {
  const q = byId('tokenSearch')?.value?.trim().toLowerCase() || '';
  const filter = byId('tokenFilter')?.value || 'all';
  filteredTokens = tokenizer.vocab.filter(t => {
    const type = tokenType(t);
    const matchesFilter = filter === 'all' || filter === type;
    if (!matchesFilter) return false;
    if (!q) return true;
    return String(t.id).includes(q) ||
      String(t.token).toLowerCase().includes(q) ||
      String(t.visible).toLowerCase().includes(q);
  });
  const tbody = byId('vocabTable').querySelector('tbody');
  const visible = filteredTokens.slice(0, 600);
  byId('tokenCount').textContent = `${fmt.format(filteredTokens.length)} shown${filteredTokens.length > visible.length ? `, rendering first ${fmt.format(visible.length)}` : ''}`;
  tbody.innerHTML = visible.map(t => {
    const type = tokenType(t);
    return `
      <tr>
        <td>${fmt.format(t.id)}</td>
        <td class="token-cell">${esc(t.token)}</td>
        <td class="token-cell">${esc(t.visible)}</td>
        <td>${fmt.format(t.frequency)}</td>
        <td>${fmt.format(t.length_chars)}</td>
        <td><span class="badge ${type}">${type}</span></td>
      </tr>
    `;
  }).join('');
}

document.addEventListener('input', (e) => {
  if (e.target && (e.target.id === 'tokenSearch' || e.target.id === 'tokenFilter')) renderTokens();
});
document.addEventListener('change', (e) => {
  if (e.target && e.target.id === 'tokenFilter') renderTokens();
});

loadData().catch(err => {
  console.error(err);
  byId('warning').classList.remove('hidden');
  byId('warning').innerHTML = `<strong>Could not load widget data.</strong> ${esc(err.message || err)}`;
});
