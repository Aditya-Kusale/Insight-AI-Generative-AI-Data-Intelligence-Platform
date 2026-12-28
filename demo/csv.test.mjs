import test from 'node:test';
import assert from 'node:assert/strict';
import {parse,chartRows,safeCell} from './csv.mjs';
test('quoted records, blanks and padded identifiers',()=>{
 const {rows,measures}=parse('Name,Code,Sales\r\n"A,B",001,2\r\n"Two\nlines",002,');
 assert.deepEqual(measures,['Sales']);
 assert.equal(rows[1].Name,'Two\nlines');
 assert.equal(rows[0].Code,'001');
});
test('reject ambiguous imports',()=>{
 for (const text of ['a,a\n1,2','a,b\n1','A\n"oops','a,b\n"ok"no,2']) assert.throws(()=>parse(text));
});
test('prevent spreadsheet formulas',()=>{
 assert.equal(safeCell(' =1+1'),"' =1+1");
 assert.equal(safeCell(-25),'-25');
});
test('signed decimal and scientific measures survive CSV export and reimport', () => {
  const values = ['-2.5e-5', '+1.2E+3', '-.25', '  -7.00 ', '0'];
  const csv = ['City,Sales', ...values.map((value, i) => i + ',' + safeCell(value))].join('\n');
  const {rows, measures} = parse(csv);
  assert.deepEqual(measures, ['Sales']);
  assert.deepEqual(rows.map(row => row.Sales), values);
  for (const formula of ['-1+2', '+2e3-4', '  =1', '@SUM(1)', '-1\t+1']) {
    assert.equal(safeCell(formula), "'" + formula);
  }
});
test('padded IDs and non-decimal codes stay out of the chart', () => {
  const {rows, measures} = parse('City,Code,Segment,Sales\nA, 001 ,0xA,10\nB, 002,0xB,20');
  assert.deepEqual(measures, ['Sales']);
  assert.equal(rows[0].Code, ' 001 ');
});

test('reject binary content even when the bytes form valid UTF-8', () => {
  assert.throws(() => parse('City,Sales\nA\x00B,10'), /binary/);
});

test('rank close decimal values exactly and preserve input order for ties', () => {
  const values = ['-1.00000000000000002', '9007199254740992', '-0', '1.00',
    '9.007199254740993e15', '-1.00000000000000001', '+.1E1', '0', '1.00000000000000001'];
  const rows = values.map(amount => ({amount}));
  assert.deepEqual(chartRows(rows, 'amount').map(({row}) => row.amount), [
    '9.007199254740993e15', '9007199254740992', '1.00000000000000001',
    '1.00', '+.1E1', '-0', '0', '-1.00000000000000001', '-1.00000000000000002'
  ]);
  assert.deepEqual(rows.map(row => row.amount), values);
});

test('scale bars relative to the column even below floating-point range', () => {
  const widths = values => chartRows(values.map(n => ({n})), 'n').map(item => item.percent);
  assert.deepEqual(widths(['1e-400', '-4e-400', '0', '2e-400']), [50, 25, 0, 100]);
  assert.deepEqual(widths(['-1e-500', '-1e-499']), [10, 100]);
  assert.deepEqual(widths(['1e308', '1e-400']), [100, 0]);
  assert.deepEqual(widths(['0', '-0']), [0, 0]);
  assert.deepEqual(widths([]), []);
});
