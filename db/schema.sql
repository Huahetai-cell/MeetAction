CREATE TABLE IF NOT EXISTS meetings(
 id INTEGER PRIMARY KEY, title TEXT NOT NULL, meeting_date TEXT NOT NULL,
 members TEXT NOT NULL, raw_text TEXT NOT NULL, summary TEXT NOT NULL,
 status TEXT DEFAULT 'draft' CHECK(status IN ('draft','confirmed')));
CREATE TABLE IF NOT EXISTS tasks(
 id INTEGER PRIMARY KEY, meeting_id INTEGER NOT NULL REFERENCES meetings,
 title TEXT NOT NULL, assignee TEXT, due_date TEXT,
 status TEXT DEFAULT 'todo' CHECK(status IN ('todo','doing','done')), description TEXT);
CREATE TABLE IF NOT EXISTS task_dependencies(
 task_id INTEGER REFERENCES tasks, depends_on_id INTEGER REFERENCES tasks,
 PRIMARY KEY(task_id,depends_on_id));
CREATE TABLE IF NOT EXISTS messages(
 id INTEGER PRIMARY KEY, session_id TEXT, meeting_id INTEGER REFERENCES meetings,
 role TEXT, content TEXT, trace TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
