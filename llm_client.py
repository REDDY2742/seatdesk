import os
from schemas import TripQuery
from mock_llm import mock_parse_trip_request


class LLMError(Exception):
    pass


def extract_trip_query(text: str) -> TripQuery:
    mode = os.getenv("LLM_MODE", "mock")

    if mode == "mock":
        raw = mock_parse_trip_request(text)
        if not raw:
            raise LLMError("Empty reply from model")
        try:
            return TripQuery.model_validate_json(raw)
        except Exception as e:
            raise LLMError(f"Invalid model reply: {e}")

    elif mode == "gemini":
        api_key = os.getenv("GEMINI_API_KEY", "")
        try:
            from google import genai
            from google.genai import types
            client = genai.Client(api_key=api_key)
            response = client.models.generate_content(
                model="gemini-2.0-flash",
                contents=text,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=TripQuery,
                    system_instruction=(
                        "Extract trip search parameters from user text. "
                        "Return JSON with keys: origin, destination, max_fare_inr, bus_type. "
                        "Use null for fields not mentioned. "
                        "bus_type must be one of: AC Sleeper, AC Seater, Non-AC Seater, or null."
                    ),
                ),
            )
            return TripQuery.model_validate_json(response.text)
        except Exception as e:
            raise LLMError(f"Gemini error: {e}")

    else:
        raise LLMError(f"Unknown LLM_MODE: {mode}")
