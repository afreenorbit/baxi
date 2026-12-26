// The email drafts in a chat: the app and the website must both read what the robot writes.   npm test
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { test } from 'node:test';
import { letterOf, mailto } from '../src/letter.ts';

const site = await readFile(new URL('../../website/ui/site.js', import.meta.url), 'utf8');
const web = new Function(`${site.slice(site.indexOf('function letterOf'), site.indexOf('/* The words in'))};return{letterOf,mailto}`)();
// The same text as in tests/test_phone_app.py
const FULL = '✉ Rao\nMarks\n\nDear Rao,\n\nMay I see my marks?\n\nAfreen\n\n📮 rao@college.edu\n🔗 https://college.edu/a Staff page';

test('a draft is read back whole, in the app and on the website', () => {
  const want = { to: 'Rao', subject: 'Marks', body: 'Dear Rao,\n\nMay I see my marks?\n\nAfreen', address: 'rao@college.edu', sources: [{ url: 'https://college.edu/a', title: 'Staff page' }] };
  assert.deepEqual(letterOf(FULL), { ...want, blanks: [] });
  assert.deepEqual(web.letterOf(FULL), want);
});

test('ordinary words are not a draft, and a strange link is dropped', () => {
  for (const read of [letterOf, web.letterOf]) {
    for (const text of ['hello', '✉ only this', 'Dear Rao,\n\nhi']) assert.equal(read(text), null);
    assert.deepEqual(read('✉ Rao\nHi\n\nHello\n\n🔗 javascript:alert(1) Click').sources, []);
  }
});

test('blanks are found once each, and the email app gets the right words', () => {
  const l = letterOf('✉ ACT\nInternet\n\nMy number is [account number]. Again: [account number]. A & B?');
  assert.deepEqual(l.blanks, ['account number']);
  assert.equal(mailto(l), 'mailto:?subject=Internet&body=My%20number%20is%20%5Baccount%20number%5D.%20Again%3A%20%5Baccount%20number%5D.%20A%20%26%20B%3F');
  assert.ok(mailto(letterOf(FULL)).startsWith('mailto:rao@college.edu?subject=Marks&body=Dear%20Rao%2C%0D%0A'));
  assert.equal(web.mailto('rao@college.edu', 'Marks', 'Hi\nthere'), 'mailto:rao@college.edu?subject=Marks&body=Hi%0D%0Athere');
});
