// Small, local-only data sets. Preserve the source text for the table and export.
// Only complete decimal literals qualify. Number() alone also accepts hex codes.
function isDecimal(value) {
  return /^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$/.test(value)
    && Number.isFinite(Number(value));
}

export function parse(text) {
  if (text.includes('\0')) throw Error('The file contains binary data.');
  const records = [];
  let row = [], field = '', quoted = false, closed = false;
  for (let i = 0; i <= text.length; i++) {
    const ch = text[i] ?? '\n';
    if (quoted) {
      if (ch !== '"') field += ch;
      else if (text[i+1] === '"') { field += '"'; i++; }
      else { quoted = false; closed = true; }
    } else if (ch === ',' || ch === '\n' || ch === '\r') {
      if (ch === ',' || row.length || field || closed) row.push(field);
      if (row.length > 30) throw Error('Choose up to 30 columns.');
      if (ch !== ',' && row.length) {
        records.push(row);
        if (records.length > 1001) throw Error('Choose up to 1,000 rows.');
        row = [];
      }
      field = '';
      closed = false;
    } else if (closed || (ch === '"' && field)) throw Error('Check CSV quoting.');
    else if (ch === '"') quoted = true;
    else field += ch;
  }
  if (quoted || records.length < 2) throw Error('Check quotes, column names and data rows.');
  const columns = records.shift().map(name => name.trim());
  if (columns.some(name => !name || name.length > 80) || new Set(columns).size !== columns.length)
    throw Error('Use unique headers of 1–80 characters.');
  const rows = records.map(values => {
    if (values.length !== columns.length) throw Error('Every row needs the same number of fields.');
    return Object.fromEntries(columns.map((key,i) => [key,values[i]]));
  });
  const measures = columns.slice(1).filter(key => {
    const values = rows.map(r => r[key].trim()).filter(Boolean);
    return values.length && values.every(v => isDecimal(v) && !/^0\d/.test(v));
  });
  return {columns, rows, measures};
}

// Compare validated decimal measures without rounding them to binary floats.
// Store the decimal point position separately so exponents never expand into padding.
function decimalKey(value) {
  const text = String(value).trim();
  const [mantissa, exponent = '0'] = text.replace(/^[+-]/, '').split(/[eE]/);
  const [whole, fraction = ''] = mantissa.split('.');
  const digits = whole + fraction;
  const first = digits.search(/[1-9]/);
  if (first < 0) return {sign: 0};
  let end = digits.length;
  while (digits[end - 1] === '0') end--;
  return {
    sign: text.startsWith('-') ? -1 : 1,
    position: BigInt(exponent) + BigInt(whole.length - first),
    digits: digits.slice(first, end)
  };
}

export function chartRows(rows, key) {
  const ranked = rows.map(row => ({row, ...decimalKey(row[key])})).sort((a, b) => {
    if (a.sign !== b.sign) return b.sign - a.sign;
    if (!a.sign) return 0;
    if (a.position !== b.position) return a.position > b.position ? -a.sign : a.sign;
    if (a.digits === b.digits) return 0;
    return a.digits > b.digits ? -a.sign : a.sign;
  });

  // Shift the largest magnitude into [0.1, 1] before converting to Number.
  // Otherwise even the largest bar can disappear for a column like 1e-400, 2e-400.
  let scale;
  for (const item of ranked) {
    if (item.sign && (scale === undefined || item.position > scale)) scale = item.position;
  }
  const magnitudes = ranked.map(({sign, digits, position}) => {
    if (!sign || position - scale < -324n) return 0;
    return Number(`0.${digits}e${position - scale}`);
  });
  const maximum = Math.max(0, ...magnitudes) || 1;
  return ranked.map(({row}, i) => ({row, percent: magnitudes[i] / maximum * 100}));
}

export function safeCell(value) {
  const text = String(value);
  return /^\s*[=+@-]/.test(text) && !isDecimal(text.trim()) ? "'" + text : text;
}
