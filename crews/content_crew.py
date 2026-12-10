
from crewai import Crew, Task, Process

from agents.researcher import create_researcher
from agents.script_writer import create_script_writer
from agents.visual_director import create_visual_director

from models import VideoPlan


def create_content_crew():

    researcher = create_researcher()

    script_writer = create_script_writer()

    visual_director = create_visual_director()

    # TASK 1: Research

    research_task = Task(

        description="""
        Research the following topic:

        Topic: {topic}

        The content is for a Hindi educational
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
        Create an engaging Hindi voice-over script.

        Topic: {topic}
        Duration: {duration} seconds. For targets of 20–25 seconds, keep spoken narration within 20–25 seconds; do not use the validation allowance as a script target.
        Style: {style}

        Requirements:

        1. Use natural conversational Hindi.
        2. Begin with a strong opening hook.
        3. Target approximately 2 Hindi words per second.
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
        Complete Hindi narration divided into scenes,
        including opening hook, informative content
        and conclusion.
        """,

        agent=script_writer,

        context=[research_task]
    )

    # TASK 3: Final structured video plan

    visual_task = Task(

        description="""
        Convert the Hindi script into a complete
        structured video production plan.

        Topic: {topic}
        Duration: {duration} seconds. For targets of 20–25 seconds, keep spoken narration within 20–25 seconds; do not use the validation allowance as a script target.
        Style: {style}

        Video specifications:

        - Platform: YouTube Shorts
        - Orientation: Vertical
        - Aspect ratio: 9:16
        - Resolution: 1080x1920
        - Language: Hindi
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
        - caption
        - search_query
        - fallback_query
        - media_type
        - duration

        Scene requirements:

        - Each scene should be around 4-7 seconds.
        - Create enough scenes for the requested duration.
        - Scene IDs must start at 1.
        - Narration must be natural Hindi.
        - Captions must be short Hindi phrases.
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

        Each Scene contains all seven mandatory fields.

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
