import {parse, chartRows, safeCell} from './csv.mjs';
const $ = selector => document.querySelector(selector);
const report = $('#report');
const measure = $('#measure');
let reports;
let pendingFile;
let mode = 'agent';
let resetTablePosition = false;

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

function hasValue(value) {
  return value != null && String(value).trim() !== '';
}

function render() {
  $('h1').textContent = $('#' + mode).textContent;
  if (!reports) return;
  if (!report.value) {
    $('#question').textContent = 'Sample reports unavailable. Import a CSV or reload to retry.';
    $('#title').textContent = 'No data selected';
    $('#results').hidden = $('#overview').hidden = true;
    for (const selector of ['#chart', '#overview', 'table', '#measure', '#caption', 'pre']) {
      $(selector).replaceChildren();
    }
    return;
  }
  const {rows, question, sql, columns = Object.keys(rows[0])} = reports[report.value];
  $('details').hidden = !sql;
  $('#remove').hidden = !reports.Upload;
  const key = measure.value;
  // Assign source row numbers before filtering or ranking the chart.
  const points = key ? rows.map((row, index) => ({
    label: hasValue(row[columns[0]]) ? row[columns[0]] : `Data row ${index + 1}`,
    value: row[key]
  })).filter(point => hasValue(point.value)) : [];
  const grouped = chartRows(points, 'value');
  const format = new Intl.NumberFormat('en-US', sql && key === 'Revenue' ?
    {style:'currency',currency:'USD'} : {});
  $('#question').textContent = question;
  $('#title').textContent = report.value;
  $('#results').hidden = mode === 'wizard';
  $('#results').classList.toggle('wide', mode === 'visual');
  $('#detail').hidden = mode !== 'agent';
  $('#overview').hidden = mode !== 'wizard';
  $('#caption').textContent = key ? key + ' by ' + columns[0].toLowerCase() : 'No numeric fields after the first column';
  measure.hidden = !key;
  // Preserve the CSV's precision and exponent notation in the displayed value.
  $('#chart').replaceChildren(...grouped.map(({row, percent}) =>
    bar(row.label, percent, sql ? format.format(row.value) : row.value.trim())));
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
  // Hidden tables ignore scrollTo. Wait until Data Agent shows the new rows.
  if (resetTablePosition && mode === 'agent') {
    $('.scroll').scrollTo(0, 0);
    resetTablePosition = false;
  }
  const summary = element('section');
  summary.append(element('h3', 'Dataset overview · ' + rows.length + ' rows'));
  for (const col of columns) {
    const values = rows.map(row => row[col]).filter(hasValue);
    const pct = Math.round(100 * values.length / rows.length);
    summary.append(bar(col + ' · ' + new Set(values).size + ' unique', pct, pct + '% filled'));
  }
  $('#overview').replaceChildren(summary);
}

function chooseReport() {
  report.disabled = $('#export').disabled = !report.value;
  if (!report.value) return render();
  const cols = reports[report.value].measures ?? Object.keys(reports[report.value].rows[0]).slice(1).reverse();
  measure.replaceChildren(...cols.map(key => new Option(key, key)));
  resetTablePosition = true;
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
// A read that finishes after a report switch or removal must not restore the CSV.
function finishImport() {
  pendingFile = null;
  $('#import').removeAttribute('aria-disabled');
}

function cancelImport() {
  finishImport();
  $('#import-error').textContent = '';
}

report.onchange = () => {
  cancelImport();
  chooseReport();
};
measure.onchange = render;
$('#export').onclick = () => {
  const {rows, columns = Object.keys(rows[0])} = reports[report.value];
  const csv = [columns, ...rows.map(r => columns.map(c => r[c]))].map(row =>
    row.map(value => '"' + safeCell(value).replaceAll('"', '""') + '"').join(',')).join('\r\n');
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
} catch {
  // Local CSV analysis is independent of the bundled data.
  reports = {};
  report.replaceChildren();
  chooseReport();
}

$('#import').disabled = false;
$('#import').onclick = () => {
  if (!pendingFile) $('#file').click();
};
$('#file').onchange = async event => {
  const file = event.target.files[0];
  event.target.value = '';
  if (!file) return;
  pendingFile = file;
  // Native disabling would drop keyboard focus during the asynchronous read.
  $('#import').setAttribute('aria-disabled', 'true');
  $('#import-error').textContent = '';
  try {
    if (file.size > 1048576) throw Error('Choose a CSV up to 1 MB.');
    const bytes = await file.arrayBuffer();
    if (pendingFile !== file) return;
    const data = parse(new TextDecoder('utf-8',{fatal:true}).decode(bytes));
    if (!reports.Upload) report.add(new Option('Uploaded CSV','Upload'));
    reports.Upload = {...data,question: file.name + ' · Only in this browser tab · Bars show magnitude'};
    report.value = 'Upload';
    chooseReport();
  } catch (e) {
    if (pendingFile !== file) return;
    const reason = e instanceof TypeError ? 'Choose a UTF-8 CSV.' : e.message;
    $('#import-error').textContent = 'Import failed. ' + reason + ' Current data unchanged.';
  } finally {
    if (pendingFile === file) finishImport();
  }
};
$('#remove').onclick = () => {
  cancelImport();
  const viewingUpload = report.value === 'Upload';
  delete reports.Upload;
  report.querySelector('[value="Upload"]').remove();
  $('#remove').hidden = true;
  if (viewingUpload) {
    report.selectedIndex = 0;
    chooseReport();
  }
  (report.disabled ? $('#import') : report).focus();
};
