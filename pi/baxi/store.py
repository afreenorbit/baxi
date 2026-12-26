"""Everything Baxi remembers, in one SQLite file on the Pi."""
import json
import sqlite3
import threading
import time

SCHEMA = """
CREATE TABLE IF NOT EXISTS tasks(
  id INTEGER PRIMARY KEY, person TEXT NOT NULL, title TEXT NOT NULL,
  kind TEXT NOT NULL,                       -- email | form | time | work | todo | learn
  about TEXT NOT NULL DEFAULT '', recipient TEXT NOT NULL DEFAULT '',
  deadline TEXT,                            -- YYYY-MM-DD or NULL
  language TEXT NOT NULL DEFAULT 'en-IN',
  status TEXT NOT NULL DEFAULT 'open',      -- open | done
  prep TEXT NOT NULL DEFAULT 'new',         -- new | ready | failed | sending | sent | unknown
  draft TEXT NOT NULL DEFAULT '{}',         -- what Baxi made: email, outline, needs or slot
  dodges INTEGER NOT NULL DEFAULT 0, offered_at REAL, snooze_until REAL, created REAL NOT NULL,
  due_time TEXT,                            -- HH:MM or NULL
  active REAL, asked_at REAL,               -- last worked on, and last time Baxi asked why it stopped
  on_calendar INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS steps(
  id INTEGER PRIMARY KEY, task_id INTEGER NOT NULL, pos REAL NOT NULL,
  text TEXT NOT NULL, minutes REAL NOT NULL, done_at REAL);
CREATE TABLE IF NOT EXISTS contacts(
  person TEXT NOT NULL, name TEXT NOT NULL, email TEXT NOT NULL, PRIMARY KEY(person, name));
CREATE TABLE IF NOT EXISTS log(ts REAL NOT NULL, person TEXT, what TEXT NOT NULL, task_id INTEGER);
CREATE TABLE IF NOT EXISTS wellness(ts REAL NOT NULL, person TEXT NOT NULL, kind TEXT NOT NULL, num REAL, text TEXT);
CREATE TABLE IF NOT EXISTS claimed(key TEXT PRIMARY KEY);   -- reminders already given, kept across restarts
CREATE TABLE IF NOT EXISTS to_app(id INTEGER PRIMARY KEY AUTOINCREMENT, body TEXT NOT NULL);   -- chat lines on their way to the phone app
CREATE TABLE IF NOT EXISTS year_list(task_id INTEGER PRIMARY KEY, year INTEGER NOT NULL);   -- put off all year: cleared together before the next one
CREATE TABLE IF NOT EXISTS spend(day TEXT NOT NULL, product TEXT NOT NULL, rupees REAL NOT NULL);
"""
TASK_FIELDS = {"title", "kind", "about", "recipient", "deadline", "status", "prep", "draft",
               "dodges", "offered_at", "snooze_until", "due_time", "active", "asked_at", "on_calendar"}


def contact_key(name):
    """'Prof. Rao' and 'prof rao' are the same contact."""
    return " ".join(name.replace(".", " ").casefold().split())


class Store:
    def __init__(self, path, clock=time.time):
        self.clock = clock
        self.lock = threading.RLock()
        self.chat_spent = 0.0                  # rupees since this conversation began
        self.db = sqlite3.connect(str(path), check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        with self.lock, self.db:
            self.db.executescript(SCHEMA)
            # Baxi stopped in the middle of sending: we can't know if it went, so never retry.
            self.db.execute("UPDATE tasks SET prep='unknown' WHERE prep='sending'")

    def _all(self, sql, args=()):
        with self.lock:
            return [dict(r) for r in self.db.execute(sql, args)]

    def _run(self, sql, args=()):
        with self.lock, self.db:
            return self.db.execute(sql, args)

    # ---- tasks ----
    def add_task(self, person, title, kind, about="", recipient="", deadline=None, language="en-IN", due_time=None):
        return self._run("INSERT INTO tasks(person,title,kind,about,recipient,deadline,language,created,due_time)"
                         " VALUES(?,?,?,?,?,?,?,?,?)",
                         (person, title, kind, about, recipient, deadline, language, self.clock(), due_time)).lastrowid

    def task(self, task_id):
        rows = self._all("SELECT * FROM tasks WHERE id=?", (task_id,))
        if not rows:
            return None
        rows[0]["draft"] = json.loads(rows[0]["draft"])
        return rows[0]

    def update(self, task_id, **fields):
        assert set(fields) <= TASK_FIELDS, fields
        if "draft" in fields:
            fields["draft"] = json.dumps(fields["draft"], ensure_ascii=False)
        self._run(f"UPDATE tasks SET {','.join(k + '=?' for k in fields)} WHERE id=?",
                  (*fields.values(), task_id))

    def open_tasks(self, person):
        """Nearest deadline first; no deadline last."""
        ids = self._all("SELECT id FROM tasks WHERE person=? AND status='open'"
                        " ORDER BY deadline IS NULL, deadline, due_time IS NULL, due_time, id", (person,))
        return [self.task(r["id"]) for r in ids]

    def done_since(self, person, ts):
        ids = self._all("SELECT id FROM tasks WHERE person=? AND status='done' AND active>=? ORDER BY active", (person, ts))
        return [self.task(r["id"]) for r in ids]

    def put_on_year(self, task_id, year):
        self._run("INSERT OR IGNORE INTO year_list VALUES(?,?)", (task_id, year))

    def year_tasks(self, person, year):
        """Everything on that year's list, done or not, in the order it was added."""
        ids = self._all("SELECT id FROM tasks JOIN year_list ON task_id=id WHERE person=? AND year=? ORDER BY id", (person, year))
        return [self.task(r["id"]) for r in ids]

    def unprepared(self):
        return [r["id"] for r in self._all("SELECT id FROM tasks WHERE status='open' AND prep='new' ORDER BY id")]

    def claim_send(self, task_id):
        """True for exactly one caller, so an email can never be sent twice."""
        return self._run("UPDATE tasks SET prep='sending' WHERE id=? AND prep='ready' AND status='open'",
                         (task_id,)).rowcount == 1

    def forget(self, task_id):
        """Removes the task, its steps, what Baxi made for it, and its history."""
        with self.lock, self.db:
            for table, column in (("steps", "task_id"), ("year_list", "task_id"), ("log", "task_id"), ("tasks", "id")):
                self.db.execute(f"DELETE FROM {table} WHERE {column}=?", (task_id,))

    # ---- steps ----
    def set_steps(self, task_id, steps):
        with self.lock, self.db:
            self.db.execute("DELETE FROM steps WHERE task_id=?", (task_id,))
            self.db.executemany("INSERT INTO steps(task_id,pos,text,minutes) VALUES(?,?,?,?)",
                                [(task_id, i, s["text"], s["minutes"]) for i, s in enumerate(steps)])

    def steps(self, task_id):
        return self._all("SELECT * FROM steps WHERE task_id=? ORDER BY pos", (task_id,))

    def next_step(self, task_id):
        return next((s for s in self.steps(task_id) if s["done_at"] is None), None)

    def add_step_before(self, step, text, minutes):
        """Puts a smaller step in front of the one you're stuck on."""
        before = [s["pos"] for s in self.steps(step["task_id"]) if s["pos"] < step["pos"]]
        pos = (max(before) + step["pos"]) / 2 if before else step["pos"] - 1
        self._run("INSERT INTO steps(task_id,pos,text,minutes) VALUES(?,?,?,?)",
                  (step["task_id"], pos, text, minutes))
        return self.next_step(step["task_id"])

    def finish_step(self, step_id):
        """Returns (done, total). Closes the task when nothing is left."""
        self._run("UPDATE steps SET done_at=? WHERE id=? AND done_at IS NULL", (self.clock(), step_id))
        task_id = self._all("SELECT task_id FROM steps WHERE id=?", (step_id,))[0]["task_id"]
        steps = self.steps(task_id)
        done = sum(s["done_at"] is not None for s in steps)
        self.update(task_id, active=self.clock(), **({"status": "done"} if done == len(steps) else {}))
        return done, len(steps)

    # ---- contacts: the only place an email address can come from ----
    def save_contact(self, person, name, email):
        self._run("INSERT OR REPLACE INTO contacts VALUES(?,?,?)", (person, contact_key(name), email))

    def contact(self, person, name):
        rows = self._all("SELECT email FROM contacts WHERE person=? AND name=?", (person, contact_key(name)))
        return rows[0]["email"] if rows else None

    def contact_names(self, person):
        return [r["name"] for r in self._all("SELECT name FROM contacts WHERE person=?", (person,))]

    # ---- wellness diary ----
    def add_wellness(self, ts, person, kind, num, text):
        self._run("INSERT INTO wellness VALUES(?,?,?,?,?)", (ts, person, kind, num, text))

    def wellness(self, person, start, end):
        return self._all("SELECT * FROM wellness WHERE person=? AND ts>=? AND ts<? ORDER BY ts", (person, start, end))

    def last_wellness(self, person, kind):
        return self._all("SELECT MAX(ts) AS t FROM wellness WHERE person=? AND kind=?", (person, kind))[0]["t"]

    def claim(self, key):
        """True the first time only."""
        return self._run("INSERT OR IGNORE INTO claimed VALUES(?)", (key,)).rowcount == 1

    def claimed(self, key):
        return bool(self._all("SELECT 1 AS x FROM claimed WHERE key=?", (key,)))

    # ---- chat lines waiting for the phone app; removed as soon as Supabase has them ----
    def queue_for_app(self, line):
        self._run("INSERT INTO to_app(body) VALUES(?)", (json.dumps(line, ensure_ascii=False),))

    def next_for_app(self):
        rows = self._all("SELECT * FROM to_app ORDER BY id LIMIT 1")
        return rows[0] if rows else None

    def sent_to_app(self, line_id):
        self._run("DELETE FROM to_app WHERE id=?", (line_id,))

    # ---- history and money ----
    def log(self, person, what, task_id=None):
        self._run("INSERT INTO log VALUES(?,?,?,?)", (self.clock(), person, what, task_id))

    def history(self, person):
        return self._all("SELECT * FROM log WHERE person=? ORDER BY ts", (person,))

    def add_spend(self, day, product, rupees):
        self._run("INSERT INTO spend VALUES(?,?,?)", (day, product, rupees))
        with self.lock:
            self.chat_spent = max(0.0, self.chat_spent + rupees)

    def new_conversation(self):
        with self.lock:
            self.chat_spent = 0.0

    def over_limit(self, day, more, settings, keep=0.0):
        """Which limit spending this much more would pass: "chat_limit", "limit" (the day's) or "". keep: left over for saying so aloud."""
        if settings.chat_rupees and self.chat_spent + more > settings.chat_rupees - keep:
            return "chat_limit"
        return "limit" if settings.daily_rupees and self.spent(day) + more > settings.daily_rupees else ""

    def spent(self, day):
        return self._all("SELECT COALESCE(SUM(rupees),0) AS r FROM spend WHERE day=?", (day,))[0]["r"]
