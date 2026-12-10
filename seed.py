from pymongo.errors import PyMongoError

from db import DEFAULT_PROMPT, seed_default_prompt


def main():
    try:
        seed_default_prompt()
        print(f"Prompt '{DEFAULT_PROMPT['_id']}' is ready in the 'prompts' collection.")
    except PyMongoError as exc:
        print(f"Failed to seed prompt in MongoDB: {exc}")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
