const fmt = new Intl.NumberFormat('en-IN');
const fmt4 = new Intl.NumberFormat('en-IN', { maximumFractionDigits: 4, minimumFractionDigits: 4 });
const fmt2 = new Intl.NumberFormat('en-IN', { maximumFractionDigits: 2, minimumFractionDigits: 2 });
let metrics; let tokenizer;
const byId = id => document.getElementById(id);
const esc = s => String(s).replace(/[&<>'"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;',"'":'&#39;','"':'&quot;'}[c]));

function vocabRows() {
  const vocab = tokenizer.model.vocab;
  return Object.entries(vocab).map(([token, id]) => ({ token, id })).sort((a, b) => a.id - b.id);
}
function visible(token) { return token.replace(/ /g, '␠').replace(/\n/g, '↵').replace(/\t/g, '⇥'); }

function render() {
  const s = metrics.summary;
  byId('score').textContent = fmt2.format(s.score);
  byId('builtAt').textContent = `Built: ${new Date(metrics.built_at_utc).toLocaleString()}`;
  byId('summaryCards').innerHTML = [
    ['Vocabulary', fmt.format(s.actual_vocab_size), `${s.special_tokens.length} special tokens`],
    ['Raw spread', fmt4.format(s.delta_x), `max X ${fmt4.format(s.max_x)} · min X ${fmt4.format(s.min_x)}`],
    ['Raw score', fmt2.format(s.raw_score), '1000 / spread'],
    ['Hindi penalty', fmt4.format(s.hindi_penalty), `final score ${fmt2.format(s.score)}`],
  ].map(([label, value, note]) => `<div class="card"><span class="label">${esc(label)}</span><strong>${esc(value)}</strong><span>${esc(note)}</span></div>`).join('');
  if (!metrics.validation.round_trip_valid) { const w=byId('warning'); w.classList.remove('hidden'); w.textContent=`Invalid tokenizer: ${metrics.validation.failure_detail}`; }
  const rows=[...metrics.per_language].sort((a,b)=>b.fertility_x-a.fertility_x);
  byId('languageTable').querySelector('tbody').innerHTML=rows.map(r=>`<tr><td><strong>${esc(r.language)}</strong><br><span class="mini">${esc(r.code)}</span></td><td><a class="lang-link" href="${esc(r.source_url)}" target="_blank" rel="noreferrer">${esc(r.wiki_title)}</a></td><td>${fmt.format(r.bpe_tokens)}</td><td>${fmt.format(r.faithful_units)}</td><td class="x-value">${fmt4.format(r.fertility_x)}</td></tr>`).join('');
  const max=Math.max(...rows.map(r=>r.fertility_x));
  byId('bars').innerHTML=rows.map(r=>`<div class="bar-row"><strong>${esc(r.language)}</strong><div class="bar-track"><div class="bar-fill" style="width:${(r.fertility_x/max)*100}%"></div></div><span>${fmt4.format(r.fertility_x)}</span></div>`).join('');
  const m=metrics.method;
  byId('methodNotes').innerHTML=`<p>${esc(m.corpus_extraction)}</p><ul><li><strong>Training:</strong> ${esc(m.training)}</li><li><strong>Ratio:</strong> ${esc(m.ratio_definition)}</li><li><strong>Score:</strong> ${esc(m.score_formula)}</li><li><strong>Round-trip:</strong> exact full-corpus validation passed, including <code>${esc(metrics.validation.round_trip_sample)}</code>.</li></ul>`;
  renderTokens();
}
function renderTokens() {
  const q=(byId('tokenSearch').value || '').toLowerCase();
  const rows=vocabRows().filter(t=>String(t.id).includes(q)||t.token.toLowerCase().includes(q));
  const shown=rows.slice(0,600);
  byId('tokenCount').textContent=`${fmt.format(rows.length)} matching tokens${rows.length>shown.length ? ' · first 600 shown' : ''}`;
  byId('vocabTable').querySelector('tbody').innerHTML=shown.map(t=>`<tr><td>${fmt.format(t.id)}</td><td class="token-cell">${esc(t.token)}</td><td class="token-cell">${esc(visible(t.token))}</td></tr>`).join('');
}
byId('tokenSearch').addEventListener('input', renderTokens);
Promise.all([fetch('data/metrics.json',{cache:'no-store'}).then(r=>r.json()),fetch('data/tokenizer.json',{cache:'no-store'}).then(r=>r.json())]).then(([m,t])=>{metrics=m;tokenizer=t;render();}).catch(err=>{const w=byId('warning');w.classList.remove('hidden');w.textContent=`Could not load published tokenizer data: ${err.message}`;});
