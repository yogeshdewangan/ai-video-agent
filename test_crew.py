
from crews.content_crew import create_content_crew
from models import VideoPlan


crew = create_content_crew()

result = crew.kickoff(
    inputs={
        "topic": "बेडरूम के महत्वपूर्ण वास्तु नियम",
        "duration": 30,
        "style": "educational"
    }
)

if result.pydantic is not None:

    plan = VideoPlan.model_validate(
        result.pydantic.model_dump()
    )

else:

    plan = VideoPlan.model_validate_json(
        result.raw
    )

print("\nVALIDATION SUCCESSFUL")

print(f"Title: {plan.title}")

print(f"Total scenes: {len(plan.scenes)}")

print(
    plan.model_dump_json(indent=4)
)
