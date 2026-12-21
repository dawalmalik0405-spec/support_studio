"""Handle social greetings without retrieving documents or calling tools."""
import logging
import re

import requests


_HELLO = r"(?:hi+|hey+|hello+|hiya|greetings|namaste|नमस्ते|good (?:morning|afternoon|evening))(?: there)?"
_GREETING = re.compile(rf"{_HELLO}(?: how are you(?: doing)?)?|how are you(?: doing)?")
_HELP = re.compile(
    rf"(?:{_HELLO} )?(?:what can you (?:help (?:me )?with|do(?: for me)?)|"
    r"how can you help(?: me)?|can you help(?: me)?|what are your capabilities|help)"
)


def introduction(message):
    # A greeting followed by a support request must still go through routing.
    if len(message) > 100:
        return None
    words = re.sub(r"[\s,.!?👋🏻🏼🏽🏾🏿]+", " ", message.casefold()).strip()
    if _HELP.fullmatch(words):
        return "help"
    if _GREETING.fullmatch(words) or (not words and "👋" in message):
        return "greeting"
    return None


def greet(manager, message, *, capabilities=None):
    fallback = "Hello! How can I help you today?"
    prompt = "Greet the customer briefly and ask what they need help with. Do not claim any capabilities."
    if capabilities is not None:
        if not capabilities:
            return "I don't have any documents or lookup tools connected yet. What do you need help with?"
        fallback = "I can " + " and ".join(capabilities) + ". What would you like to know?"
        prompt = "Briefly describe only these capabilities in the first person, then invite a question. " + fallback
    prompt += " Use the customer's language. Keep it to two short sentences. Never request personal details."
    try:
        reply = "".join(manager.generate(
            message, system_prompt=prompt, stream=False, max_tokens=64, timeout=8,
        )).strip()
        if reply and "<think>" not in reply and "</think>" not in reply:
            return reply
    except (requests.RequestException, ValueError, KeyError, IndexError, TypeError, RuntimeError):
        pass
    logging.getLogger("uvicorn.error.studio").warning("Greeting generation unavailable, using fallback.")
    return fallback
