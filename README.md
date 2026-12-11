# ArxivScribe


arXiv reading list for researchers. Follow topics, save papers in named collections, and export citations as BibTeX from a local app or CLI.

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/collection-export.png">
  <img src="docs/workflow.gif" alt="ArxivScribe filters a reading list to the Transformer and BERT papers and exports those two BibTeX entries." width="880">
</picture>

[Open the exported BibTeX](examples/named-collection/transformers.bib) · [Run the app](#quick-start)

Use the local web app or the CLI. The reading list and subscriptions live in a local SQLite database. Fetch and search contact arXiv. If you enable hosted summaries, paper titles and abstracts go to the selected provider. Email digests send selected papers and recipient addresses through your SMTP service.

## Features

- **Keyword subscriptions** — subscribe to topics like "attention", "diffusion", "RLHF"
- **AI summaries** — 2-3 sentence TLDRs via OpenAI, HuggingFace, or **Ollama** (free/local)
- **Pagination & filters** — date range, category, keyword, sort by date/votes/title
- **Reading list & bookmarks** — save papers to custom collections
- **Similar papers** — TF-IDF "more like this" recommendations
- **Export** — BibTeX, Markdown, CSV, JSON
- **Daily email digests** — scheduled email with new papers matching your interests
- **Community voting** — upvote/downvote to surface the best papers
- **Live search** — query arXiv directly from the UI
- **CLI** — `arxivscribe fetch`, `arxivscribe search`, `arxivscribe export`
- **Dark/light theme** — looks good on desktop and mobile
- **Zero-config mode** — works without any API key (summaries optional)

## Quick Start

### Install from GitHub

Use Python 3.10 or newer in a virtual environment with Git installed.

```bash
python -m pip install git+https://github.com/Abelo9996/ArxivScribe.git
arxivscribe serve
```

The browser opens at **http://127.0.0.1:8000**. Run CLI and web commands from the same writable directory to share the database. You can put an optional `config.yaml` and `.env` there.

### Run from a checkout

```bash
git clone https://github.com/Abelo9996/ArxivScribe.git
cd ArxivScribe
python -m pip install .
python main.py
```

### Run from a checkout with Docker Compose

```bash
docker compose up --build -d
```

Open **http://127.0.0.1:8000**. Compose stores the database and log in `./data` and reads the checkout's `config.yaml`. With the service running, use `docker compose exec arxivscribe arxivscribe stats` to inspect the same database. Stop it with `docker compose down`.

## Configuration

### API Keys (optional)

Create a `.env` file:

```bash
# AI summaries (pick one — or skip for no summaries)
OPENAI_API_KEY=sk-...          # OpenAI (gpt-4o-mini, fast + cheap)
HUGGINGFACE_API_KEY=hf_...     # HuggingFace (free tier available)

# Or use Ollama for free local summaries:
# Set provider to "ollama" in config.yaml, then:
# ollama serve && ollama pull llama3.2

# Email digests (optional)
SMTP_USER=your@gmail.com
SMTP_PASS=your-app-password    # Gmail: use App Password
```

### `config.yaml`

```yaml
arxiv:
  categories: [cs.LG, cs.AI, cs.CL, cs.CV, stat.ML, cs.IR]
  max_results_per_category: 50

llm:
  provider: openai    # openai | huggingface | ollama
  model: gpt-4o-mini  # or llama3.2 for ollama

server:
  host: 127.0.0.1
  port: 8000
```

## CLI Usage

```bash
# Fetch papers with keyword filtering
arxivscribe fetch --keywords "transformer,attention"

# Search arXiv
arxivscribe search "multi-agent reinforcement learning"

# List stored papers
arxivscribe list --sort votes --limit 20

# Export to BibTeX
arxivscribe export --format bibtex --output papers.bib

# Export just the papers you bookmarked in a named collection
arxivscribe export --collection "Reading list" --format bibtex --output reading-list.bib

# Manage subscriptions
arxivscribe subscribe "diffusion,RLHF"
arxivscribe subscriptions

# Start web UI
arxivscribe serve --port 8000

# Show stats
arxivscribe stats
```

### Try a citation from one collection

The [sample BibTeX export](examples/named-collection/field-notes.bib) contains *Counting Quartz Grains*, a fictional paper by River and Stone Group. Its citation key is `arxiv_sample-quartz_2026`. A second paper belongs to a different collection and is left out.

From an installed checkout, run the [example](examples/named-collection/export_sample.py) to seed two temporary collections and print the entry through the same export command used above.

```sh
python examples/named-collection/export_sample.py
```

## Email Digests

Set up automatic email digests from the **Email Digests** tab in the web UI:

1. Configure SMTP in `.env` (Gmail App Password works great)
2. Enter your email, keywords, and schedule (daily/weekly)
3. ArxivScribe fetches new papers and emails you a digest

## Architecture

```
ArxivScribe/
├── main.py                          # FastAPI web app entry point
├── config.yaml                      # Configuration
├── arxivscribe/
│   ├── cli.py                       # Click CLI interface
│   ├── export.py                    # BibTeX/Markdown/CSV/JSON export
│   ├── similarity.py                # TF-IDF paper recommendations
│   ├── digest.py                    # Email digest scheduler + mailer
│   ├── arxiv/
│   │   ├── fetcher.py               # arXiv API (rate-limited, retry)
│   │   └── parser.py                # XML parser
│   ├── bot/
│   │   └── filters.py               # Keyword matching
│   ├── llm/
│   │   ├── summarizer.py            # Multi-provider LLM orchestrator
│   │   ├── prompts.py               # Prompt templates
│   │   └── providers/
│   │       ├── openai_provider.py
│   │       ├── huggingface_provider.py
│   │       └── ollama_provider.py   # Free local LLM
│   ├── storage/
│   │   └── db.py                    # Async SQLite
│   └── web/
│       ├── app.py                   # Packaged FastAPI application
│       ├── routes.py                # FastAPI routes
│       ├── templates/               # Jinja2 HTML
│       └── static/                  # CSS + JS
└── tests/
```

## Tech Stack

- **FastAPI + Uvicorn** — async web server
- **aiohttp** — async HTTP for arXiv + LLM APIs
- **aiosqlite** — async SQLite (your data stays local)
- **Click + Rich** — beautiful CLI
- **Vanilla JS** — zero frontend dependencies

## Why ArxivScribe?

| Feature | ArxivScribe | arxiv-sanity | Semantic Scholar |
|---------|:-----------:|:------------:|:----------------:|
| Self-hosted / local | ✅ | ❌ | ❌ |
| AI summaries | ✅ | ❌ | ❌ |
| Free (Ollama) | ✅ | ✅ | ✅ |
| CLI | ✅ | ❌ | ❌ |
| Email digests | ✅ | ❌ | ✅ |
| BibTeX export | ✅ | ❌ | ✅ |
| Custom keyword filters | ✅ | ✅ | ❌ |
| Similar papers | ✅ | ✅ | ✅ |
| Voting | ✅ | ❌ | ❌ |
| No account needed | ✅ | ✅ | ❌ |

## Contributing

In a virtual environment, install the checkout with `python -m pip install -e ".[dev]"` and run `python -m pytest`. Tests use synthetic paper data and a local SQLite database. Include reproduction steps in a bug report and a regression test with a behavioral fix. To also exercise the homepage controls in Chrome, install Chrome and `selenium`, then run `ARXIVSCRIBE_BROWSER_TEST=1 python -m pytest`. CI runs this browser check.

## License

MIT

## Author

**Abel Yagubyan** — [GitHub](https://github.com/Abelo9996)
