// A small stand-in for Supabase, for testing without an account or the internet. It runs the real setup.sql in a real
// PostgreSQL (PGlite), so the privacy rules tested here are the ones that will run online. Only sign-in and the web address are imitated.
//   node tests/fake_supabase.mjs        starts it on port 54999 with made-up people and chats
import { PGlite } from '@electric-sql/pglite';
import { randomUUID } from 'node:crypto';
import { readFileSync } from 'node:fs';
import http from 'node:http';
import { pathToFileURL } from 'node:url';

export const PASSWORD = 'made-up-password';
export const EMAILS = { Akshay: 'akshay@example.com', Afreen: 'afreen@example.com', Abhishek: 'abhishek@example.com', robot: 'robot@example.com' };
const sql = (name) => readFileSync(new URL(`../supabase/${name}`, import.meta.url), 'utf8');

export async function database() {
  const db = new PGlite();
  await db.exec(`
    create role anon; create role authenticated;
    create schema auth; grant usage on schema auth to anon, authenticated;
    create table auth.users (id uuid primary key, email text unique, password text);
    create function auth.uid() returns uuid language sql stable as $$ select nullif(current_setting('request.jwt.sub', true), '')::uuid $$;
    grant usage on schema public to anon, authenticated;
    -- Supabase gives these away by default, so setup.sql has to take them back
    alter default privileges in schema public grant all on tables to anon, authenticated;
    alter default privileges in schema public grant all on functions to anon, authenticated;`);
  const ids = {};
  for (const [name, email] of Object.entries(EMAILS)) {
    ids[name] = randomUUID();
    await db.query('insert into auth.users values ($1, $2, $3)', [ids[name], email, PASSWORD]);
  }
  await db.exec(sql('setup.sql'));
  await db.exec(sql('setup.sql'));                         // running it twice must be safe
  const people = (await db.query(sql('people.sql'))).rows.map((r) => r.result);
  return { db, ids, people };
}

/** Runs one statement exactly as Supabase would for this login (null = not signed in). */
export function as(db, id, text, values = []) {
  return db.transaction(async (tx) => {
    await tx.query("select set_config('request.jwt.sub', $1, true)", [id ?? '']);
    await tx.exec(`set local role ${id ? 'authenticated' : 'anon'}`);
    return tx.query(text, values);
  });
}

const NAME = /^[a-z_]+$/;
const safe = (x) => { if (!NAME.test(x)) throw new Error(`bad name ${x}`); return x; };

export function serve(db, port = 0) {
  const tokens = new Map();
  const user = (u) => ({ id: u.id, email: u.email, aud: 'authenticated', role: 'authenticated', app_metadata: {}, user_metadata: {}, created_at: '2026-12-26T00:00:00Z' });
  const session = (u) => {
    const part = (x) => Buffer.from(JSON.stringify(x)).toString('base64url');
    const exp = Math.floor(Date.now() / 1000) + 3600;
    const access_token = `${part({ alg: 'HS256', typ: 'JWT' })}.${part({ sub: u.id, exp, role: 'authenticated', n: randomUUID() })}.c2lnbmF0dXJl`;
    tokens.set(access_token, u);
    return { access_token, refresh_token: u.id, token_type: 'bearer', expires_in: 3600, expires_at: exp, user: user(u) };
  };
  const state = { down: false, asked: [] };
  const server = http.createServer(async (req, res) => {
    const reply = (code, body) => {
      res.writeHead(code, { 'content-type': 'application/json', 'access-control-allow-origin': '*', 'access-control-allow-headers': '*', 'access-control-allow-methods': '*', 'access-control-expose-headers': '*' });
      res.end(body === undefined ? '' : JSON.stringify(body));
    };
    if (req.method === 'OPTIONS') return reply(200, {});
    let raw = '';
    for await (const piece of req) raw += piece;
    if (state.down) return reply(503, { message: 'down' });
    try {
      const url = new URL(req.url, 'http://x');
      const body = raw ? JSON.parse(raw) : {};
      state.asked.push(`${req.method} ${url.pathname}`);
      const me = tokens.get((req.headers.authorization ?? '').replace('Bearer ', ''));
      if (url.pathname === '/auth/v1/token') {
        const found = url.searchParams.get('grant_type') === 'refresh_token'
          ? await db.query('select * from auth.users where id = $1', [body.refresh_token])
          : await db.query('select * from auth.users where lower(email) = lower($1) and password = $2', [body.email, body.password]);
        return found.rows[0] ? reply(200, session(found.rows[0])) : reply(400, { code: 'invalid_credentials', error_code: 'invalid_credentials', msg: 'Invalid login credentials' });
      }
      if (url.pathname === '/auth/v1/user') {
        if (!me) return reply(401, { msg: 'no' });
        if (req.method === 'PUT') await db.query('update auth.users set password = $1 where id = $2', [body.password, me.id]);
        return reply(200, user(me));
      }
      if (url.pathname === '/auth/v1/logout') return reply(204);
      const [, , , what, fn] = url.pathname.split('/');
      const values = [];
      const value = (v) => `$${values.push(v)}`;
      if (what === 'rpc') {
        const args = Object.entries(body).map(([k, v]) => `${safe(k)} => ${value(v)}`).join(', ');
        const { rows } = await as(db, me?.id, `select * from public.${safe(fn)}(${args})`, values);
        return reply(200, fn === 'baxi_save' ? rows[0].baxi_save : rows);
      }
      const table = safe(what);
      const where = [...url.searchParams].filter(([, v]) => v.startsWith('eq.')).map(([k, v]) => `${safe(k)} = ${value(v.slice(3))}`);
      const cond = () => (where.length ? ` where ${where.join(' and ')}` : '');
      if (req.method === 'DELETE') { await as(db, me?.id, `delete from public.${table}${cond()}`, values); return reply(204); }
      if (req.method === 'PATCH') {
        const set = Object.entries(body).map(([k, v]) => `${safe(k)} = ${value(v)}`).join(', ');
        await as(db, me?.id, `update public.${table} set ${set}${cond()}`, values);
        return reply(204);
      }
      const cols = (url.searchParams.get('select') ?? '*').split(',').map((c) => (c === '*' ? c : safe(c))).join(', ');
      const order = (url.searchParams.get('order') ?? '').split(',').filter(Boolean)
        .map((o) => { const [c, d] = o.split('.'); return `${safe(c)} ${d === 'desc' ? 'desc' : 'asc'}`; }).join(', ');
      const limit = Math.min(1000, Number(url.searchParams.get('limit') ?? 1000)), offset = Number(url.searchParams.get('offset') ?? 0);
      const { rows } = await as(db, me?.id, `select ${cols} from public.${table}${cond()}${order ? ` order by ${order}` : ''} limit ${limit} offset ${offset}`, values);
      if ((req.headers.accept ?? '').includes('pgrst.object')) return rows.length === 1 ? reply(200, rows[0]) : reply(406, { code: 'PGRST116', message: 'not one row' });
      return reply(200, rows);
    } catch (e) {
      return reply(e.code === '42501' ? 403 : 400, { code: e.code, message: e.message });
    }
  });
  return new Promise((done) => server.listen(port, '127.0.0.1', () => done({ server, state, url: `http://127.0.0.1:${server.address().port}` })));
}

/** Made-up chats for looking at the screens. */
export async function samples(db, ids) {
  const say = (person, session, title, first, role, text, ago) => as(db, ids.robot,
    'select public.baxi_save($1, $2, $3, $4, $5, $6, $7, $8)',
    [person, session, title, first, randomUUID(), role, text, new Date(Date.now() - ago * 60000).toISOString()]);
  const chat = async (person, title, ago, lines) => {
    const id = randomUUID();
    for (const [i, [role, text]] of lines.entries()) await say(person, id, title, i === 0, role, text, ago - i * 0.5);
    return id;
  };
  const day = 1440;
  await chat('Akshay', 'Physics notes', 6 * day, [['baxi', 'Hi Akshay, good to see you.'], ['you', 'What is in my physics notes?'], ['baxi', 'They are about semiconductors: energy bands, doping and the p-n junction.']]);
  await chat('Akshay', 'ನನಗೆ ಸಹಾಯ ಮಾಡು', 2 * day, [['you', 'ನನಗೆ ಸಹಾಯ ಮಾಡು'], ['baxi', 'ಖಂಡಿತ! ಯಾವುದರಲ್ಲಿ ಸಹಾಯ ಬೇಕು?']]);
  await chat('Akshay', 'मुझे नींद आ रही है', day, [['you', 'मुझे नींद आ रही है'], ['baxi', 'कोई बात नहीं। थोड़ा पानी पी लो, फिर बताओ आज का दिन कैसा रहा?']]);
  await chat('Akshay', 'Robotics meeting', 5, [['you', 'Remind me that I have a robotics meeting at 1 PM today'], ['baxi', 'Shall I add Robotics meeting, today at 1 PM, to your calendar?'], ['you', 'yes'], ['baxi', 'Done. Robotics meeting is on your calendar.']]);
  await chat('Akshay', 'Cricket viva', 3, [['baxi', 'Hi Akshay, good to see you! How are you feeling?'], ['you', "I'm good. Ask me three questions from my notes"], ['baxi', "Okay, viva time! I'll ask 3 questions from your document. Question 1. Which team won the Women's Premier League in 2026?"], ['you', 'It was Royal Challengers Bengaluru'], ['baxi', 'Correct! Question 2. By how many wickets did RCB beat Delhi Capitals in the final?']]);
  await chat('Afreen', 'Afreen secret plan', 4, [['you', 'This is only for me'], ['baxi', 'Of course, Afreen.']]);
}

if (import.meta.url === pathToFileURL(process.argv[1]).href) {
  const { db, ids } = await database();
  await samples(db, ids);
  const { url } = await serve(db, 54999);
  console.log(`Stand-in for Supabase: ${url}  sign in as ${EMAILS.Akshay}`);
}
