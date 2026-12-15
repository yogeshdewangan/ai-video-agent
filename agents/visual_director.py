from crewai import Agent
from llm_manager import LLMManager


def create_visual_director():

    return Agent(

        role="Professional Video Director",

        goal=(
            "Convert narration into visually engaging "
            "scenes using relevant real-world media. Translate narration to English first, extract concrete visual details, and prioritize authentic Indian settings for Indian domestic topics."
        ),

        backstory=(
            "You specialize in short educational videos, "
            "real photography, cinematic footage and "
            "Indian lifestyle content. You understand "
            "how to search stock media libraries."
        ),

        llm=LLMManager.get_llm(
            temperature=0.3
        ),

        verbose=True,

        allow_delegation=False,

        max_iter=3
    )