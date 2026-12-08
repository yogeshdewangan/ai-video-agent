from crewai import Agent, Task, Crew, Process

from llm_manager import LLMManager


script_writer = Agent(

    role="Hindi Video Script Writer",

    goal=(
        "Generate engaging Hindi narration "
        "for short informative videos."
    ),

    backstory=(
        "You are a professional Indian content creator "
        "with expertise in Hindi storytelling, "
        "YouTube Shorts and Instagram Reels."
    ),

    llm=LLMManager.get_llm(temperature=0.5),

    verbose=True,

    allow_delegation=False
)


script_task = Task(

    description="""
    Create a Hindi video narration script.

    Topic: {topic}
    Duration: {duration} seconds.

    Requirements:

    - Natural conversational Hindi.
    - Engaging opening hook.
    - Approximately two words per second.
    - Short and clear sentences.
    - Informative content.
    - End with a call to action.
    - Distinguish traditional beliefs from facts.
    - Return only the narration.
    """,

    expected_output="Complete Hindi narration script",

    agent=script_writer
)


crew = Crew(

    agents=[script_writer],

    tasks=[script_task],

    process=Process.sequential,

    verbose=True
)


result = crew.kickoff(
    inputs={
        "topic": "घर के मुख्य द्वार के वास्तु नियम",
        "duration": 30
    }
)

print("\nGenerated Script:\n")
print(result.raw)