const $ = selector => document.querySelector(selector);
const report = $('#report');
const measure = $('#measure');
let reports;
let mode = 'agent';

function element(tag, text = '', style = '') {
  const node = document.createElement(tag);
  node.textContent = text;
  node.className = style;
  return node;
}

function bar(name, percent, value) {
  const row = element('div', '', 'bar');
  const track = element('div', '', 'track');
  const fill = element('div', '', 'fill');
  fill.style.width = percent + '%';
  track.append(fill);
  row.append(element('span', name), track, element('strong', value));
  return row;
}

function render() {
  if (!reports) return;
  const {rows, question, sql} = reports[report.value];
  const columns = Object.keys(rows[0]);
  const key = measure.value;
  const grouped = [...rows].sort((a,b) => b[key] - a[key]);
  const maximum = grouped[0][key];
  const format = new Intl.NumberFormat('en-US', key === 'Revenue' ?
    {style:'currency',currency:'USD'} : {});
  $('h1').textContent = $('#' + mode).textContent;
  $('#question').textContent = question;
  $('#title').textContent = report.value;
  $('#results').hidden = mode === 'wizard';
  $('#results').classList.toggle('wide', mode === 'visual');
  $('#detail').hidden = mode !== 'agent';
  $('#overview').hidden = mode !== 'wizard';
  $('#caption').textContent = key + ' by ' + columns[0].toLowerCase();
  $('#chart').replaceChildren(...grouped.map(row =>
    bar(row[columns[0]], 100 * row[key] / maximum, format.format(row[key]))));
  $('#chart').scrollTop = 0;
  $('pre').textContent = sql;
  const table = $('table');
  table.replaceChildren();
  const header = table.createTHead().insertRow();
  for (const col of columns) header.append(element('th', col));
  const body = table.createTBody();
  for (const row of rows) {
    const line = body.insertRow();
    for (const col of columns) line.insertCell().textContent = row[col];
  }
  const summary = element('section');
  summary.append(element('h3', 'Dataset overview · ' + rows.length + ' rows'));
  for (const col of columns) {
    const values = rows.map(row => row[col]).filter(v => v != null && v !== '');
    const pct = Math.round(100 * values.length / rows.length);
    summary.append(bar(col + ' · ' + new Set(values).size + ' unique', pct, pct + '% filled'));
  }
  $('#overview').replaceChildren(summary);
}

function chooseReport() {
  const cols = Object.keys(reports[report.value].rows[0]).slice(1).reverse();
  measure.replaceChildren(...cols.map(key => new Option(key, key)));
  render();
}

for (const button of document.querySelectorAll('nav button')) {
  button.onclick = () => {
    mode = button.id;
    for (const tab of document.querySelectorAll('nav button')) {
      tab.setAttribute('aria-pressed', String(tab === button));
    }
    render();
  };
}
report.onchange = chooseReport;
measure.onchange = render;
$('#export').onclick = () => {
  const rows = reports[report.value].rows;
  const csv = [Object.keys(rows[0]), ...rows.map(Object.values)].map(row =>
    row.map(value => '"' + String(value).replaceAll('"', '""') + '"').join(',')).join('\r\n');
  const link = element('a');
  link.download = report.value + '.csv';
  link.href = URL.createObjectURL(new Blob([csv], {type:'text/csv;charset=utf-8'}));
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 2000);
};

try {
  const response = await fetch('reports.json');
  if (!response.ok) throw Error(response.status);
  reports = await response.json();
  for (const name of Object.keys(reports)) report.add(new Option(name, name));
  chooseReport();
  report.disabled = $('#export').disabled = false;
} catch {
  $('#question').textContent = 'Could not load the sample reports. Reload to retry.';
}
