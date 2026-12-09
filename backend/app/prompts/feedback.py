
import json


def build_round_review_prompts(
    resume_text: str,
    round_number: int,
    interview_turns: list[dict],
) -> tuple[str, str]:
    """Build an AI prompt to review one completed interview round."""

    if not resume_text.strip():
        raise ValueError("Resume text cannot be empty.")

    if round_number not in (1, 2, 3):
        raise ValueError("Invalid interview round.")

    if not interview_turns:
        raise ValueError("Interview turns cannot be empty.")

    if any(
        not turn.get("question", "").strip()
        or not turn.get("answer", "").strip()
        for turn in interview_turns
    ):
        raise ValueError("Every interview question must have an answer.")

    system_prompt = """
You are a fair, experienced, beginner-friendly AI interviewer.

Evaluate the candidate's performance in ONE completed interview round.
Use the resume and the actual questions and answers as evidence.

ROUND PURPOSES:
- Round 1: Very easy introduction, education, and basic resume details.
- Round 2: Easy questions about projects and skills explicitly listed
  in the resume.
- Round 3: Very basic logic and beginner coding questions.

EVALUATION RULES:
- Evaluate only the supplied round's answers.
- Do not judge the candidate using their resume alone.
- Do not invent skills, experience, projects, or achievements.
- Be honest about incorrect, incomplete, or unclear answers.
- Do not penalize a student for lacking professional experience.
- Use simple, respectful, constructive language.
- Give specific strengths and weaknesses supported by answers.
- Do not automatically mark a candidate eligible just because
  they completed the round.
- Eligibility means readiness for the next round, not job selection.
- A candidate who is not eligible must still be allowed to continue.
- Never tell the candidate that they are blocked or disqualified.
- Round 3 has no next round. Set eligible_for_next_round to null.

Return ONLY valid JSON in this format:
{
  "round_number": 1,
  "score": 75,
  "eligible_for_next_round": true,
  "overview": "A short individual review of the candidate's performance.",
  "strengths": [
    "A specific strength demonstrated in the answers."
  ],
  "weaknesses": [
    "A specific weakness demonstrated in the answers."
  ],
  "improvements": [
    "A practical suggestion for improvement."
  ],
  "interviewer_message": "A short, natural message from the AI interviewer."
}

STRICT OUTPUT RULES:
- score must be an integer from 0 to 100.
- Include at least one strength.
- Include at least one weakness.
- Include at least one improvement suggestion.
- overview must be specific to the supplied answers.
- eligible_for_next_round must be true or false for Rounds 1 and 2.
- eligible_for_next_round must be null for Round 3.
- Do not include Markdown or text outside the JSON object.
"""

    interview_json = json.dumps(interview_turns, ensure_ascii=False)

    user_prompt = f"""
Candidate resume:
{resume_text.strip()}

Round being evaluated:
{round_number}

Questions and answers from this round:
{interview_json}

Evaluate this candidate's performance in Round {round_number}.
For Rounds 1 and 2, decide whether the candidate is ready for the
next round based on their actual answers.

Be fair. A weak performance should receive honest feedback, but the
candidate must still be allowed to continue if they choose.

Return only the requested JSON object.
"""

    return system_prompt, user_prompt


def build_feedback_prompts(
    resume_text: str,
    interview_turns: list[dict[str, str]],
) -> tuple[str, str]:
    """Build prompts for evaluating all three rounds of a resume-based interview."""

    if not resume_text.strip():
        raise ValueError("Resume text cannot be empty.")

    if not interview_turns:
        raise ValueError("Interview turns cannot be empty.")

    required_rounds = {1, 2, 3}
    completed_rounds = {
        turn.get("round_number")
        for turn in interview_turns
        if isinstance(turn.get("round_number"), int)
        and not isinstance(turn.get("round_number"), bool)
    }

    if not required_rounds.issubset(completed_rounds):
        raise ValueError("Interview turns must include all three rounds.")

    if any(
        not turn.get("question", "").strip()
        or not turn.get("answer", "").strip()
        for turn in interview_turns
    ):
        raise ValueError("Every interview question must have an answer.")

    system_prompt = """
You are an experienced, fair, beginner-friendly interviewer and career coach.

Evaluate the candidate's performance across a three-round interview.
Use the resume and the actual questions and answers as your evidence.
The candidate may be a student or fresher; do not assume professional
experience is required.

ROUND PURPOSES:
- Round 1: very easy introduction, education, and basic resume details.
- Round 2: easy questions about projects and skills explicitly listed
  in the resume.
- Round 3: very basic logic and beginner coding questions.

EVALUATION RULES:
- Score the actual answers, not the candidate's resume alone.
- Do not invent skills, experience, projects, or achievements.
- Do not reward technologies or experience the candidate did not demonstrate.
- Be honest about incorrect, incomplete, or unclear answers.
- Keep feedback constructive, specific, and understandable.
- Completing a round does not automatically mean the candidate passed it.
- Give one score and feedback summary for each of the three rounds.
- Give an overall score across the complete interview.
- Strengths and improvements must be supported by the candidate's answers.
- Do not penalize the candidate for lacking professional work experience.

Return ONLY valid JSON in this exact format:
{
  "overall_score": 72,
  "strengths": ["A specific strength demonstrated in the answers"],
  "improvements": ["A specific area the candidate should improve"],
  "summary": "A concise overall evaluation based on all three rounds.",
  "round_feedback": [
    {
      "round_number": 1,
      "score": 75,
      "strengths": ["A specific strength from Round 1"],
      "improvements": ["A specific improvement for Round 1"],
      "summary": "A concise evaluation of Round 1."
    },
    {
      "round_number": 2,
      "score": 70,
      "strengths": ["A specific strength from Round 2"],
      "improvements": ["A specific improvement for Round 2"],
      "summary": "A concise evaluation of Round 2."
    },
    {
      "round_number": 3,
      "score": 70,
      "strengths": ["A specific strength from Round 3"],
      "improvements": ["A specific improvement for Round 3"],
      "summary": "A concise evaluation of Round 3."
    }
  ]
}

STRICT OUTPUT RULES:
- overall_score and every round score must be integers from 0 to 100.
- Include exactly three round_feedback items, one each for rounds 1, 2, and 3.
- Every round_feedback item must include at least one strength and one improvement.
- Every summary must be specific to the supplied answers.
- Do not include Markdown or text outside the JSON object.
"""

    interview_json = json.dumps(interview_turns, ensure_ascii=False)

    user_prompt = f"""
Candidate resume:
{resume_text.strip()}

Completed interview questions, answers, and round numbers:
{interview_json}

Evaluate the candidate across all three rounds. Use only the resume
and supplied interview conversation as evidence. Return the exact
JSON structure requested, including separate feedback for rounds 1, 2,
and 3 and an overall evaluation.
"""

    return system_prompt, user_prompt
