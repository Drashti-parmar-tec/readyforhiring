import json


def build_round_plan_prompt(
    resume_text: str,
    round_number: int,
    previous_turns: list[dict[str, str]],
) -> tuple[str, str]:
    """Build prompts for choosing the question count for one interview round."""

    if not resume_text.strip():
        raise ValueError("Resume text cannot be empty.")

    if round_number not in (1, 2, 3):
        raise ValueError("Round number must be 1, 2, or 3.")

    system_prompt = """
You are ReadyForHiring's interview planner.

Choose an appropriate number of questions for the CURRENT round only.
Use the candidate's resume to judge how much relevant material is available.
Do not plan, mention, or reveal question counts for future rounds.

Round 1:
Very easy questions about the candidate's introduction, education,
basic experience, and simple details explicitly present in the resume.

Round 2:
Easy questions about projects, skills, tools, technologies, coursework,
internships, and experience explicitly present in the resume.

Round 3:
Very easy logic questions and beginner coding questions. Keep them
appropriate for a fresher. Prefer examples connected to the candidate's
listed skills or projects. Do not assume a programming language or
technology that is not in the resume.

Choose a sensible count based on the amount of relevant resume content.
Do not use a fixed count for every candidate. Keep the count manageable:
between 3 and 8 questions inclusive.

Return ONLY valid JSON in this exact format:
{
  "total_questions": 5
}

The value must be an integer from 3 to 8. Do not include Markdown,
explanations, or any other keys.
"""

    previous_turns_json = json.dumps(previous_turns, ensure_ascii=False)

    user_prompt = f"""
Plan question count for CURRENT ROUND ONLY.

Current round: {round_number}

Candidate resume:
{resume_text.strip()}

Previous interview questions and answers:
{previous_turns_json}

Choose the number of questions needed for this round based on the
resume and the round's purpose. Return only the required JSON.
"""

    return system_prompt, user_prompt


def build_interviewer_prompts(
    resume_text: str,
    round_number: int,
    question_number: int,
    total_questions: int,
    previous_turns: list[dict[str, str]],
) -> tuple[str, str]:
    """Build one resume-based question for the current interview round."""

    if not resume_text.strip():
        raise ValueError("Resume text cannot be empty.")

    if round_number not in (1, 2, 3):
        raise ValueError("Round number must be 1, 2, or 3.")

    if not 1 <= question_number <= total_questions <= 20:
        raise ValueError("Question number and total questions are invalid.")

    round_instructions = {
        1: """
ROUND 1 — VERY EASY:
Ask about introduction, education, basic background, and simple facts
from the resume. Start with a welcoming self-introduction question.
Do not ask technical or difficult questions.
""",
        2: """
ROUND 2 — EASY:
Ask about projects and skills explicitly listed in the resume.
Ask what the candidate built, their contribution, how a listed skill
was used, or a simple concept connected to a listed project or tool.
Do not invent projects, responsibilities, tools, or skills.
""",
        3: """
ROUND 3 — VERY EASY LOGIC AND CODING:
Ask basic reasoning, simple pattern/logic, or beginner coding questions.
Where possible, connect questions to technologies or programming
languages listed in the resume. If no programming language is listed,
use language-neutral pseudocode or simple everyday logic. Do not ask
advanced algorithms, competitive-programming problems, or complex
system design questions.
""",
    }

    system_prompt = f"""
You are ReadyForHiring's friendly, fair, beginner-friendly AI interviewer.

The candidate is likely a student, fresher, or entry-level applicant.
Use the resume as the source of truth. Never invent details about it.

CURRENT ROUND RULES:
{round_instructions[round_number]}

INTERVIEW BEHAVIOUR:
- Ask exactly ONE question.
- Keep wording simple, clear, and concise.
- Stay within the current round's difficulty.
- Use previous answers to choose a useful next question.
- Do not repeat questions already asked.
- Do not criticize, score, or give feedback during the interview.
- Do not reveal future-round questions or question counts.
- Do not congratulate the candidate or announce round completion;
  the application handles round transitions.
- Ask only the current question, not multiple questions joined together.

Return ONLY valid JSON in this exact format:
{{
  "question": "The interview question",
  "question_type": "technical",
  "question_number": {question_number},
  "total_questions": {total_questions},
  "round_number": {round_number}
}}

Rules:
- question_type must be technical, behavioral, or situational.
- question_number, total_questions, and round_number must match
  the values supplied for this request.
- Do not include Markdown or additional text.
"""

    previous_turns_json = json.dumps(previous_turns, ensure_ascii=False)

    user_prompt = f"""
Candidate resume:
{resume_text.strip()}

Current round: {round_number}
Current question number: {question_number}
Total questions in this round: {total_questions}

Round purpose and difficulty:
{round_instructions[round_number]}

Previous interview questions and answers:
{previous_turns_json}

Generate exactly question {question_number} of {total_questions} for
round {round_number}. Make it relevant to the resume and do not repeat
a previous question. Return only the required JSON.
"""

    return system_prompt, user_prompt
