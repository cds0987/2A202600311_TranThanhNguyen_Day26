from __future__ import annotations

import sqlite3
from pathlib import Path


SCHEMA_SQL = """
DROP TABLE IF EXISTS enrollments;
DROP TABLE IF EXISTS courses;
DROP TABLE IF EXISTS students;

CREATE TABLE students (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    cohort TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    age INTEGER NOT NULL CHECK (age >= 16)
);

CREATE TABLE courses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    credits INTEGER NOT NULL CHECK (credits > 0)
);

CREATE TABLE enrollments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    course_id INTEGER NOT NULL,
    semester TEXT NOT NULL,
    score REAL NOT NULL CHECK (score >= 0 AND score <= 100),
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE,
    FOREIGN KEY (course_id) REFERENCES courses(id) ON DELETE CASCADE
);
"""

SEED_SQL = """
INSERT INTO students (name, cohort, email, age) VALUES
('Alice Nguyen', 'A1', 'alice.nguyen@example.com', 20),
('Bao Tran', 'A1', 'bao.tran@example.com', 21),
('Chi Le', 'B2', 'chi.le@example.com', 22),
('Duy Pham', 'B2', 'duy.pham@example.com', 19);

INSERT INTO courses (code, title, credits) VALUES
('PY101', 'Python Fundamentals', 3),
('DB201', 'Databases', 4),
('AI301', 'Intro to AI', 3);

INSERT INTO enrollments (student_id, course_id, semester, score) VALUES
(1, 1, '2026-Spring', 88.5),
(1, 2, '2026-Spring', 91.0),
(2, 1, '2026-Spring', 77.5),
(2, 3, '2026-Spring', 84.0),
(3, 2, '2026-Spring', 93.5),
(4, 3, '2026-Spring', 79.0);
"""


def seed_connection(connection: sqlite3.Connection) -> None:
    connection.executescript(SCHEMA_SQL)
    connection.executescript(SEED_SQL)
    connection.commit()


def create_database(db_path: str | Path | None = None) -> Path:
    base_dir = Path(__file__).resolve().parent
    resolved_path = Path(db_path) if db_path else base_dir / "lab.db"
    resolved_path.parent.mkdir(parents=True, exist_ok=True)

    with sqlite3.connect(resolved_path) as connection:
        seed_connection(connection)

    return resolved_path


if __name__ == "__main__":
    print(create_database())
