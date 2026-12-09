import json
import logging
import re
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

from groq import APIStatusError
from pydantic import ValidationError

from app.config import get_settings
from app.prompts.career import build_career_prompts
from app.schemas import CareerDiscoverResponse, CareerRoadmapResponse
from app.services.groq_client import (
    call_with_rate_limit_retry,
    get_groq_client,
)

CAREER_DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "careers.json"

MAX_OUTPUT_RETRIES = 1
MAX_CAREERS_IN_PROMPT = 10
MIN_CAREERS_IN_PROMPT = 5
MAX_PROMPT_CHARACTERS = 12000

# These aliases let profile values such as "CA" and "B.Com" match
# the broader stream names used by the career catalogue.
STREAM_ALIASES = {
    "ca": {"commerce accounting", "finance banking"},
    "chartered accountancy": {"commerce accounting", "finance banking"},
    "chartered accountant": {"commerce accounting", "finance banking"},
    "bcom": {"commerce accounting", "finance banking"},
    "b com": {"commerce accounting", "finance banking"},
    "commerce": {"commerce accounting", "finance banking"},
    "accounting": {"commerce accounting", "finance banking"},
    "finance": {"finance banking", "commerce accounting"},
    "medical": {"medical life sciences", "nursing", "pharmacy"},
    "healthcare": {"medical life sciences", "nursing", "pharmacy"},
    "computer science": {"computer science it"},
    "it": {"computer science it"},
    "psychology": {"psychology counselling"},
    "law": {"law public policy"},
    "architecture": {"architecture built environment"},
}


class CareerServiceError(Exception):
    """Raised when career recommendations cannot be generated."""


def load_career_catalog() -> dict[str, Any]:
    """Load and validate the available career records."""

    try:
        with CAREER_DATA_PATH.open(encoding="utf-8") as file:
            catalog = json.load(file)
    except (OSError, json.JSONDecodeError) as exc:
        raise CareerServiceError("The career catalog could not be loaded.") from exc

    if not isinstance(catalog, dict):
        raise CareerServiceError("The career catalog has an invalid format.")

    careers = catalog.get("careers")

    if not isinstance(careers, list) or not careers:
        raise CareerServiceError("The career catalog contains no careers.")

    career_ids = [career.get("id") for career in careers if isinstance(career, dict)]

    if len(career_ids) != len(careers):
        raise CareerServiceError(
            "The career catalog contains an invalid career record."
        )

    if any(not isinstance(career_id, str) or not career_id for career_id in career_ids):
        raise CareerServiceError("The career catalog contains an invalid career ID.")

    if len(career_ids) != len(set(career_ids)):
        raise CareerServiceError("The career catalog contains duplicate career IDs.")

    return catalog


def _normalise(value: Any) -> str:
    """Convert a value to simple lowercase text for matching."""

    if value is None:
        return ""
    if isinstance(value, (list, tuple, set)):
        return " ".join(_normalise(item) for item in value)
    return re.sub(r"[^a-z0-9]+", " ", str(value).lower()).strip()


def _stream_names(value: Any) -> set[str]:
    """Return canonical stream names for a profile or catalogue stream."""

    normalised = _normalise(value)
    if not normalised:
        return set()

    names = {normalised}
    names.update(STREAM_ALIASES.get(normalised, set()))
    return names


def _career_streams(career: dict[str, Any]) -> set[str]:
    streams = _stream_names(career.get("stream"))
    related = career.get("related_streams") or []
    if isinstance(related, list):
        for item in related:
            streams.update(_stream_names(item))
    return streams


def _compact_career(career: dict[str, Any]) -> dict[str, Any]:
    """Keep only concise fields needed to rank and explain career matches."""

    compact: dict[str, Any] = {}

    # Keep the catalogue payload deliberately small. Long descriptions,
    # project examples, and broad soft-skill lists were pushing the prompt
    # beyond the free Groq token budget.
    for field, limit in (
        ("id", 80),
        ("title", 100),
        ("stream", 80),
        ("qualification", 100),
        ("licensing", 100),
    ):
        value = career.get(field)
        if value is not None:
            compact[field] = str(value)[:limit]

    for field, item_limit, text_limit in (
        ("related_streams", 3, 60),
        ("technical_skills", 5, 60),
        ("interests", 3, 60),
    ):
        values = career.get(field)
        if isinstance(values, list):
            compact[field] = [
                str(item)[:text_limit]
                for item in values[:item_limit]
                if item is not None
            ]

    return compact


def select_relevant_careers(
    careers: list[dict[str, Any]],
    interests: list[str],
    skills: list[str],
    education_profile: dict[str, str | None] | None,
    limit: int = MAX_CAREERS_IN_PROMPT,
) -> list[dict[str, Any]]:
    """Select a small, stream-aware subset before sending data to Groq."""

    profile = education_profile or {}
    profile_stream = _normalise(profile.get("stream"))
    preferred_streams = _stream_names(profile.get("stream"))

    profile_context = " ".join(
        _normalise(profile.get(field))
        for field in (
            "education_level",
            "qualification",
            "specialization",
            "study_year",
            "career_goal",
        )
        if profile.get(field)
    )
    context_text = " ".join(
        [_normalise(interests), _normalise(skills), profile_context]
    )
    context_words = set(context_text.split())
    ignored_words = {
        "and", "the", "for", "with", "from", "into", "basic", "good",
        "have", "want", "interested", "interest", "skills", "skill",
        "year", "years", "student", "undergraduate",
    }
    context_words -= ignored_words

    scored: list[tuple[int, int, dict[str, Any]]] = []

    for index, career in enumerate(careers):
        career_streams = _career_streams(career)
        exact_stream_match = bool(
            profile_stream and profile_stream in career_streams
        )
        related_stream_match = bool(preferred_streams & career_streams)

        searchable = " ".join(
            _normalise(career.get(field))
            for field in (
                "title",
                "description",
                "stream",
                "related_streams",
                "interests",
                "technical_skills",
                "soft_skills",
                "tools",
            )
        )
        career_words = set(searchable.split())
        overlap = len(context_words & career_words)

        score = overlap * 3
        if exact_stream_match:
            score += 100
        elif related_stream_match:
            score += 65

        if career.get("title") and any(
            word in _normalise(career["title"]).split()
            for word in context_words
        ):
            score += 8

        scored.append((score, -index, career))

    scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
    selected = [item[2] for item in scored[:limit]]

    return selected or careers[:limit]


def _build_prompt_for_selected_careers(
    catalog: dict[str, Any],
    interests: list[str],
    skills: list[str],
    education_profile: dict[str, str | None] | None,
) -> tuple[str, str, set[str]]:
    """Build prompts and shrink the catalogue if it is still too large."""

    all_careers = catalog["careers"]
    selected_count = min(MAX_CAREERS_IN_PROMPT, len(all_careers))

    while selected_count >= MIN_CAREERS_IN_PROMPT:
        selected = select_relevant_careers(
            careers=all_careers,
            interests=interests,
            skills=skills,
            education_profile=education_profile,
            limit=selected_count,
        )
        compact_catalog = {
            **catalog,
            "careers": [_compact_career(career) for career in selected],
        }

        system_prompt, user_prompt = build_career_prompts(
            interests=interests,
            skills=skills,
            career_catalog=compact_catalog,
            education_profile=education_profile,
        )

        # This keeps a safety margin below the 8K TPM limit. The output budget
        # is also capped below, leaving room for prompt and response tokens.
        if len(system_prompt) + len(user_prompt) <= MAX_PROMPT_CHARACTERS:
            selected_ids = {career["id"] for career in selected}
            return system_prompt, user_prompt, selected_ids

        selected_count -= 2

    raise CareerServiceError(
        "The career recommendation prompt is still too large. "
        "Please shorten the career prompt or catalogue fields."
    )


def validate_recommendations(
    response_text: str,
    valid_career_ids: set[str],
) -> CareerDiscoverResponse:
    """Parse and validate the AI response and career IDs."""

    result = CareerDiscoverResponse.model_validate_json(response_text)

    for recommendation in result.recommendations:
        if recommendation.career_id not in valid_career_ids:
            raise ValueError(f"Unknown career ID: {recommendation.career_id}")

    return result


def discover_careers(
    interests: list[str],
    skills: list[str],
    education_profile: dict[str, str | None] | None = None,
) -> CareerDiscoverResponse:
    """Generate career recommendations using a compact, stream-aware prompt."""

    settings = get_settings()

    if not settings.GROQ_MODEL_FAST:
        raise CareerServiceError("GROQ_MODEL_FAST is not configured.")

    catalog = load_career_catalog()

    system_prompt, user_prompt, prompt_career_ids = (
        _build_prompt_for_selected_careers(
            catalog=catalog,
            interests=interests,
            skills=skills,
            education_profile=education_profile,
        )
    )

    client = get_groq_client()
    last_error: Exception | None = None

    for attempt in range(MAX_OUTPUT_RETRIES + 1):
        current_user_prompt = user_prompt

        if attempt > 0:
            current_user_prompt += (
                "\n\nReturn a compact, complete JSON object now. "
                "Include exactly the required fields, five recommendations "
                "when suitable, and short values in every text field. "
                "Use only career IDs from the supplied catalog."
            )

        try:
            completion = call_with_rate_limit_retry(
                lambda prompt=current_user_prompt: client.chat.completions.create(
                    model=settings.GROQ_MODEL_FAST,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": prompt},
                    ],
                    response_format={"type": "json_object"},
                    temperature=0.2,
                    # Five recommendations with explanations and skill lists
                    # need more than the previous 1,200-token output budget.
                    max_completion_tokens=2400,
                )
            )

            if not completion.choices:
                raise ValueError("Groq returned no completion choices.")

            choice = completion.choices[0]
            response_text = choice.message.content

            if not response_text:
                raise ValueError(
                    f"Groq returned an empty response "
                    f"(finish_reason={choice.finish_reason})."
                )

            if choice.finish_reason == "length":
                raise ValueError(
                    "Groq truncated the career recommendations at its output-token limit."
                )

            return validate_recommendations(
                response_text=response_text,
                valid_career_ids=prompt_career_ids,
            )

        except APIStatusError as exc:
            error_payload: dict[str, Any] = {}
            try:
                parsed_error = exc.response.json()
            except (ValueError, TypeError) as json_error:
                logger.debug("Groq error response was not valid JSON: %s", json_error)
            else:
                if isinstance(parsed_error, dict):
                    error_payload = parsed_error.get("error", {})

            failed_generation = str(
                error_payload.get("failed_generation", "")
            ).lower()
            error_code = error_payload.get("code")

            # Groq may reject strict JSON mode when the completion token budget
            # ends before a valid JSON object exists. Retry this specific case once.
            if (
                error_code == "json_validate_failed"
                and "max completion tokens" in failed_generation
                and attempt < MAX_OUTPUT_RETRIES
            ):
                last_error = exc
                logger.warning(
                    "Career discovery JSON reached the output-token limit; "
                    "retrying once with a compact response instruction."
                )
                continue

            details = exc.response.text[:2000]

            logger.error(
                "Groq career discovery failed. HTTP status: %s | Details: %s",
                exc.status_code,
                details,
            )
            raise CareerServiceError(
                f"Groq API request failed with HTTP {exc.status_code}. "
                "Check the backend logs for details."
            ) from exc

        except (ValidationError, ValueError, TypeError) as exc:
            last_error = exc
            logger.warning(
                "Groq returned invalid career recommendations (attempt %s): %s",
                attempt + 1,
                str(exc)[:1000],
            )
            if attempt < MAX_OUTPUT_RETRIES:
                continue

    raise CareerServiceError(
        "The AI could not create valid career recommendations. Please try again."
    ) from last_error


def _career_search_score(query: str, career: dict[str, Any]) -> int:
    """Score a catalogue career against a user's free-text career search."""

    query_text = _normalise(query)
    title = _normalise(career.get("title"))
    career_id = _normalise(career.get("id"))
    searchable = " ".join(
        _normalise(career.get(field))
        for field in (
            "description",
            "stream",
            "related_streams",
            "interests",
            "technical_skills",
            "soft_skills",
            "tools",
        )
    )

    score = 0
    if query_text == title or query_text == career_id:
        score += 100
    elif query_text in title or title in query_text:
        score += 70

    query_words = set(query_text.split())
    title_words = set(title.split())
    searchable_words = set(searchable.split())
    score += len(query_words & title_words) * 20
    score += len(query_words & searchable_words) * 3
    return score


def _compact_career_for_roadmap(career: dict[str, Any]) -> dict[str, Any]:
    """Keep useful catalogue evidence without sending the entire record to Groq."""

    fields = (
        "id",
        "title",
        "description",
        "stream",
        "related_streams",
        "qualification",
        "licensing",
        "technical_skills",
        "soft_skills",
        "tools",
        "beginner_projects",
        "interests",
    )
    compact: dict[str, Any] = {}
    for field in fields:
        value = career.get(field)
        if value is None:
            continue
        if isinstance(value, list):
            compact[field] = [str(item)[:180] for item in value[:8]]
        else:
            compact[field] = str(value)[:1200]
    return compact


def _parse_roadmap_json(response_text: str) -> dict[str, Any]:
    """Extract the first JSON object from a model response."""

    text = response_text.strip()
    if not text:
        raise ValueError("Groq returned an empty roadmap response.")

    # Accept valid JSON even if the model wraps it in Markdown fences.
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, count=1, flags=re.IGNORECASE)
        text = re.sub(r"\s*```\s*$", "", text, count=1)

    object_start = text.find("{")
    if object_start == -1:
        raise ValueError("The roadmap response did not contain a JSON object.")

    parsed, _ = json.JSONDecoder().raw_decode(text[object_start:])
    if not isinstance(parsed, dict):
        raise TypeError("The roadmap response must be a JSON object.")

    return parsed


def _check_unique_roadmap_ids(
    nodes: list[Any],
    seen_ids: set[str] | None = None,
) -> None:
    """Reject duplicate IDs anywhere in a roadmap tree."""

    if seen_ids is None:
        seen_ids = set()

    for node in nodes:
        if node.id in seen_ids:
            raise ValueError(f"Duplicate roadmap node ID: {node.id}")

        seen_ids.add(node.id)
        _check_unique_roadmap_ids(node.children, seen_ids)

def generate_career_roadmap(
    career_query: str,
    country: str | None = None,
) -> CareerRoadmapResponse:
    """Generate a detailed, career-specific beginner-to-job-ready roadmap."""

    settings = get_settings()
    if not settings.GROQ_MODEL_FAST:
        raise CareerServiceError("GROQ_MODEL_FAST is not configured.")

    query = career_query.strip()
    if len(query) < 2:
        raise CareerServiceError("Please enter a career name to generate a roadmap.")

    catalog = load_career_catalog()
    careers = catalog["careers"]
    ranked_careers = sorted(
        careers,
        key=lambda career: _career_search_score(query, career),
        reverse=True,
    )

    # Use the single best catalogue match. Sending several loosely related
    # careers can cause the model to blend them into a generic roadmap.
    best_match = ranked_careers[0] if ranked_careers else None
    career_context = (
        _compact_career_for_roadmap(best_match) if best_match else {}
    )

    country_context = country.strip() if country and country.strip() else None
    system_prompt = (
        "You are ReadyForHiring's specialist career-roadmap designer. Create a "
        "specific, practical learning path for the exact career requested. The "
        "roadmap must teach concrete knowledge, tools, technologies, methods, "
        "portfolio projects, and job-readiness skills used in that profession. "
        "Never return a generic course list. Use the supplied catalogue record as "
        "the main grounding source, and add widely accepted domain skills when "
        "needed to make the path useful. Do not copy a software-development path "
        "into unrelated careers. A data career should name relevant data tools; "
        "a design career should name relevant design tools and methods; finance, "
        "healthcare, law, marketing, and other careers must each use their own "
        "professional skills and constraints. "
        "Avoid vague root nodes such as 'Education', 'Online Courses', or 'Core "
        "Skills' unless they are genuinely essential; prefer meaningful career "
        "topics such as 'Statistics and data analysis', 'Python with Pandas and "
        "NumPy', 'SQL and databases', 'UX research and prototyping', or similarly "
        "specific topics appropriate to the selected career. "
        "Build a progression from beginner foundations to intermediate practice, "
        "advanced specialization, real-world projects, and job preparation. "
        "Distinguish essential skills from optional specializations. Do not invent "
        "official qualifications, licensing rules, accreditation, exams, or "
        "guaranteed timelines. For regulated careers, explain that local official "
        "requirements must be checked when uncertain. Use simple English and "
        "return only valid JSON."
    )
    user_prompt = (
        f"Exact career requested: {query}\n"
        f"Country or education system: {country_context or 'Not specified'}\n"
        "Best matching career catalogue record (use this to identify the actual "
        "profession, its skills, tools, and projects):\n"
        f"{json.dumps(career_context, ensure_ascii=False)}\n\n"
        "Create a roadmap for this career, not a general education roadmap. "
        "Include 5 to 7 meaningful root branches, with a maximum of 2 children "
        "per node and no more than 2 child levels. Aim for roughly 18 to 24 total "
        "nodes when the career warrants it. "
        "The branches should cover the relevant items from this sequence: "
        "(1) foundations specific to this profession, (2) its core technical or "
        "practical skills, naming actual tools/frameworks/techniques, (3) data, "
        "domain, regulatory, or specialist knowledge where relevant, (4) hands-on "
        "projects or supervised practice, (5) advanced specialization, and "
        "(6) portfolio, experience, certifications or job preparation where "
        "appropriate. Do not force a branch that does not apply. "
        "For each node, give an actionable title and one short sentence explaining "
        "what to learn or produce. Include concrete examples, not labels like "
        "'learn tools' or 'take online courses'. Projects must be specific to the "
        "career. Do not claim that a short course alone qualifies someone for a "
        "regulated profession. If country is unspecified, do not assume a local "
        "exam or licensing system.\n\n"
        "Return one JSON object with exactly these top-level fields:\n"
        "- career_title: string\n"
        "- country: string or null\n"
        "- overview: string\n"
        "- estimated_duration: string or null\n"
        "- important_notes: array of short strings\n"
        "- roadmap: array of root nodes\n\n"
        "Each node must contain exactly these required fields (children may be "
        "empty): id (unique short string), title (string), description (string), "
        "category (one of education, skill, course, exam, project, experience, "
        "specialization, career_step), level (one of beginner, intermediate, "
        "advanced, expert), and children (array of nodes with the same structure). "
        "Keep descriptions under 22 words. Keep all node IDs unique. Return "
        "complete valid JSON only, with no Markdown or commentary."
    )

    client = get_groq_client()
    last_error: Exception | None = None

    for attempt in range(MAX_OUTPUT_RETRIES + 1):
        current_prompt = user_prompt
        if attempt > 0:
            current_prompt += (
                "\n\nRetry with a shorter but still career-specific complete "
                "JSON response. Keep 5 root branches, concrete named skills/tools, "
                "at least one career-specific project branch, and valid unique IDs."
            )

        try:
            completion = call_with_rate_limit_retry(
                lambda prompt=current_prompt: client.chat.completions.create(
                    model=settings.GROQ_MODEL_FAST,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": prompt},
                    ],
                    temperature=0.2,
                    max_completion_tokens=4000,
                )
            )

            if not completion.choices:
                raise ValueError("Groq returned no completion choices.")

            choice = completion.choices[0]
            response_text = choice.message.content
            if not response_text:
                raise ValueError(
                    f"Groq returned an empty roadmap response "
                    f"(finish_reason={choice.finish_reason})."
                )
            if choice.finish_reason == "length":
                raise ValueError(
                    "Groq truncated the roadmap response at its output-token limit."
                )

            roadmap_payload = _parse_roadmap_json(response_text)
            result = CareerRoadmapResponse.model_validate(roadmap_payload)

            if country_context and not result.country:
                result.country = country_context

            _check_unique_roadmap_ids(result.roadmap)
            return result

        except (ValidationError, ValueError, TypeError) as exc:
            last_error = exc
            logger.warning(
                "Groq returned an invalid career roadmap (attempt %s): %s",
                attempt + 1,
                str(exc)[:1000],
            )
            continue

        except APIStatusError as exc:
            details = exc.response.text[:2000]

            logger.error(
                "Groq career roadmap failed. HTTP status: %s | Details: %s",
                exc.status_code,
                details,
            )
            raise CareerServiceError(
                f"Groq API request failed with HTTP {exc.status_code}. "
                "Check the backend logs for details."
            ) from exc

    raise CareerServiceError(
        "The AI could not create a valid career roadmap. Please try again."
    ) from last_error
