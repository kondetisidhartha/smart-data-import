# Smart Data Import

Turn a messy spreadsheet into clean data. AI finds out which column is which, Python checks and cleans every
row, and you approve what neither of them can know.

Built with Python, FastAPI, Pydantic, and plain JavaScript. The example is a list of medical providers. All
sample data is invented.

## Run it on your computer

You need [uv](https://docs.astral.sh/uv/) and [Ollama](https://ollama.com).

```bash
git clone https://github.com/kondetisidhartha/smart-data-import
cd smart-data-import
uv sync
ollama pull llama3.2:3b
uv run uvicorn app.main:app --port 8003
```

Start Ollama with `ollama serve` if it is not running yet. Then open <http://localhost:8003>. Without Ollama,
the app still works, but you match unusual columns yourself.

To use an online model, copy `.env.example` to `.env` and fill it in. Never commit `.env`.

## How it works

1. Python finds the table in a CSV or Excel file, between titles, gaps and totals.
2. Code matches the columns that it can prove. A language model suggests a field for the others. It gets the
   column names and patterns like `Aaaa 9999`, not the values.
3. Code refuses suggestions that do not fit the values.
4. Python cleans IDs, names, dates, phone numbers and states. It asks when something is not certain.
5. You correct the problems and download a clean file, and a second file with the other rows and the reasons.

Nothing is stored on the server.

## Put it online

Import the repository in [Vercel](https://vercel.com) and add `LLM_BASE_URL`, `LLM_API_KEY` and `LLM_MODEL`. A
free [Groq](https://console.groq.com) key is enough.

## Tests

```bash
uv run pytest
uv run python -m evals.run
```

The tests use a fake language model. The evaluation measures how well the real one matches columns. Add
`--save` to show the results on the page.

## Folders

```
app/files/      Reading CSV and Excel files
app/matching/   Matching columns and specialties, with code and AI
app/cleaning/   Cleaning and checking values, and the downloads
app/static/     The page
evals/          Test tables and measurements
samples/        The script that creates the sample files
```
