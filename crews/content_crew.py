
from crewai import Crew, Task, Process

from agents.researcher import create_researcher
from agents.script_writer import create_script_writer
from agents.visual_director import create_visual_director

from models import VideoPlan
from config import Config


def create_content_crew():

    researcher = create_researcher()

    script_writer = create_script_writer()

    visual_director = create_visual_director()

    # TASK 1: Research

    research_task = Task(

        description="""
        Research the following topic:

        Topic: {topic}

        The content is for a educational
        YouTube Shorts video.

        Video duration: {duration} seconds.

        Requirements:

        1. Identify the most important information.
        2. Keep the information concise and useful.
        3. Avoid unnecessary explanations.
        4. Identify an engaging opening hook.
        5. Do not invent scientific evidence.
        6. Present Vastu beliefs as traditional beliefs.
        """,

        expected_output="""
        Concise research notes containing relevant
        information, key points and an opening hook.
        """,

        agent=researcher
    )

    # TASK 2: Hindi script

    script_task = Task(

        description="""
        Create the complete voice-over script in {language}.

        Topic: {topic}
        Duration: {duration} seconds. For targets of 20–25 seconds, keep spoken narration within 20–25 seconds; do not use the validation allowance as a script target.
        Style: {style}

        Requirements:

        1. Use natural conversational {language}.
        2. Begin with a strong opening hook.
        3. Target approximately 2 spoken words per second.
        4. Divide the script into short scenes.
        5. Each scene should communicate one idea.
        6. Avoid repeated information.
        7. End with a useful conclusion.
        8. Keep the narration suitable for text-to-speech.
        9. Do not include production instructions
           inside the narration.
        10. Ask to subscribe and follow at the end of each video
        """,

        expected_output="""
        Complete narration in the requested language divided into scenes,
        including opening hook, informative content
        and conclusion.
        """,

        agent=script_writer,

        context=[research_task]
    )

    # TASK 3: Final structured video plan

    visual_task = Task(

        description="""
        Convert the completed script into a complete
        structured video production plan.

        Topic: {topic}
        Duration: {duration} seconds. For targets of 20–25 seconds, keep spoken narration within 20–25 seconds; do not use the validation allowance as a script target.
        Style: {style}

        Video specifications:

        - Platform: YouTube Shorts
        - Orientation: Vertical
        - Aspect ratio: 9:16
        - Resolution: 1080x1920
        - Language: {language}
        - Media: Real photographs and videos

        STRICT OUTPUT REQUIREMENTS:

        Return a complete VideoPlan JSON object.

        The root object MUST contain all four fields:

        1. title
        2. description
        3. hashtags
        4. scenes

        The scenes field is MANDATORY.

        Never return only title, description
        and hashtags.

        Every scene MUST contain:

        - scene_id
        - narration
        - narration_english
        - visual_keywords
        - caption
        - search_query
        - fallback_query
        - media_type
        - duration

        Scene requirements:

        - Each scene should be around 4-7 seconds.
        - Create enough scenes for the requested duration.
        - Scene IDs must start at 1.
        - Preserve the script narration verbatim in {language}; never rewrite it for search.
        - First translate each scene faithfully into English in narration_english.
        - Extract concrete objects, rooms, colours, directions, materials and actions into visual_keywords.
        - Captions must be short phrases in {language}.
        - For Vastu and Indian domestic topics prioritize authentic Indian flats, apartments, houses, kitchens, doors, balconies and interiors. Do not force Indian homes into unrelated topics.
        - Search for the specific visible subject in the current narration, not merely the overall topic.
        - Preserve colour and object in both queries: e.g. "Indian home blue entrance door", fallback "blue wooden front door".
        - Use concise 2–6 word stock search phrases. Prefer real photos for specific objects and real footage for actions.
        - Compass direction cannot be verified from an ordinary photograph. Never claim a stock door faces north or east; use a relevant door or compass illustration context without implying verified orientation.
        - Never replace a specified object or colour with an unrelated one. For abstract claims show the concrete subject, not generic scenery.
        - Avoid repeating the same visual concept unless narration requires it.
        - Search queries must be English.
        - Search queries must describe visible objects
          or realistic physical locations.
        - Media type must be either photo or video.
        - Total scene duration should approximately
          equal the requested video duration.

        Return the complete structured output.
        Do not omit any required fields.
        Do not return markdown explanations.
        """,

        expected_output="""
        A valid VideoPlan JSON object containing:

        title: string
        description: string
        hashtags: array of strings
        scenes: non-empty array of Scene objects

        Each Scene contains all nine mandatory fields.

        The output must include every scene required
        to generate the complete video.
        """,

        agent=visual_director,

        context=[script_task],

        output_pydantic=VideoPlan
    )

    return Crew(

        agents=[
            researcher,
            script_writer,
            visual_director
        ],

        tasks=[
            research_task,
            script_task,
            visual_task
        ],

        process=Process.sequential,

        verbose=True
    )
