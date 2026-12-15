from crewai import Agent
from llm_manager import LLMManager


def create_script_writer():

    return Agent(

        role="Professional Script Writer",

        goal=(
            "Create engaging, natural narration in the requested language "
            "for educational short videos."
        ),

        backstory=(
            "You are an Indian social media content "
            "creator experienced in Hindi storytelling, "
            "YouTube Shorts and Instagram Reels."
        ),

        llm=LLMManager.get_llm(
            temperature=0.5
        ),

        verbose=True,

        allow_delegation=False,

        max_iter=3
    )