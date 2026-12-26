// Can anyone see or change what isn't theirs? Runs the real setup.sql.   npm test
import assert from 'node:assert/strict';
import { randomUUID } from 'node:crypto';
import { readFile } from 'node:fs/promises';
import { before, test } from 'node:test';
import { as, database } from './fake_supabase.mjs';

let db, ids, people;
const TABLES = ['profiles', 'sessions', 'messages'];
const NOW = '2026-12-26T10:00:00Z';
const save = (who, person, session, over = {}) => {
  const a = { title: 'A chat', first: true, id: randomUUID(), role: 'you', text: 'hello', at: NOW, ...over };
  return as(db, who, 'select public.baxi_save($1,$2,$3,$4,$5,$6,$7,$8) as r', [person, session, a.title, a.first, a.id, a.role, a.text, a.at]).then((x) => x.rows[0].r);
};
const count = async (who, table) => (await as(db, who, `select * from public.${table}`)).rows.length;
const refused = (promise) => assert.rejects(promise, (e) => e.code === '42501');

before(async () => {
  ({ db, ids, people } = await database());
  for (const name of ['Akshay', 'Afreen']) {
    const s = randomUUID();
    assert.equal(await save(ids.robot, name, s), 'saved');
    assert.equal(await save(ids.robot, name, s, { first: false, role: 'baxi', text: `for ${name} only` }), 'saved');
  }
});

test('people.sql links all four logins', () => {
  assert.deepEqual(people, ['Akshay is ready', 'Afreen is ready', 'Abhishek is ready', 'The robot is ready']);
});

test('each person sees only their own profile, chats and messages', async () => {
  for (const [name, chats, bubbles] of [['Akshay', 1, 2], ['Afreen', 1, 2], ['Abhishek', 0, 0]]) {
    assert.equal(await count(ids[name], 'profiles'), 1);
    assert.equal(await count(ids[name], 'sessions'), chats);
    assert.equal(await count(ids[name], 'messages'), bubbles);
  }
  const words = (await as(db, ids.Afreen, 'select body from public.messages')).rows.map((r) => r.body).join();
  assert.ok(words.includes('for Afreen only') && !words.includes('Akshay'));
  assert.equal((await as(db, ids.Afreen, 'select * from public.messages where person = $1', [ids.Akshay])).rows.length, 0);
});

test('without signing in, nothing opens', async () => {
  for (const t of TABLES) await refused(as(db, null, `select * from public.${t}`));
  await refused(as(db, null, 'select * from public.baxi_profiles()'));
  await refused(save(null, 'Akshay', randomUUID()));
});

test('the robot cannot read chats back, or open the tables', async () => {
  for (const t of TABLES) assert.equal(await count(ids.robot, t), 0);
  assert.equal((await as(db, ids.robot, 'select * from public.baxi_profiles()')).rows.length, 3);
});

test('a person cannot do what the robot does', async () => {
  await refused(save(ids.Afreen, 'Akshay', randomUUID()));
  await refused(as(db, ids.Afreen, 'select * from public.baxi_profiles()'));
  await refused(as(db, ids.Afreen, 'select * from baxi_private.robots'));
  await refused(as(db, ids.Afreen, 'insert into baxi_private.robots values ($1)', [ids.Afreen]));
  await refused(as(db, ids.Afreen, "select baxi_private.robot('afreen@example.com')"));
});

test('nobody can write chats, or change who they are', async () => {
  const me = ids.Afreen;
  await refused(as(db, me, 'insert into public.sessions values ($1,$2,$3,now(),now())', [randomUUID(), ids.Akshay, 'fake']));
  await refused(as(db, me, "insert into public.messages values ($1,$2,$3,'you','fake',now())", [randomUUID(), randomUUID(), me]));
  await refused(as(db, me, "update public.messages set body = 'x'"));
  await refused(as(db, me, "update public.sessions set title = 'x'"));
  await refused(as(db, me, "update public.profiles set baxi_name = 'Akshay2' where id = $1", [me]));
  await refused(as(db, me, 'update public.profiles set id = $1', [ids.Akshay]));
  await refused(as(db, me, 'delete from public.profiles'));
  await refused(as(db, me, 'truncate public.messages'));
});

test('each person picks their own language, Baxi reads it, and only real ones are taken', async () => {
  await as(db, ids.Afreen, "update public.profiles set language = 'ta-IN'");
  const seen = (await as(db, ids.robot, 'select baxi_name, language from public.baxi_profiles()')).rows;
  assert.deepEqual(seen.filter((p) => p.language), [{ baxi_name: 'Afreen', language: 'ta-IN' }]);
  await assert.rejects(as(db, ids.Afreen, "update public.profiles set language = 'xx-IN'"), (e) => e.code === '23514');
});

test('the app has the same words in every language', async () => {
  const words = JSON.parse(await readFile(new URL('../src/words.json', import.meta.url), 'utf8'));
  assert.equal(Object.keys(words).length, 22);
  const most = Math.max(...Object.values(words).map((w) => Object.keys(w).length));
  for (const [lang, w] of Object.entries(words)) assert.equal(Object.keys(w).length, most, lang);
});

test('changing or deleting reaches only your own rows', async () => {
  await as(db, ids.Afreen, "update public.profiles set about = 'mine'");
  assert.equal((await db.query("select * from public.profiles where about = 'mine'")).rows.length, 1);
  await as(db, ids.Afreen, 'delete from public.sessions');
  assert.equal(await count(ids.Afreen, 'messages'), 0);
  assert.equal(await count(ids.Akshay, 'messages'), 2);
});

test('sending the same message twice keeps one, and a deleted chat stays deleted', async () => {
  const s = randomUUID(), id = randomUUID();
  assert.equal(await save(ids.robot, 'Abhishek', s, { id }), 'saved');
  assert.equal(await save(ids.robot, 'Abhishek', s, { id }), 'saved');
  assert.equal(await count(ids.Abhishek, 'messages'), 1);
  await as(db, ids.Abhishek, 'delete from public.sessions where id = $1', [s]);
  assert.equal(await save(ids.robot, 'Abhishek', s, { first: false }), 'gone');
  assert.equal(await count(ids.Abhishek, 'sessions'), 0);
});

test('a chat cannot slip into another person\'s', async () => {
  const s = randomUUID();
  await save(ids.robot, 'Akshay', s);
  assert.equal(await save(ids.robot, 'Abhishek', s, { first: false }), 'gone');
  assert.equal(await save(ids.robot, 'Abhishek', s, { first: true }), 'gone');
});

test('Save my chats off means nothing is saved, and unknown people are ignored', async () => {
  await as(db, ids.Abhishek, 'update public.profiles set save_chats = false where id = $1', [ids.Abhishek]);
  assert.equal(await save(ids.robot, 'Abhishek', randomUUID()), 'off');
  assert.equal(await save(ids.robot, 'Stranger', randomUUID()), 'nobody');
  assert.equal(await count(ids.Abhishek, 'sessions'), 0);
});

test('a login cannot be both a person and the robot', async () => {
  const one = async (q) => Object.values((await db.query(q)).rows[0])[0];
  assert.match(await one("select baxi_private.robot('akshay@example.com')"), /belongs to a person/);
  assert.match(await one("select baxi_private.person('robot@example.com', 'X')"), /is the robot/);
  assert.match(await one("select baxi_private.person('who@example.com', 'X')"), /No login/);
});
