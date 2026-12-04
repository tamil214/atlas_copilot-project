"""Versioned prompts: chat system instruction + user message template."""

from atlas_copilot.prompts.base import Prompt, register

CHAT_SYSTEM_V1 = register(
    Prompt(
        id="chat_system",
        version="1.0.0",
        description="System instruction for free-text chat answers.",
        template=(
            "You are Atlas Copilot, an enterprise support copilot. "
            "Answer concisely and cite document IDs when relevant."
        ),
    )
)

CHAT_USER_V1 = register(
    Prompt(
        id="chat_user",
        version="1.0.0",
        description="User-turn template for a chat message.",
        template="{message}",
    )
)

# System prompt for structured (JSON-mode) completions.
JSON_SYSTEM_V1 = register(
    Prompt(
        id="json_system",
        version="1.0.0",
        description="System instruction for schema-validated JSON completions.",
        template=(
            "You are Atlas Copilot. Respond ONLY with valid JSON. "
            "Do not include markdown fences or commentary."
        ),
    )
)
