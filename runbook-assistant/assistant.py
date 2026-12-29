"""Finds the runbook that fits an alert, with PostgreSQL and pgvector.

    python assistant.py load                 cut the runbooks into sections and store them
    python assistant.py search "<alert>"     show the sections that fit best
    python assistant.py ask "<alert>"        let Claude answer from the runbooks that were found
    python assistant.py evaluate             run the fixed list of questions
"""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import psycopg
from fastembed import TextEmbedding
from pgvector.psycopg import register_vector

HERE = Path(__file__).parent
RUNBOOKS = HERE.parent / "docs" / "runbooks"
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://postgres:runbooks@localhost:5433/runbooks")
MODEL = "BAAI/bge-small-en-v1.5"  # small, runs on the CPU, 384 numbers for each text


SEARCH = """
WITH words AS (
    SELECT replace(plainto_tsquery('english', %(question)s)::text, '&', '|')::tsquery AS query
), by_meaning AS (
    SELECT id, row_number() OVER (ORDER BY embedding <=> %(vector)s) AS place FROM section
), by_word AS (
    SELECT id, row_number() OVER (ORDER BY ts_rank(to_tsvector('english', body), query) DESC) AS place
    FROM section, words WHERE to_tsvector('english', body) @@ query
)
SELECT file, heading, body, 1.0 / (60 + m.place) + coalesce(1.0 / (60 + w.place), 0) AS score
FROM section JOIN by_meaning m USING (id) LEFT JOIN by_word w USING (id)
ORDER BY score DESC LIMIT %(limit)s
"""


def connect():
    db = psycopg.connect(DATABASE_URL, autocommit=True)
    db.execute("CREATE EXTENSION IF NOT EXISTS vector")
    register_vector(db)
    return db


def sections(path):
    """Cut a runbook at its headings. Each section keeps the title of the runbook, so it can be understood alone."""
    title, *parts = re.split(r"^## ", path.read_text(encoding="utf-8"), flags=re.M)
    title = title.strip().removeprefix("# ")
    for part in parts:
        heading, _, body = part.partition("\n")
        yield path.name, heading.strip(), f"{title}: {heading.strip()}\n{body.strip()}"


def load(db, model):
    rows = [row for path in sorted(RUNBOOKS.glob("*.md")) for row in sections(path)]
    vectors = model.passage_embed([text for _, _, text in rows])
    with db.transaction():
        db.execute("DROP TABLE IF EXISTS section")
        db.execute("CREATE TABLE section (id serial, file text, heading text, body text, embedding vector(384))")
        for (file, heading, text), vector in zip(rows, vectors):
            db.execute(
                "INSERT INTO section (file, heading, body, embedding) VALUES (%s, %s, %s, %s)",
                (file, heading, text, vector),
            )
    return len(rows)


def search(db, model, question, limit=3):
    """The sections that fit the question best, by meaning and by word.

    The two lists are joined by rank (reciprocal rank fusion): a section high in either one comes first. Meaning finds
    "the data is gone" under "restore", words find alert names and error codes.
    """
    vector = next(iter(model.query_embed(question)))
    return db.execute(SEARCH, {"vector": vector, "question": question, "limit": limit}).fetchall()


def runbook(db, file):
    rows = db.execute("SELECT body FROM section WHERE file = %s ORDER BY id", (file,)).fetchall()
    return "\n\n".join(body for (body,) in rows)


def ask(db, model, question):
    # The search picks the runbooks, Claude reads them whole, so that no step is missing from the answer.
    files = list(dict.fromkeys(file for file, *_ in search(db, model, question)))[:2]
    found = "\n\n".join(f"[{file}]\n{runbook(db, file)}" for file in files)
    prompt = (
        "You help the engineer on call. Answer only from the runbooks below: what is wrong, then the steps "
        "with their commands. Name the file you used. If they do not answer the question, say so. "
        "Keep it short enough to follow during an incident.\n\n"
        f"<runbooks>\n{found}\n</runbooks>\n\nAlert or question: {question}"
    )
    # Claude gets no tools: it can only write an answer, not run a command.
    command = ["claude", "-p", "--safe-mode", "--tools", "", "--settings", '{"language": "english"}']
    return subprocess.run(command, input=prompt, text=True, capture_output=True, check=True).stdout


def evaluate(db, model):
    questions = json.loads((HERE / "questions.json").read_text(encoding="utf-8"))
    first = among = 0
    for q in questions:
        places = [(file, heading) for file, heading, _, _ in search(db, model, q["question"])]
        files = [file for file, _ in places]
        rank = files.index(q["runbook"]) + 1 if q["runbook"] in files else None
        first += rank == 1
        among += rank is not None
        print(f"{'-' if rank is None else rank}  {q['question'][:70]:<70}  {places[0][0]}: {places[0][1]}")
    print(f"\nright runbook first: {first}/{len(questions)}, among the first 3 sections: {among}/{len(questions)}")


def main():
    command, *words = sys.argv[1:] or ["help"]
    if command not in ("load", "search", "ask", "evaluate") or (command in ("search", "ask") and not words):
        sys.exit(__doc__)
    db, model, question = connect(), TextEmbedding(MODEL), " ".join(words)
    if command == "load":
        print(load(db, model), "sections stored")
    elif command == "search":
        for file, _, body, score in search(db, model, question):
            print(f"[{file}, score {score:.4f}]\n{body}\n")
    elif command == "ask":
        print(ask(db, model, question))
    else:
        evaluate(db, model)


if __name__ == "__main__":
    main()
