# DocuChat

Ask questions about a PDF, DOCX or TXT file and get answers based on its text.
A retrieval-augmented generation (RAG) app built with Streamlit, LangChain,
Google Gemini and Pinecone.

**[Live demo](https://chillman-7.github.io/docuchat/)**: a browser version that
uses your own free Gemini API key.

## Two versions

| | Browser version (`web/`) | Server version (`app.py`) |
|---|---|---|
| Status | Live on GitHub Pages | Run it locally or deploy it yourself |
| Built with | JavaScript, Gemini API | Streamlit, LangChain, Gemini, Pinecone |
| Vector search | Cosine similarity in the browser | Pinecone |
| API keys | Each visitor enters their own | The owner's, behind a passcode |

## How the server version works

1. **Load**: extract the text (page by page for PDFs).
2. **Chunk**: split it into overlapping 1,000-character pieces.
3. **Embed**: turn each piece into a 768-dimension vector with `gemini-embedding-001`.
4. **Store**: save the vectors in Pinecone, in a separate namespace per upload.
5. **Answer**: rewrite follow-ups as standalone questions, retrieve the five
   closest pieces, and have Gemini answer from those only.

PDF answers list the pages that were searched. The app is passcode-protected
because every question uses the owner's API quota. Uploads older than 24 hours
are removed from Pinecone the next time someone uploads a document.

Scanned PDFs (images with no text layer) are not supported.

## Run locally

```bash
python -m venv .venv
.venv\Scripts\activate        # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env        # macOS/Linux: cp .env.example .env
streamlit run app.py
```

Fill in `.env` first: a Gemini API key, a Pinecone API key and a passcode.
The Pinecone index is created on first use.

## Tests

```bash
pip install pytest
pytest
```

The tests run offline and need no API keys.

## Deploy

**GitHub Pages** serves the `gh-pages` branch, which holds the contents of `web/`.
Publish changes with `git subtree push --prefix web origin gh-pages`.

**Streamlit Community Cloud**: create an app from this repo with `app.py` as the
main file, then add these under *Advanced settings > Secrets*:

```toml
GEMINI_API_KEY = "..."
PINECONE_API_KEY = "..."
APP_PASSCODE = "..."
```

**AWS EC2 (Ubuntu 24.04)**: `python deploy/build_user_data.py` writes
`deploy/user_data.sh`. Use it as the instance's user data, then run
`sudo docuchat-setup` on the server to enter the keys. It sets up HTTPS with
Caddy. This path has not been run on a live server yet.
