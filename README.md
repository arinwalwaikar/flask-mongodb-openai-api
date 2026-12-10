# Flask + MongoDB + OpenAI Prompt Service

A Python Flask backend that fetches prompt templates from MongoDB, fills in user input, calls the OpenAI ChatGPT API (synchronously for single inputs and asynchronously for batches), and stores every request/response pair in MongoDB.

## Project Structure

```text
.
├── app.py                     # Flask app setup and entry point
├── config.py                  # Environment configuration
├── db.py                      # MongoDB connection and collection helpers
├── routes.py                  # API endpoints (/ask and /ask/batch)
├── seed.py                    # Script to insert the default prompt in MongoDB
├── services/
│   ├── __init__.py
│   └── openai_service.py      # Prompt formatting and OpenAI API calls (sync & async)
├── tests/
│   └── test_app.py            # Automated tests (validation, DB, async ordering, errors)
├── .env.example               # Sample environment variables
├── requirements.txt           # Python dependencies
└── README.md
```

## Prerequisites

- Python 3.10+
- MongoDB (local instance or MongoDB Atlas)
- An OpenAI API key

## Setup Instructions

1. **Create and activate a virtual environment**

   Windows (PowerShell):
   ```powershell
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   ```

   macOS / Linux:
   ```bash
   python3 -m venv venv
   source venv/bin/activate
   ```

2. **Install dependencies**

   ```bash
   pip install -r requirements.txt
   ```

3. **Configure environment variables**

   Copy `.env.example` to `.env` and fill in your credentials:

   ```powershell
   Copy-Item .env.example .env
   ```

   Update `.env`:
   ```env
   MONGO_URI=mongodb://localhost:27017/
   MONGO_DB_NAME=prompt_service
   OPENAI_API_KEY=your_openai_api_key_here
   OPENAI_MODEL=gpt-4o-mini
   OPENAI_TIMEOUT=30
   DEFAULT_PROMPT_ID=Education_Prompt
   FLASK_DEBUG=true
   PORT=5000
   ```

4. **Seed the default prompt in MongoDB**

   ```bash
   python seed.py
   ```

   This inserts the following document into the `prompts` collection (if it does not already exist):

   ```json
   {
       "_id": "Education_Prompt",
       "template": "You are an expert in education domain. Answer the following: {{userInput}}"
   }
   ```

   *(Note: running `python app.py` also ensures this default prompt exists automatically.)*

5. **Run the Flask application**

   ```bash
   python app.py
   ```

   The server starts at `http://localhost:5000`.

## API Endpoints

### 1. Single Input — `POST /ask`

Fetches `Education_Prompt` from the `prompts` collection, replaces `{{userInput}}`, calls OpenAI, saves the request/response pair in the `history` collection, and returns the AI response.

**Request:**
```json
{
    "userInput": "How much should I score in each subject to pass CA final?"
}
```

**Response (`200 OK`):**
```json
{
    "response": "To pass the CA Final exam, you must score at least 40% in each individual subject and 50% in aggregate..."
}
```

**Example using `curl`:**
```bash
curl -X POST http://localhost:5000/ask \
  -H "Content-Type: application/json" \
  -d "{\"userInput\": \"How much should I score in each subject to pass CA final?\"}"
```

### 2. Batch Input (Async) — `POST /ask/batch`

Fetches the prompt template from MongoDB once, processes each input string concurrently using `asyncio` and `AsyncOpenAI`, saves every pair in the `history` collection, and returns responses in the exact same order as the input list.

**Request:**
```json
{
    "userInputs": [
        "How much should I score in each subject to pass CA final?",
        "How many groups are there in CA final?"
    ]
}
```

**Response (`200 OK`):**
```json
{
    "responses": [
        "To pass the CA Final exam...",
        "The CA Final exam is divided into two groups..."
    ]
}
```

**Example using `curl`:**
```bash
curl -X POST http://localhost:5000/ask/batch \
  -H "Content-Type: application/json" \
  -d "{\"userInputs\": [\"How much should I score in each subject to pass CA final?\", \"How many groups are there in CA final?\"]}"
```

## Running Tests

Run the automated test suite with `pytest`:

```bash
pytest -v
```
