from flask import Blueprint, jsonify, request
from pymongo.errors import PyMongoError

from config import Config
from db import get_prompt_by_id, save_history, save_history_batch
from services.openai_service import (
    OpenAIServiceError,
    build_prompt,
    get_ai_response,
    get_batch_ai_responses,
)

api_bp = Blueprint("api", __name__)


def _parse_json_body():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return None, (jsonify({"error": "Request body must be a valid JSON object."}), 400)
    return data, None


def _load_prompt_template():
    try:
        prompt_doc = get_prompt_by_id(Config.DEFAULT_PROMPT_ID)
    except PyMongoError:
        return None, (jsonify({"error": "Database error while fetching prompt template."}), 503)

    if not prompt_doc or not isinstance(prompt_doc.get("template"), str):
        return None, (jsonify({"error": f"Prompt '{Config.DEFAULT_PROMPT_ID}' not found."}), 404)

    return prompt_doc, None


@api_bp.route("/ask", methods=["POST"])
def ask():
    data, error_response = _parse_json_body()
    if error_response:
        return error_response

    user_input = data.get("userInput")
    if not isinstance(user_input, str) or not user_input.strip():
        return jsonify({"error": "'userInput' must be a non-empty string."}), 400

    cleaned_input = user_input.strip()

    prompt_doc, error_response = _load_prompt_template()
    if error_response:
        return error_response

    final_prompt = build_prompt(prompt_doc["template"], cleaned_input)

    try:
        ai_response = get_ai_response(final_prompt)
    except OpenAIServiceError as exc:
        return jsonify({"error": str(exc)}), exc.status_code

    try:
        save_history(
            prompt_id=prompt_doc["_id"],
            user_input=cleaned_input,
            final_prompt=final_prompt,
            response=ai_response,
        )
    except PyMongoError:
        return jsonify({"error": "Database error while saving history."}), 503

    return jsonify({"response": ai_response}), 200


@api_bp.route("/ask/batch", methods=["POST"])
async def ask_batch():
    data, error_response = _parse_json_body()
    if error_response:
        return error_response

    raw_inputs = data.get("userInputs") if "userInputs" in data else data.get("userInput")
    if not isinstance(raw_inputs, list) or len(raw_inputs) == 0:
        return jsonify({"error": "'userInputs' must be a non-empty list of strings."}), 400

    cleaned_inputs = []
    for index, item in enumerate(raw_inputs):
        if not isinstance(item, str) or not item.strip():
            return jsonify({"error": f"Item at index {index} must be a non-empty string."}), 400
        cleaned_inputs.append(item.strip())

    prompt_doc, error_response = _load_prompt_template()
    if error_response:
        return error_response

    template = prompt_doc["template"]
    final_prompts = [build_prompt(template, text) for text in cleaned_inputs]

    try:
        ai_responses = await get_batch_ai_responses(final_prompts)
    except OpenAIServiceError as exc:
        return jsonify({"error": str(exc)}), exc.status_code

    history_entries = [
        {
            "prompt_id": prompt_doc["_id"],
            "user_input": user_text,
            "final_prompt": final_prompt,
            "response": ai_response,
        }
        for user_text, final_prompt, ai_response in zip(
            cleaned_inputs, final_prompts, ai_responses
        )
    ]

    try:
        save_history_batch(history_entries)
    except PyMongoError:
        return jsonify({"error": "Database error while saving history."}), 503

    return jsonify({"responses": ai_responses}), 200
