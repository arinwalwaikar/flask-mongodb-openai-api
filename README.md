# Flask MongoDB OpenAI Prompt API

This is a simple Flask backend project that reads a prompt template from MongoDB, puts the user's question into it, calls the OpenAI API, and saves every request and response into a `history` collection in MongoDB.

It has two endpoints:
- `POST /ask` for a single question
- `POST /ask/batch` for a list of questions processed asynchronously in the same order

## Folder Structure

- `app.py` - Flask app setup and server entry point
- `config.py` - Loads environment variables from `.env`
- `db.py` - MongoDB connection and helper functions for `prompts` and `history`
- `routes.py` - API endpoints (`/ask` and `/ask/batch`)
- `seed.py` - Inserts the default `Education_Prompt` into the `prompts` collection
- `services/openai_service.py` - Builds the final prompt and handles sync/async OpenAI calls
- `tests/test_app.py` - Unit tests for endpoints, validation, DB operations, and async ordering

## Setup

1. Create and activate a virtual environment:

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

2. Install packages:

   ```bash
   pip install -r requirements.txt
   ```

3. Create a `.env` file using `.env.example` and add your MongoDB URI and OpenAI API key:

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

4. Insert the default prompt into MongoDB:

   ```bash
   python seed.py
   ```

   This adds the following document to the `prompts` collection:

   ```json
   {
       "_id": "Education_Prompt",
       "template": "You are an expert in education domain. Answer the following: {{userInput}}"
   }
   ```

5. Start the server:

   ```bash
   python app.py
   ```

   The app runs on `http://localhost:5000`.

## API Usage

### 1. Single Request (`POST /ask`)

Request body:
```json
{
    "userInput": "How much should I score in each subject to pass CA final?"
}
```

Response:
```json
{
    "response": "..."
}
```

### 2. Batch Request (`POST /ask/batch`)

Processes all strings asynchronously using `asyncio.gather` and `AsyncOpenAI`, saves each pair in `history`, and returns the responses in the same order.

Request body:
```json
{
    "userInputs": [
        "How much should I score in each subject to pass CA final?",
        "How many groups are there in CA final?"
    ]
}
```

Response:
```json
{
    "responses": [
        "...",
        "..."
    ]
}
```

## Running Tests

```bash
pytest -v
```
