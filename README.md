# shortener-py

A link shortener: a Python worker managed with [uv](https://docs.astral.sh/uv/), on iii's `state` worker.

| Route | What it does |
|---|---|
| `POST /links` `{"url": "https://example.com/a/long/path"}` | makes a 7-character code; answers it and the short URL |
| `GET /links/:code` | the link and how many times it was followed |
| `GET /l/:code` | redirects (302) to the link, and counts the hit |

## Run it locally

```sh
(cd shortener && uv sync)
iii compose --up      # the worker starts with `uv run main.py`
curl -s localhost:3111/links -d '{"url": "https://iii.dev"}' -H 'content-type: application/json'
```

## What it exercises in iii cloud

- **uv, with no `requirements.txt`.** The worker's folder has `pyproject.toml` and `uv.lock` only
  (`[tool.uv] package = false`: an application, never built as a package). iii cloud should find `uv.lock`,
  pick Python from the start command (`uv run …`), and install with
  `uv sync --frozen --inexact --no-install-project`. `.python-version` says 3.12, the runtime iii cloud has.
- **`uv run` as the start command.** It is what a uv user writes, and what iii's own Python example uses. Watch
  the first start: the build installs the dependencies into `/home/python-user/venv` (with
  `UV_PROJECT_ENVIRONMENT` set only during that install), while `uv run` at start looks for `.venv` in the
  worker's folder. If the logs show uv creating `.venv` and installing again at every start (slow, and it needs
  PyPI or uv's cache), or failing to, that is the finding. `python main.py` would avoid it, since the image puts
  the venv first on `PATH`.
- **A value iii cloud sets.** `BASE_URL: ${IIICLOUD_URL:-http://localhost:3111}`: in iii cloud the short URL
  should start with the environment's address, not `localhost`.
- **Routes at the host's root.** There is no web part, so the `http` worker owns the whole host: the short link
  is `/l/<code>`, not under `/api`.
- **A redirect.** `GET /l/:code` answers 302 with a `Location` header and an empty body.

## The lock

`worker-compose.lock` was made with `iii compose build` (iii 0.27.1). `${IIICLOUD_URL}` has a default, so
nothing had to be exported. `uv.lock` was made with uv 0.13.13 (`uv lock`), from PyPI.

