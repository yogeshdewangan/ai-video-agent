import os

from crewai import Agent
from crewai_tools import SerperDevTool

from llm_manager import LLMManager


def create_researcher():

    tools = []

    if os.getenv("SERPER_API_KEY"):
        tools.append(SerperDevTool())

    return Agent(

        role="Content Research Specialist",

        goal=(
            "Research the given topic and identify "
            "accurate and useful information for "
            "short educational videos."
        ),

        backstory=(
            "You are an experienced content researcher "
            "who verifies information and distinguishes "
            "facts from traditional beliefs."
        ),

        llm=LLMManager.get_llm(),

        tools=tools,

        verbose=True,

        allow_delegation=False,

        max_iter=4
    )