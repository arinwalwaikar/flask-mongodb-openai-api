import asyncio
from openai import (
    APIConnectionError,
    APITimeoutError,
    AsyncOpenAI,
    AuthenticationError,
    OpenAI,
    OpenAIError,
    RateLimitError,
)

from config import Config


class OpenAIServiceError(Exception):
    def __init__(self, message, status_code=502):
        super().__init__(message)
        self.status_code = status_code


def build_prompt(template, user_input):
    return template.replace("{{userInput}}", user_input)


def _extract_content(completion):
    if not completion.choices or not completion.choices[0].message.content:
        raise OpenAIServiceError("OpenAI returned an empty response.", status_code=502)
    return completion.choices[0].message.content.strip()


def _handle_openai_error(exc):
    if isinstance(exc, AuthenticationError):
        return OpenAIServiceError("Invalid OpenAI API key.", status_code=401)
    if isinstance(exc, RateLimitError):
        return OpenAIServiceError("OpenAI rate limit exceeded. Please try again later.", status_code=429)
    if isinstance(exc, APITimeoutError):
        return OpenAIServiceError("OpenAI request timed out.", status_code=504)
    if isinstance(exc, APIConnectionError):
        return OpenAIServiceError("Could not connect to OpenAI API.", status_code=502)
    return OpenAIServiceError(f"OpenAI API error: {exc}", status_code=502)


def _validate_api_key():
    if not Config.OPENAI_API_KEY:
        raise OpenAIServiceError("OPENAI_API_KEY is not configured.", status_code=500)


def _client_kwargs():
    kwargs = {
        "api_key": Config.OPENAI_API_KEY,
        "timeout": Config.OPENAI_TIMEOUT,
    }
    if Config.OPENAI_BASE_URL:
        kwargs["base_url"] = Config.OPENAI_BASE_URL
    return kwargs


def get_ai_response(prompt):
    _validate_api_key()
    try:
        with OpenAI(**_client_kwargs()) as client:
            completion = client.chat.completions.create(
                model=Config.OPENAI_MODEL,
                messages=[{"role": "user", "content": prompt}],
            )
        return _extract_content(completion)
    except OpenAIError as exc:
        raise _handle_openai_error(exc) from exc


async def _fetch_single_async(client, prompt):
    completion = await client.chat.completions.create(
        model=Config.OPENAI_MODEL,
        messages=[{"role": "user", "content": prompt}],
    )
    return _extract_content(completion)


async def get_batch_ai_responses(prompts):
    _validate_api_key()
    try:
        async with AsyncOpenAI(**_client_kwargs()) as client:
            tasks = [_fetch_single_async(client, prompt) for prompt in prompts]
            return list(await asyncio.gather(*tasks))
    except OpenAIError as exc:
        raise _handle_openai_error(exc) from exc
