
from crewai import LLM

from config import Config


class LLMManager:

    @staticmethod
    def get_llm(temperature=0.2):

        if not Config.ANTHROPIC_API_KEY:

            raise RuntimeError(
                "ANTHROPIC_API_KEY is missing"
            )

        return LLM(

            model=Config.CLAUDE_MODEL,

            api_key=Config.ANTHROPIC_API_KEY,

            temperature=temperature,

            max_tokens=8192,

            timeout=180
        )
