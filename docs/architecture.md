# Product architecture

The project has three separate layers. The SEC engine and Agensi skill are the primary product; the OpenAI chat client is optional.

```mermaid
flowchart LR
    User[User request] --> Skill[Agensi skill instructions]
    Skill --> Runner[Python runner]
    Runner --> Engine[Deterministic financial engine]
    Engine --> SEC[SEC EDGAR public data]
    Engine --> Reports[Validated metrics and reports]
    Reports --> Agent[Agensi-compatible agent explains results]

    User2[Optional chat user] --> Chat[OpenAI chat extension]
    Chat --> Engine
    Chat -. only when explicitly installed and invoked .-> OpenAI[OpenAI Responses API]
```

## Layer 1: financial analysis engine

The Python package retrieves annual SEC filings, selects facts by company, filing accession, fiscal period, and unit, calculates metrics deterministically, validates the results, and writes reports. It does not call an AI model. Its base installation does not include the OpenAI SDK, FastAPI, or Uvicorn.

## Layer 2: Agensi Financial Analyst Skill

The skill contains `SKILL.md`, a small Python runner, and metric notes. It installs and calls the public Python engine, which retrieves data directly from SEC EDGAR and writes results locally. The skill does not need the user's OpenAI API key and does not call Agensi data tools. A compatible agent supplies any conversational interpretation; that agent's own model terms and costs are separate. The required SEC contact `User-Agent` is not an API key.

The repository's MIT license covers the engine and automated tests. The Agensi skill source and listing material are excluded from that license and are intended for distribution under the marketplace's buyer terms.

## Layer 3: optional integrations

- **OpenAI chat:** install the `openai` extra and set `OPENAI_API_KEY` only if using the separate Responses API chat client. Engine and skill use do not invoke it.
- **HTTP API service:** install the `api` extra. Production mode uses a bearer token and request limits. The Render Blueprint is prepared but no service has been created.

The optional integrations are isolated extras:

```powershell
python -m pip install -e ".[openai]"  # optional OpenAI chat
python -m pip install -e ".[api]"     # optional FastAPI service
```

The base package installation for the skill uses neither extra:

```powershell
python -m pip install "git+https://github.com/Mwauramos/financial-analysis-agent.git"
```

## Data flow and costs

The engine uses public SEC data and a local disposable response cache. Core calculations and report generation do not incur OpenAI model usage. Running a skill in an AI agent may use that agent's model under the buyer's own plan. The skill itself does not request Agensi tools that carry separate usage charges. The standalone OpenAI chat makes billable model requests only when a user explicitly runs it with their own key.
