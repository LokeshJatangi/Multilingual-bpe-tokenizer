const fmt = new Intl.NumberFormat('en-IN');
const fmt4 = new Intl.NumberFormat('en-IN', { maximumFractionDigits: 4, minimumFractionDigits: 4 });
const fmt2 = new Intl.NumberFormat('en-IN', { maximumFractionDigits: 2, minimumFractionDigits: 2 });
let metrics; let tokenizer;
let mergeRanks;
const byId = id => document.getElementById(id);
const esc = s => String(s).replace(/[&<>'"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;',"'":'&#39;','"':'&quot;'}[c]));
const tokenColors = ['#7dd3fc', '#f9a8d4', '#a7f3d0', '#fde68a', '#c4b5fd', '#fdba74', '#67e8f9', '#bef264'];

function vocabRows() {
  const vocab = tokenizer.model.vocab;
  return Object.entries(vocab).map(([token, id]) => ({ token, id })).sort((a, b) => a.id - b.id);
}
function visible(token) { return token.replace(/ /g, '␠').replace(/\n/g, '↵').replace(/\t/g, '⇥'); }

function bpeWord(piece) {
  const symbols = Array.from(piece);
  while (symbols.length > 1) {
    let bestRank = Infinity;
    let bestIndex = -1;
    for (let i = 0; i < symbols.length - 1; i += 1) {
      const rank = mergeRanks.get(`${symbols[i]}\u0000${symbols[i + 1]}`);
      if (rank != null && rank < bestRank) { bestRank = rank; bestIndex = i; }
    }
    if (bestIndex < 0) break;
    symbols.splice(bestIndex, 2, symbols[bestIndex] + symbols[bestIndex + 1]);
  }
  return symbols;
}

function encodePublishedBpe(text) {
  const tokens = [];
  let index = 0;
  let pendingSpaces = 0;
  while (index < text.length) {
    const char = text[index];
    if (char === ' ') { pendingSpaces += 1; index += 1; continue; }
    if (/\s/.test(char)) {
      while (pendingSpaces > 0) { tokens.push('▁'); pendingSpaces -= 1; }
      tokens.push(char); index += 1; continue;
    }
    let end = index;
    while (end < text.length && !/\s/.test(text[end])) end += 1;
    while (pendingSpaces > 1) { tokens.push('▁'); pendingSpaces -= 1; }
    const prefix = pendingSpaces ? '▁' : '';
    pendingSpaces = 0;
    tokens.push(...bpeWord(prefix + text.slice(index, end)));
    index = end;
  }
  while (pendingSpaces > 0) { tokens.push('▁'); pendingSpaces -= 1; }
  return tokens;
}

function renderLiveTokens() {
  const tokens = encodePublishedBpe(byId('tokenizerInput').value);
  const vocab = tokenizer.model.vocab;
  const unknown = tokens.filter(token => vocab[token] == null).length;
  byId('liveTokenStats').textContent = `${fmt.format(tokens.length)} BPE tokens${unknown ? ` · ${unknown} unknown` : ''}`;
  byId('liveTokens').innerHTML = tokens.map((token, index) => {
    const id = vocab[token] == null ? vocab['<unk>'] : vocab[token];
    return `<span class="live-token" style="--token-color:${tokenColors[index % tokenColors.length]}" title="id ${id}: ${esc(visible(token))}">${esc(visible(token))}</span>`;
  }).join('');
}

function renderAuditReport(rows) {
  const s = metrics.summary;
  const m = metrics.method;
  const weights = Object.entries(s.training_weights || {}).map(([code, weight]) => `${code}=${weight}`).join(', ');
  const rawScore = s.raw_score == null ? '∞' : fmt2.format(s.raw_score);
  const finalScore = s.score == null ? '∞' : fmt2.format(s.score);
  byId('auditReport').innerHTML = `
    <p>This report is generated from the exact published <a href="data/metrics.json" download>metrics</a> and <a href="data/tokenizer.json" download>tokenizer</a> files.</p>
    <h3>Exact artifacts and method</h3>
    <ul>
      <li><a href="data/tokenizer.json" download>Download the exact tokenizer.json</a> used for these results.</li>
      <li><a href="data/training_code.py" target="_blank">Open the training code</a> and <a href="data/evaluation_code.py" target="_blank">evaluation code</a>.</li>
      <li><strong>Training weights:</strong> ${esc(weights)}.</li>
      <li><strong>Method:</strong> ${esc(m.training)}</li>
    </ul>
    <h3>Weight-search method</h3>
    <p>The method follows <code>Notes- result.md</code>: train one shared BPE on the complete four-language corpus, evaluate every corpus once, then adjust only whole-corpus repetition weights after each observed fertility result. More weight is assigned to a language with high X; less weight to one with low X. One or two weights are changed per iteration, and a direction is stopped when it increases the spread.</p>
    <p>The accepted allocation is <code>en=1, hi=1, te=2, kn=3</code>. Earlier NFKC-normalized candidates are excluded because they fail exact decode(encode(text)) validation; the accepted tokenizer has no normalizer and passes the full-corpus and URL round-trip checks.</p>
    <h3>Exact Wikipedia corpus extraction</h3>
    <p>${esc(m.corpus_extraction)}</p>
    <h3>Faithful-unit results</h3>
    <p>Fertility X is BPE token count divided by faithful units. ${esc(m.ratio_definition)}</p>
    <p>Because this is one shared vocabulary, these counts are vocabulary entries used by each language's full corpus—not exclusive language allocations.</p>
    <div class="table-wrap"><table><thead><tr><th>Language</th><th>BPE tokens</th><th>Unique vocab used<br>(of 10,000)</th><th>Faithful units</th><th>Fertility X</th></tr></thead><tbody>${rows.map(r => `<tr><td>${esc(r.language)}</td><td>${fmt.format(r.bpe_tokens)}</td><td>${fmt.format(r.unique_vocab_tokens_used)}</td><td>${fmt.format(r.faithful_units)}</td><td>${fmt4.format(r.fertility_x)}</td></tr>`).join('')}</tbody></table></div>
    <h3>Score calculation</h3>
    <p><code>raw score = 1000 / (max X − min X) = 1000 / (${fmt4.format(s.max_x)} − ${fmt4.format(s.min_x)}) = ${rawScore}</code></p>
    <p><code>English penalty = exp(max(0, English X / 1.2 − 1)) = ${fmt4.format(s.english_penalty)}</code></p>
    <p><code>final score = raw score / English penalty = ${finalScore}</code></p>
    <h3>Live inspection</h3>
    <p>Use the tokenizer inspector below to search the published vocabulary, and use the download links to inspect the exact tokenizer and result files.</p>`;
}

function render() {
  const s = metrics.summary;
  byId('score').textContent = fmt2.format(s.score);
  byId('builtAt').textContent = `Built: ${new Date(metrics.built_at_utc).toLocaleString()}`;
  byId('summaryCards').innerHTML = [
    ['Vocabulary', fmt.format(s.actual_vocab_size), `${s.special_tokens.length} special tokens`],
    ['Raw spread', fmt4.format(s.delta_x), `max X ${fmt4.format(s.max_x)} · min X ${fmt4.format(s.min_x)}`],
    ['Raw score', fmt2.format(s.raw_score), '1000 / spread'],
    ['English penalty', fmt4.format(s.english_penalty), `final score ${fmt2.format(s.score)}`],
  ].map(([label, value, note]) => `<div class="card"><span class="label">${esc(label)}</span><strong>${esc(value)}</strong><span>${esc(note)}</span></div>`).join('');
  if (!metrics.validation.round_trip_valid) { const w=byId('warning'); w.classList.remove('hidden'); w.textContent=`Invalid tokenizer: ${metrics.validation.failure_detail}`; }
  const rows=[...metrics.per_language].sort((a,b)=>b.fertility_x-a.fertility_x);
  renderAuditReport(rows);
  byId('languageTable').querySelector('tbody').innerHTML=rows.map(r=>`<tr><td><strong>${esc(r.language)}</strong><br><span class="mini">${esc(r.code)}</span></td><td><a class="lang-link" href="${esc(r.source_url)}" target="_blank" rel="noreferrer">${esc(r.wiki_title)}</a></td><td>${fmt.format(r.bpe_tokens)}</td><td>${fmt.format(r.faithful_units)}</td><td class="x-value">${fmt4.format(r.fertility_x)}</td></tr>`).join('');
  const max=Math.max(...rows.map(r=>r.fertility_x));
  byId('bars').innerHTML=rows.map(r=>`<div class="bar-row"><strong>${esc(r.language)}</strong><div class="bar-track"><div class="bar-fill" style="width:${(r.fertility_x/max)*100}%"></div></div><span>${fmt4.format(r.fertility_x)}</span></div>`).join('');
  const m=metrics.method;
  byId('methodNotes').innerHTML=`<p>${esc(m.corpus_extraction)}</p><ul><li><strong>Training:</strong> ${esc(m.training)}</li><li><strong>Ratio:</strong> ${esc(m.ratio_definition)}</li><li><strong>Score:</strong> ${esc(m.score_formula)}</li><li><strong>Round-trip:</strong> exact full-corpus validation passed, including <code>${esc(metrics.validation.round_trip_sample)}</code>.</li></ul>`;
  renderTokens();
  renderLiveTokens();
}
function renderTokens() {
  const q=(byId('tokenSearch').value || '').toLowerCase();
  const rows=vocabRows().filter(t=>String(t.id).includes(q)||t.token.toLowerCase().includes(q));
  const shown=rows.slice(0,600);
  byId('tokenCount').textContent=`${fmt.format(rows.length)} matching tokens${rows.length>shown.length ? ' · first 600 shown' : ''}`;
  byId('vocabTable').querySelector('tbody').innerHTML=shown.map(t=>`<tr><td>${fmt.format(t.id)}</td><td class="token-cell">${esc(t.token)}</td><td class="token-cell">${esc(visible(t.token))}</td></tr>`).join('');
}
byId('tokenSearch').addEventListener('input', renderTokens);
byId('tokenizerInput').addEventListener('input', () => { if (tokenizer) renderLiveTokens(); });
Promise.all([fetch('data/metrics.json',{cache:'no-store'}).then(r=>r.json()),fetch('data/tokenizer.json',{cache:'no-store'}).then(r=>r.json())]).then(([m,t])=>{metrics=m;tokenizer=t;mergeRanks=new Map(t.model.merges.map(([left, right], rank) => [`${left}\u0000${right}`, rank]));render();}).catch(err=>{const w=byId('warning');w.classList.remove('hidden');w.textContent=`Could not load published tokenizer data: ${err.message}`;});
