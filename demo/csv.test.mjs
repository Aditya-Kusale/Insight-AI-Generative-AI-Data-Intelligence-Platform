import test from 'node:test';
import assert from 'node:assert/strict';
import {parse,safeCell} from './csv.mjs';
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
