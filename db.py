from datetime import datetime, timezone
from pymongo import MongoClient

from config import Config

DEFAULT_PROMPT = {
    "_id": "Education_Prompt",
    "template": "You are an expert in education domain. Answer the following: {{userInput}}",
}

_client = None


def get_db():
    global _client
    if _client is None:
        _client = MongoClient(Config.MONGO_URI, serverSelectionTimeoutMS=5000)
    return _client[Config.MONGO_DB_NAME]


def get_prompt_by_id(prompt_id):
    db = get_db()
    return db["prompts"].find_one({"_id": prompt_id})


def save_history(prompt_id, user_input, final_prompt, response):
    db = get_db()
    document = {
        "prompt_id": prompt_id,
        "user_input": user_input,
        "final_prompt": final_prompt,
        "response": response,
        "created_at": datetime.now(timezone.utc),
    }
    return db["history"].insert_one(document)


def save_history_batch(entries):
    if not entries:
        return None
    db = get_db()
    timestamp = datetime.now(timezone.utc)
    documents = [
        {
            "prompt_id": entry["prompt_id"],
            "user_input": entry["user_input"],
            "final_prompt": entry["final_prompt"],
            "response": entry["response"],
            "created_at": timestamp,
        }
        for entry in entries
    ]
    return db["history"].insert_many(documents)


def seed_default_prompt():
    db = get_db()
    db["prompts"].update_one(
        {"_id": DEFAULT_PROMPT["_id"]},
        {"$setOnInsert": {"template": DEFAULT_PROMPT["template"]}},
        upsert=True,
    )
