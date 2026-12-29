# Runbook assistant: RAG over the runbooks, with PostgreSQL and pgvector

**Technologies:** Python, PostgreSQL 17, pgvector, full-text search, fastembed (`BAAI/bge-small-en-v1.5`), MCP (Python SDK), AI Connect (Web Components), Claude, Docker Compose

An alert fires, and the assistant finds the runbook that fits it and says what to do, with the commands and the name of the runbook. It reads the runbooks in [`docs/runbooks`](../docs/runbooks), one for each alert rule and one for restoring the database.

It can be used in the terminal, and in a chat page built with [AI Connect](https://github.com/tensorpass/aiconnect). The page reaches the runbooks through an MCP server.

![The chat answers a 403 from GitHub with the steps of the right runbook](../docs/images/runbook-chat.png)

## How it works

```
load       docs/runbooks/*.md ──> cut at the headings ──> 384 numbers for each section ──> PostgreSQL (text + vector)

ask        alert ──> search by meaning (pgvector) ─┬──> best sections ──> their runbooks ──> Claude ──> steps + source
                 └─> search by word (full text)  ──┘

chat       question ──> AI Connect ──> the visitor's AI ──> MCP server: search_runbooks, read_runbook ──> PostgreSQL
```

| File | What it does |
|---|---|
| `assistant.py` | The four commands: `load`, `search`, `ask` and `evaluate`. |
| `server.py` | The MCP server at `/api/mcp` with two tools, `search_runbooks` and `read_runbook`, and the chat page at `/`. |
| `index.html` | The page: one script tag and one `<aiconnect-chat>` element with its instructions. |
| `questions.json` | Ten questions with the runbook that has to be found: the four alerts as Prometheus sends them, and six problems in everyday words. |
| `compose.yaml` | PostgreSQL with pgvector, reachable from this computer only. |
| `example-answer.md` | A full answer to a failed ETL. |

### Decisions

- **Sections, not whole files, in the search.** Each runbook is cut at its headings, because a heading is one cause or one step. The title of the runbook stays on each section, so a section can be found by the name of its alert.
- **Whole runbooks in the answer.** The search picks the two best runbooks, and Claude reads them from start to end, so no step is missing.
- **Two searches, joined by rank.** The search by meaning finds "somebody deleted a collection" under "restore". The search by word finds alert names and error codes such as `403`. Reciprocal rank fusion joins the two lists: a section high in either one comes first.
- **PostgreSQL for both.** Text, vectors and full-text search are in one table and one query.
- **The vectors are made on this computer.** The model is small and runs on the CPU, so the search needs no key and costs nothing.
- **Measured with a fixed list.** `evaluate` runs the same ten questions after every change, so it shows at once whether the search got better.
- **One search for the terminal and the chat.** `server.py` calls the same functions as `assistant.py`, so the ten questions measure both.
- **The chat reads, it changes nothing.** The MCP server has two tools and both only read runbooks. The model searches first, then reads the runbook that fits.
- **The model runs on the visitor's account.** With AI Connect the page needs no model key and no backend for the model. The site key in `index.html` is public by design.
- **Claude writes, it doesn't act.** It is started without any tools and answers only from the runbooks it is given. The engineer runs the commands.

## Requirements

- Docker, Python 3.10 or later
- Claude Code, signed in, for `ask`
- A browser for the chat. The first answers are free, then it asks for an AI account.

## Usage

```bash
cd runbook-assistant
docker compose up -d --wait
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

python assistant.py load
python assistant.py search "GitHub refuses our requests with 403"
python assistant.py ask "BackendUnavailable: Backend deployment has no available replica"
python assistant.py evaluate

python server.py        # the chat: http://localhost:7107
```

## Result

| Search | Right runbook first | Right runbook among the first 3 sections |
|---|---|---|
| By meaning | 7 of 10 | 10 of 10 |
| By meaning and by word | **9 of 10** | **10 of 10** |

In the chat, "GitHub refuses our requests with 403" led to two tool calls and an answer from `etl-job-failed.md`: the cause, the commands and how to clear the alert.

A full answer from the terminal, with its steps and commands: [`example-answer.md`](./example-answer.md).
