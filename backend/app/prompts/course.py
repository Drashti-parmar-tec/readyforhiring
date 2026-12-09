"""Compact, explicit prompt for structured Learning Academy courses."""


def build_course_generation_prompt(course_name: str) -> str:
    """Build a short prompt that emphasizes valid nested JSON objects."""

    topic = course_name.strip()

    return f"""
Create a practical beginner course about: {topic}

Use simple, accurate English for students and freshers. Keep every module
specific to this topic.

Return exactly one syntactically valid JSON object. Return JSON only:
no Markdown, no code fences, no comments, and no text before or after it.

IMPORTANT JSON STRUCTURE:
- "modules" MUST be an array of 4 separate JSON OBJECTS.
- Every module object MUST start with {{ and end with }}.
- Separate module objects with commas.
- Do not put module fields directly inside the array without their own braces.
- Every module's "lessons" value MUST be an array of 2 separate lesson objects.
- Every lesson object MUST start with {{ and end with }}.
- Check that all arrays and objects are properly closed before responding.

Use this exact structure and field names:
{{
  "title": "Course title",
  "description": "Short course description",
  "difficulty": "Beginner",
  "estimated_hours": 5,
  "target_audience": "Students and freshers",
  "prerequisites": ["Basic computer skills"],
  "learning_outcomes": ["Outcome 1", "Outcome 2"],
  "modules": [
    {{
      "module_number": 1,
      "title": "Module 1 title",
      "description": "Short module description",
      "lessons": [
        {{
          "lesson_number": 1,
          "title": "Lesson 1 title",
          "content": "A concise teaching explanation of about 45-65 words.",
          "key_points": ["Point 1", "Point 2"],
          "example": "A short practical example.",
          "practice_task": "One practical exercise."
        }},
        {{
          "lesson_number": 2,
          "title": "Lesson 2 title",
          "content": "A concise teaching explanation of about 45-65 words.",
          "key_points": ["Point 1", "Point 2"],
          "example": "A short practical example.",
          "practice_task": "One practical exercise."
        }}
      ]
    }},
    {{
      "module_number": 2,
      "title": "Module 2 title",
      "description": "Short module description",
      "lessons": [
        {{
          "lesson_number": 3,
          "title": "Lesson 3 title",
          "content": "A concise teaching explanation of about 45-65 words.",
          "key_points": ["Point 1", "Point 2"],
          "example": "A short practical example.",
          "practice_task": "One practical exercise."
        }},
        {{
          "lesson_number": 4,
          "title": "Lesson 4 title",
          "content": "A concise teaching explanation of about 45-65 words.",
          "key_points": ["Point 1", "Point 2"],
          "example": "A short practical example.",
          "practice_task": "One practical exercise."
        }}
      ]
    }},
    {{
      "module_number": 3,
      "title": "Module 3 title",
      "description": "Short module description",
      "lessons": [
        {{
          "lesson_number": 5,
          "title": "Lesson 5 title",
          "content": "A concise teaching explanation of about 45-65 words.",
          "key_points": ["Point 1", "Point 2"],
          "example": "A short practical example.",
          "practice_task": "One practical exercise."
        }},
        {{
          "lesson_number": 6,
          "title": "Lesson 6 title",
          "content": "A concise teaching explanation of about 45-65 words.",
          "key_points": ["Point 1", "Point 2"],
          "example": "A short practical example.",
          "practice_task": "One practical exercise."
        }}
      ]
    }},
    {{
      "module_number": 4,
      "title": "Module 4 title",
      "description": "Short module description",
      "lessons": [
        {{
          "lesson_number": 7,
          "title": "Lesson 7 title",
          "content": "A concise teaching explanation of about 45-65 words.",
          "key_points": ["Point 1", "Point 2"],
          "example": "A short practical example.",
          "practice_task": "One practical exercise."
        }},
        {{
          "lesson_number": 8,
          "title": "Lesson 8 title",
          "content": "A concise teaching explanation of about 45-65 words.",
          "key_points": ["Point 1", "Point 2"],
          "example": "A short practical example.",
          "practice_task": "One practical exercise."
        }}
      ]
    }}
  ]
}}

Content requirements:
- Exactly 4 modules and exactly 2 lessons per module.
- Number modules 1, 2, 3, 4.
- Number lessons globally 1 through 8, in order.
- Teach foundations first, then core skills, then practical application/project.
- Each lesson needs 2 key points, one example, and one practice task.
- Keep each lesson's content to about 45-65 words to limit output size.
- estimated_hours must be a positive integer.
- Do not add fields, remove fields, or change field names.
- Before responding, verify the JSON brackets, commas, and quotation marks.
"""
