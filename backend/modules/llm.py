import os
import requests
from langchain.schema import HumanMessage, SystemMessage


class OpenRouterChat:
    """
    Wrapper around OpenRouter's chat completion API.
    """

    def __init__(self):
        self.api_key = os.getenv("OPENROUTER_API_KEY")
        self.model = os.getenv("OPENROUTER_CHAT_MODEL", "openrouter/free")
        self.base_url = "https://openrouter.ai/api/v1/chat/completions"

        if not self.api_key:
            raise ValueError("OPENROUTER_API_KEY environment variable not set")

    def chat(self, messages: list, system_prompt: str = None) -> tuple[str, str]:
        """
        Send a chat request to OpenRouter.

        Args:
            messages: List of dicts with 'role' and 'content' keys
            system_prompt: Optional system prompt to prepend

        Returns:
            Tuple of (response_text, model_actually_used)
        """
        request_messages = []

        if system_prompt:
            request_messages.append({
                "role": "system",
                "content": system_prompt
            })

        request_messages.extend(messages)

        response = requests.post(
            self.base_url,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": self.model,
                "messages": request_messages,
            },
        )

        if response.status_code != 200:
            raise RuntimeError(f"OpenRouter chat API error: {response.text}")

        data = response.json()
        answer = data["choices"][0]["message"]["content"]
        model_used = data.get("model", self.model)

        usage = data.get("usage", {}) or {}
        input_tokens = usage.get("prompt_tokens") or usage.get("input_tokens")
        output_tokens = usage.get("completion_tokens") or usage.get("output_tokens")
        total_tokens = usage.get("total_tokens")

        return answer, model_used, {
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "total_tokens": total_tokens,
        }
