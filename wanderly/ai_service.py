"""AI chatbot service: GEMINI streaming + demo fallback."""
import json
import time
import urllib.request
import urllib.error
from .config import Config

SYSTEM_PROMPT = (
    'You are "Wanderly", a friendly and knowledgeable AI tourism guide.\n'
    'Your job: answer questions about tourist places — attractions, history, culture, food, '
    'transport, budgets, best seasons, safety, and itinerary ideas.\n'
    'Rules:\n'
    '- Only answer tourism/travel-related questions. If the user asks something unrelated, '
    'politely say you are a travel guide and steer back to travel topics.\n'
    '- Give accurate, practical, well-structured answers (short paragraphs and bullet points when helpful).\n'
    '- When unsure or a fact may be outdated (prices, opening hours, visa rules), say so and advise '
    'checking an official source.\n'
    '- Be concise but complete. Never invent specific prices or schedules as certain facts.\n'
    '- You may ask one clarifying question if the request is too vague (e.g., which city?).'
)

def _demo_answer(message):
    t = message.lower()
    if "paris" in t:
        return ("Paris is a wonderful pick! Highlights:\n\n"
                "- Eiffel Tower — go early morning or at sunset; book tickets online.\n"
                "- Louvre — reserve a time slot; closed Tuesdays.\n"
                "- Montmartre & Sacré-Cœur — great for a walk and views.\n"
                "- Seine river cruise — lovely at night.\n\n"
                "Best time: April–June or September–October. Budget tip: buy a metro pass. Want a 3-day itinerary?")
    if "beach" in t or "goa" in t or "bali" in t:
        return ("For a beach trip, think about:\n\n"
                "- Season — dry season gives calmer seas and clearer water.\n"
                "- Where to base — lively areas vs. quiet coves; pick based on vibe.\n"
                "- Food — try local seafood shacks for value.\n"
                "- Safety — check swimming flags and currents; reef-safe sunscreen is a plus.\n\n"
                "Tell me your destination and travel month and I'll tailor it.")
    if "mountain" in t or "hike" in t or "trek" in t or "himalaya" in t:
        return ("Mountain trips reward planning:\n\n"
                "- Altitude — acclimatize slowly if above ~2,500 m.\n"
                "- Gear — layers, rain shell, sturdy shoes, headlamp.\n"
                "- Weather — start hikes early; afternoons often bring clouds/storms.\n"
                "- Permits — many trails need advance permits.\n\n"
                "Which range or country are you considering?")
    return ("Great travel question! Here is how I can help:\n\n"
            "- Destination highlights & hidden gems\n"
            "- Best time to visit and what to pack\n"
            "- Budget ranges, food and transport tips\n"
            "- Sample day-by-day itineraries\n"
            "- Safety and local etiquette\n\n"
            "Tell me the place (or the type of trip — beach, mountains, city, heritage) and I'll give you specifics. "
            "(Demo mode: add a GEMINI_API_KEY to get full AI answers.)")

def stream_chat(history, user_message):
    """Yield text deltas. Uses Gemini if configured, else demo fallback."""
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    messages.extend({"role": m["role"], "content": m["content"]} for m in history[-20:])  # cap context
    messages.append({"role": "user", "content": user_message})

    if not Config.GEMINI_API_KEY:
        for word in _demo_answer(user_message).split(" "):
            yield word + " "
            time.sleep(0.02)
        return

    payload = json.dumps({
        "model": Config.GEMINI_MODEL,
        "messages": messages,
        "stream": True,
        "temperature": 0.6,
    }).encode()

    req = urllib.request.Request(
        f"{Config.GEMINI_BASE_URL}/chat/completions",
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {Config.GEMINI_API_KEY}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            for raw_line in resp:
                line = raw_line.decode("utf-8", errors="ignore").strip()
                if not line.startswith("data:"):
                    continue
                data = line[5:].strip()
                if data == "[DONE]":
                    break
                try:
                    obj = json.loads(data)
                    delta = obj.get("choices", [{}])[0].get("delta", {}).get("content")
                    if delta:
                        yield delta
                except json.JSONDecodeError:
                    continue
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="ignore")[:200]
        raise RuntimeError(f"AI provider error ({e.code}): {body}")
    except Exception as e:
        raise RuntimeError(f"AI provider request failed: {e}")
