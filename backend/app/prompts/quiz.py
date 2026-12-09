"""Prompt builder for generating course assessments."""

import json
from typing import Any


def build_quiz_generation_prompt(course_content: dict[str, Any]) -> str:
    """Build instructions for a final quiz grounded in the supplied course."""

    # Pass only the learning material needed to write the assessment.
    course_material = {
        "title": course_content.get("title", ""),
        "description": course_content.get("description", ""),
        "learning_outcomes": course_content.get("learning_outcomes", []),
        "modules": course_content.get("modules", []),
    }

    serialized_material = json.dumps(
        course_material,
        ensure_ascii=False,
        separators=(",", ":"),
    )

    return f"""
You are creating the final assessment for a ReadyForHiring learning course.

Use ONLY the course material supplied below. Do not test facts, tools, or
techniques that are not taught or reasonably explained in that material.

COURSE MATERIAL:
{serialized_material}

Create exactly 10 multiple-choice questions for the final course assessment.

REQUIREMENTS:
- Write questions in clear, simple English.
- Cover the course modules and learning outcomes fairly.
- Test understanding and practical application, not just memorization.
- Each question must have exactly 4 distinct answer options.
- Exactly one option must be correct for each question.
- Avoid trick questions, ambiguous wording, and "all of the above".
- Do not repeat the same question or test the same fact repeatedly.
- Keep the difficulty appropriate for the course difficulty.
- Provide a short explanation of why the correct answer is right.
- Use question numbers from 1 through 10.
- The correct answer must be represented by its zero-based option index
  (0, 1, 2, or 3), not by copying the answer text.

Return ONLY a valid JSON object with this exact structure:
{{
  "title": "Final Assessment: <course title>",
  "instructions": "Choose the one best answer for each question.",
  "questions": [
    {{
      "question_number": 1,
      "question": "Question text",
      "options": [
        "Option A",
        "Option B",
        "Option C",
        "Option D"
      ],
      "correct_option": 0,
      "explanation": "Brief explanation grounded in the course material."
    }}
  ]
}}

Do not include Markdown fences, comments, or any text outside the JSON object.
""".strip()
