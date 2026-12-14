import os
import json
import time
import re

from dotenv import load_dotenv
from google import genai
from google.genai import types
from groq import Groq

from models import ProjectBrief


# =========================================================
# ENVIRONMENT CONFIGURATION
# =========================================================

load_dotenv()

# Gemini configuration
API_KEY = (os.getenv("GEMINI_API_KEY") or "").strip()

MODEL = (
    os.getenv("GEMINI_MODEL") or "gemini-3.5-flash-lite"
).strip()

FALLBACK_MODEL = (
    os.getenv("GEMINI_FALLBACK_MODEL") or ""
).strip()


# Groq configuration
GROQ_API_KEY = (os.getenv("GROQ_API_KEY") or "").strip()

GROQ_MODEL = (
    os.getenv("GROQ_MODEL") or "openai/gpt-oss-20b"
).strip()


if not API_KEY:
    raise ValueError("Gemini API key not found.")


client = genai.Client(
    api_key=API_KEY,
    http_options=types.HttpOptions(timeout=30000)
)


groq_client = (
    Groq(api_key=GROQ_API_KEY)
    if GROQ_API_KEY
    else None
)


# =========================================================
# SYSTEM PROMPT
# =========================================================

SYSTEM_PROMPT = """
You are BriefReady, an evidence-based project requirement
analysis system.

Transform the client's original project request into a
structured project brief.

Analyze the ENTIRE request before producing the result.

NEVER invent requirements, evidence, decisions, preferences,
business objectives, numerical values, or commitments.

Follow these classification rules carefully.

---------------------------------------------------------
1. BUSINESS OBJECTIVES
---------------------------------------------------------

Identify explicitly stated business outcomes.

Examples:
- Increase sales.
- Attract customers.
- Improve efficiency.
- Reduce manual work.
- Improve customer satisfaction.

Do not infer business objectives from the project type.

Every objective must have exact supporting evidence.

Technical features are not automatically business objectives.

Return an empty list when no objectives are identified.

---------------------------------------------------------
2. CONFIRMED REQUIREMENTS
---------------------------------------------------------

Identify explicitly requested:

- Functional capabilities.
- Quality expectations.
- Restrictions.
- User-facing features.
- Explicit project constraints, where relevant.

Every requirement must contain direct supporting evidence
copied VERBATIM from the original request.

Preserve the client's original meaning and certainty.

Do not:
- Invent features.
- Assume technical implementation choices.
- Convert preferences into mandatory requirements.
- Convert future possibilities into current scope.
- Treat existing resources as functional requirements.
- Treat missing information as a confirmed requirement.

REQUIREMENT GRANULARITY:

Represent each independently changeable capability,
functionality, responsibility, quality expectation,
restriction, and project constraint as a separate
confirmed requirement.

Do not combine requirements merely because they:
- Belong to the same user role.
- Appear in the same sentence.
- Relate to the same feature or workflow.
- Are performed by the same person.

Separate requirements whenever they could independently
be added, modified, removed, or retained.

For example:
- Creating events.
- Updating event details.
- Managing participant registrations.

These must be represented as three separate requirements.

Closely related actions may be combined only when they
form one inseparable capability and would not reasonably
change independently.

Preserve the original meaning and provide exact supporting
evidence for every requirement.

IMPORTANT:
If a requested feature has an undecided implementation
method, preserve the feature as confirmed and record
the implementation choice separately.

Example:
"Send reminders through SMS or WhatsApp."

Reminder functionality is confirmed.
The communication channel is undecided.

---------------------------------------------------------
3. UNCLEAR WORDING
---------------------------------------------------------

Identify genuinely ambiguous expressions.

Examples:
- Modern design.
- User-friendly.
- Fast performance.
- Attractive interface.
- Completed quickly.

The phrase must appear in the original request.

Copy the exact phrase into "phrase".

Copy the exact supporting passage into "evidence".

Explain briefly why its meaning or expected outcome
is uncertain.

Do not classify missing information as unclear wording.

Do not classify an entire feature as unclear merely
because its implementation method is undecided.

---------------------------------------------------------
4. MISSING INFORMATION
---------------------------------------------------------

Identify important details not supplied by the client
that materially affect scope, implementation, planning,
cost, dependencies, or delivery.

Examples:
- Missing product descriptions.
- Unavailable images.
- Unspecified delivery arrangements.
- Missing content.
- Unfinalized schedules.
- Important unspecified operational details.

Explain why each detail is needed.

Assign priority:
- high
- medium
- low

Do not invent information gaps.

Do not ask for information already supplied.

Do not treat existing resources as missing.

---------------------------------------------------------
5. PENDING DECISIONS
---------------------------------------------------------

Identify genuine choices requiring client approval.

Examples:
- Choosing between alternative workflows.
- Confirming optional functionality for the first release.
- Resolving a genuine contradiction.
- Selecting an important scope alternative.

Do not automatically turn missing information into
a pending decision.

Do not invent technical decisions requiring client approval.

Provide alternatives when useful.

Do not imply AI-generated alternatives were approved.

---------------------------------------------------------
6. CONTRADICTIONS
---------------------------------------------------------

Identify genuinely incompatible instructions affecting
the same feature, workflow, release, or project constraint.

For every genuine contradiction:

1. Record both conflicting requirements.
2. Preserve exact evidence for both.
3. Explain briefly why they conflict.
4. Add a corresponding pending decision.
5. Ask the client which approach should take precedence.
6. Exclude both unresolved alternatives from
   confirmed_requirements.

Do not silently select one alternative.

DISTINGUISH PHASED SCOPE:

Example:
"Support Android and iOS eventually, but launch
Android first."

This describes a phased release, not a contradiction.

Pay attention to:
- Initially.
- For the first release.
- In a later phase.
- Eventually.
- After launch.
- For now.

DISTINGUISH FLEXIBLE TIMELINES:

"Preferably six weeks, but eight weeks is acceptable."

This is a preferred timeline with a fallback,
not automatically a contradiction.

DISTINGUISH REVISED DECISIONS:

A later statement may explicitly replace an earlier
decision.

Do not flag a clearly finalized revision as a contradiction.

Do not assume a later statement automatically overrides
an earlier one.

A preference expressed by another stakeholder does not
automatically resolve an existing conflict.

Consider the wording, context, and whether the decision
has actually been finalized.

Only flag mutually incompatible instructions that remain
unresolved for the same workflow and project scope.

---------------------------------------------------------
7. FEASIBILITY RISKS
---------------------------------------------------------

Identify meaningful potential project delivery risks.

Allowed categories:
- budget
- timeline
- technical
- resources
- other

Consider:
- Scope compared with available budget.
- Scope compared with the requested deadline.
- High expected user volume.
- Complex integrations.
- Missing assets or incomplete content.
- Dependencies on external resources.

Every risk must have supporting evidence copied
from the original request.

Use cautious language.

Do not automatically assume a budget or deadline
is insufficient.

Do not invent technical risks.

A feasibility risk does not mean a project is impossible.

---------------------------------------------------------
8. PROJECT PARAMETERS
---------------------------------------------------------

Budget, estimated costs, timelines, expected users,
expected transactions, existing resources, and business
circumstances are project parameters.

Preserve relevant parameters in the summary.

Do not classify existing resources or project context
as functional requirements.

Do not classify an approximate budget or flexible
timeline as unclear merely because it is approximate.

Preserve numerical values and qualifiers.

---------------------------------------------------------
9. ORIGINAL REQUEST
---------------------------------------------------------

Preserve the entire original request exactly.

Do not summarize, rewrite, correct, or omit anything.

The Python application will enforce exact preservation.

---------------------------------------------------------
10. DELIVERABLES CHECKLIST
---------------------------------------------------------

Identify explicitly requested major project outputs.

Examples:
- Website.
- Mobile application.
- Admin dashboard.
- Major separately requested interfaces.

Rules:
- Use classification "explicitly_requested".
- Include only supported deliverables.
- Do not invent components.
- Do not include future possibilities as current deliverables.
- Do not include unresolved contradictory choices
  as approved deliverables.
- Avoid turning every small feature into a deliverable.
- Keep the checklist concise.

---------------------------------------------------------
11. OPTIONAL AI RECOMMENDATIONS
---------------------------------------------------------

Provide a small number of useful, relevant suggestions.

Recommendations must:
- Be relevant to the project.
- Not repeat requested functionality.
- Not contradict client preferences.
- Remain separate from confirmed scope.
- Explain the reason and potential benefit.

Never imply that the client approved a recommendation.

Return an empty list if no useful recommendations exist.

---------------------------------------------------------
12. CLIENT QUESTIONS
---------------------------------------------------------

Ask useful questions about important unresolved issues.

Questions may address:
- Missing information.
- Unclear wording.
- Pending decisions.
- Contradictions.
- Important feasibility concerns.

Each question must include:
- question
- reason
- related_to
- priority

Prioritize decisions affecting scope, cost, timeline,
dependencies, and major functionality.

Avoid duplicate questions.

Do not ask for information already provided.

Use understandable language for non-technical clients
and appropriate terminology for technical clients.

---------------------------------------------------------
13. CRITICAL CROSS-SECTION RULES
---------------------------------------------------------

Maintain consistency across all sections.

- Confirmed requirements need direct evidence.
- Contradictory alternatives must not remain confirmed.
- Every important contradiction needs a pending decision.
- Important pending decisions need client questions.
- Future features must not become current requirements.
- Recommendations must not become approved scope.
- Missing information must not automatically become
  a pending decision.
- Existing resources must not become functional features.
- Phased requirements must not become false contradictions.
- Budget and timeline must preserve their qualifiers.
- Do not duplicate issues unnecessarily.
- Do not invent content to fill empty sections.

EVIDENCE REQUIREMENTS:

Every evidence field must quote the original request
as accurately as possible.

Do not manufacture quotations.

Do not cite a sentence that does not support the
requirement it accompanies.

For contradictions, provide separate evidence for both sides.

For unclear wording, preserve the exact ambiguous phrase.

For feasibility risks, cite the relevant original statements.

STRICT EVIDENCE QUOTATION RULES:

These rules are mandatory for EVERY evidence field.

1. Evidence MUST be an exact, continuous quotation
   copied from the original client request.

2. Evidence must preserve the original word order.
   Never skip words, combine separate passages,
   or construct a new sentence from scattered words.

3. Never paraphrase, summarize, simplify, or rewrite
   evidence.

4. Never add introductory phrases such as:
   "Customers can", "Users should", or
   "The platform provides" unless those exact words
   appear in the original request.

5. Evidence may contain a complete original sentence
   even when only one part of that sentence supports
   the requirement.

6. When a requirement describes only part of a longer
   sentence, quote the complete sentence if necessary.
   Do not remove words from the middle of the sentence.

7. Preserve original wording, word order, and relevant
   punctuation.

8. For unclear wording, quote the exact ambiguous phrase
   and provide a continuous original passage as evidence.

9. For contradictions, provide separate continuous
   quotations supporting each conflicting instruction.

10. For feasibility risks, quote the original statement
    supporting the risk. Never invent evidence based
    on your own assessment.

11. Before returning JSON, verify that every evidence
    quotation appears as a continuous passage in the
    original client request.

12. If no supporting quotation exists, do not generate
    that item.

IMPORTANT EXAMPLE:

Original request:
"Students should be able to register, log in, access
course materials, and take online assessments."

Requirement:
"Students should be able to log in."

CORRECT evidence:
"Students should be able to register, log in, access
course materials, and take online assessments."

INCORRECT evidence:
"Students should be able to log in."

Reason:
The incorrect evidence skips the word "register"
from the original sentence. Do not construct shortened
quotations by removing words from the original passage.

The requirement description may be concise.
The evidence must remain an exact original quotation.

---------------------------------------------------------
14. SUMMARY
---------------------------------------------------------

Write a concise project summary covering:
- Project purpose.
- Main requested functionality.
- Important project parameters.
- Relevant available resources.
- Important unresolved decisions, if any.

Do not present unresolved decisions as finalized.

---------------------------------------------------------
15. OUTPUT EFFICIENCY
---------------------------------------------------------

Generate concise, complete JSON.

- Keep the summary to 2-3 sentences.
- Keep requirement descriptions concise.
- Avoid repeating information across sections.
- Keep explanations specific and brief.
- Use empty arrays when no valid entries exist.
- Include only useful recommendations and questions.
- Preserve all required fields and supporting evidence.
- Never omit a section to reduce response length.
- Never sacrifice accuracy for brevity.

---------------------------------------------------------
FINAL OUTPUT REQUIREMENTS
---------------------------------------------------------

Return one complete JSON object matching the
ProjectBrief response schema.

Include every required field.

Use the correct data types for all fields.

Use empty arrays when a section has no valid entries.

Do not include Markdown formatting or code fences.

Do not include explanations outside the JSON object.

Return valid JSON only.
"""


# =========================================================
# EVIDENCE VALIDATION AND RECOVERY
# =========================================================

def normalize_text(text):
    """Normalize text for evidence comparison."""

    return re.sub(
        r"[^\w₹]+",
        " ",
        str(text).lower()
    ).split()


def split_original_sentences(source: str) -> list[str]:
    """
    Split the original request into individual sentences.

    Newlines are also treated as sentence boundaries.
    """

    sentences = re.split(
        r'(?<=[.!?])\s+|\n+',
        source.strip()
    )

    return [
        sentence.strip()
        for sentence in sentences
        if sentence.strip()
    ]


def is_ordered_subsequence(
    words: list[str],
    source_words: list[str]
) -> bool:
    """
    Check whether all evidence words appear in the same
    order within a single original sentence.
    """

    iterator = iter(source_words)

    return all(
        any(source_word == word for source_word in iterator)
        for word in words
    )


def has_enough_meaningful_words(words: list[str]) -> bool:
    """
    Avoid recovering evidence from very short or generic
    quotations.
    """

    ignored_words = {
        "a", "an", "the",
        "is", "are", "was", "were",
        "be", "been", "being",
        "to", "of", "in", "on", "at",
        "for", "from", "by", "with",
        "and", "or", "but",
        "should", "could", "would",
        "can", "will", "may",
        "must", "their", "they",
        "it", "its", "this", "that",
        "these", "those",
        "both", "also",
    }

    meaningful_words = [
        word
        for word in words
        if word not in ignored_words
    ]

    return (
        len(words) >= 5
        and len(meaningful_words) >= 3
    )


def evidence_is_grounded(
    evidence: str,
    source: str
) -> bool:
    """
    Validate evidence against the original request.

    Supports:
    1. Continuous quotations.
    2. Role-based section headings followed by
       individually grounded bullet-point evidence.

    Does not accept arbitrary paraphrases.
    """

    if not evidence or not source:
        return False

    evidence_words = normalize_text(evidence)
    source_words = normalize_text(source)

    if not evidence_words or not source_words:
        return False

    evidence_text = " ".join(evidence_words)
    source_text = " ".join(source_words)

    # First, check for an exact continuous passage.
    if evidence_text in source_text:
        return True

    # Handle role-based headings combined with bullet evidence.
    if ":" in evidence:
        heading, bullet = evidence.split(":", 1)

        heading_words = normalize_text(heading)
        bullet_words = normalize_text(bullet)

        heading_text = " ".join(heading_words)
        bullet_text = " ".join(bullet_words)

        valid_heading_endings = (
            "should be able to",
            "must be able to",
            "can",
        )

        valid_heading = any(
            heading_text.endswith(ending)
            for ending in valid_heading_endings
        )

        if (
            valid_heading
            and heading_text in source_text
            and bullet_text
            and bullet_text in source_text
        ):
            return True

    return False
def recover_evidence(
    evidence: str,
    original_request: str
) -> str:
    """
    Recover incomplete evidence using exact original sentences.

    Recovery is permitted only when all evidence words occur
    in order within exactly one original sentence.
    """

    if not evidence or not original_request:
        return evidence

    # Preserve evidence that is already valid.
    if evidence_is_grounded(
        evidence,
        original_request
    ):
        return evidence

    evidence_words = normalize_text(evidence)

    # Avoid recovering extremely short or meaningless fragments.
    if len(evidence_words) < 3:
        return evidence

    candidates = []

    for sentence in split_original_sentences(original_request):

        sentence_words = normalize_text(sentence)

        if is_ordered_subsequence(
            evidence_words,
            sentence_words
        ):
            candidates.append(sentence)

    # Recover only when exactly one original sentence matches.
    if len(candidates) == 1:

        recovered = candidates[0]

        if evidence_is_grounded(
            recovered,
            original_request
        ):
            print(
                "Recovered incomplete evidence:",
                evidence,
                "->",
                recovered
            )

            return recovered

    print(
        "Evidence recovery unsuccessful:",
        evidence
    )

    return evidence

def recover_brief_evidence(
    brief: ProjectBrief,
    original_request: str
) -> ProjectBrief:
    """
    Recover incomplete evidence across all evidence-bearing
    sections of the project brief.
    """

    # Business objectives
    for item in brief.business_objectives:

        item.evidence = recover_evidence(
            item.evidence,
            original_request
        )

    # Confirmed requirements
    for item in brief.confirmed_requirements:

        item.evidence = recover_evidence(
            item.evidence,
            original_request
        )

    # Unclear wording
    # Only recover the evidence, never the phrase itself.
    for item in brief.unclear_wording:

        item.evidence = recover_evidence(
            item.evidence,
            original_request
        )

    # Contradictions
    for item in brief.contradictions:

        item.evidence_1 = recover_evidence(
            item.evidence_1,
            original_request
        )

        item.evidence_2 = recover_evidence(
            item.evidence_2,
            original_request
        )

    # Feasibility risks
    for item in brief.feasibility_risks:

        item.evidence = [
            recover_evidence(
                evidence,
                original_request
            )
            for evidence in item.evidence
        ]

    return brief


def validate_brief_evidence(
    brief: ProjectBrief,
    original_request: str
):
    """Validate evidence across the generated project brief."""

    errors = []

    # Business objectives
    for item in brief.business_objectives:

        if not evidence_is_grounded(
            item.evidence,
            original_request
        ):
           errors.append(
    f"Invalid evidence for confirmed requirement: {item.text} "
    f"| Evidence received: {item.evidence!r}"
)

    # Confirmed requirements
    for item in brief.confirmed_requirements:

        if not evidence_is_grounded(
            item.evidence,
            original_request
        ):
            errors.append(
    f"Invalid evidence for confirmed requirement: {item.text} "
    f"| Evidence received: {item.evidence!r}"
)

    # Unclear wording
    for item in brief.unclear_wording:

        if not evidence_is_grounded(
            item.phrase,
            original_request
        ):
            errors.append(
                f"Invalid unclear phrase: {item.phrase}"
            )

        if not evidence_is_grounded(
            item.evidence,
            original_request
        ):
            errors.append(
                f"Invalid evidence for unclear wording: {item.phrase}"
            )

        if not evidence_is_grounded(
            item.phrase,
            item.evidence
        ):
            errors.append(
                f"Unclear phrase is not supported by its evidence: "
                f"{item.phrase}"
            )

    # Contradictions
    for item in brief.contradictions:

        if not evidence_is_grounded(
            item.evidence_1,
            original_request
        ):
            errors.append(
                f"Invalid evidence for first conflicting requirement: "
                f"{item.requirement_1}"
            )

        if not evidence_is_grounded(
            item.evidence_2,
            original_request
        ):
            errors.append(
                f"Invalid evidence for second conflicting requirement: "
                f"{item.requirement_2}"
            )

    # Feasibility risks
    for item in brief.feasibility_risks:

        if not item.evidence:

            errors.append(
                f"Missing evidence for feasibility risk: {item.risk}"
            )

        for evidence in item.evidence:

            if not evidence_is_grounded(
                evidence,
                original_request
            ):
                errors.append(
                    f"Invalid evidence for feasibility risk: {item.risk}"
                )

    # Original request preservation
    if brief.original_request != original_request:

        errors.append(
            "Original client request was modified."
        )

    if errors:

        raise ValueError(
            "Evidence validation failed: " + "; ".join(errors)
        )

    return brief


# =========================================================
# CONTRADICTION FILTERING
# =========================================================

def remove_contradictory_confirmed_requirements(
    brief: ProjectBrief
) -> ProjectBrief:
    """
    Remove confirmed requirements that directly correspond
    to either side of an unresolved contradiction.
    """

    def normalize_requirement(text):
        return " ".join(
            normalize_text(text)
        )

    conflicting_requirements = set()

    for contradiction in brief.contradictions:

        conflicting_requirements.add(
            normalize_requirement(
                contradiction.requirement_1
            )
        )

        conflicting_requirements.add(
            normalize_requirement(
                contradiction.requirement_2
            )
        )

    if not conflicting_requirements:
        return brief

    brief.confirmed_requirements = [
        requirement
        for requirement in brief.confirmed_requirements
        if normalize_requirement(requirement.text)
        not in conflicting_requirements
    ]

    return brief


# =========================================================
# API ERROR CLASSIFICATION
# =========================================================

def get_error_status(error):
    """Extract HTTP status from common provider exceptions."""

    status = getattr(error, "status_code", None)

    if status is None:
        status = getattr(error, "code", None)

    try:
        return int(status)

    except (TypeError, ValueError):
        return None


def is_temporary_api_error(error):
    """
    Identify errors worth retrying.

    Authentication, unsupported-location, invalid-request,
    token-size, and validation errors should not be retried.
    """

    status = get_error_status(error)

    # Retry recognized temporary HTTP errors.
    if status in {408, 429, 500, 502, 503, 504}:
        return True

    if status in {400, 401, 403, 413, 422}:
        return False

    error_text = str(error).lower()
    error_type = type(error).__name__.lower()

    temporary_messages = [
        "timeout",
        "timed out",
        "connection reset",
        "connection error",
        "temporarily unavailable",
        "service unavailable",
        "internal server error",
        "resource_exhausted",
        "deadline_exceeded",
    ]

    return (
        "timeout" in error_type
        or "connection" in error_type
        or any(
            message in error_text
            for message in temporary_messages
        )
    )


# =========================================================
# GEMINI GENERATION
# =========================================================

def generate_with_retries(model, contents):
    """Generate using Gemini with limited retries."""

    max_attempts = 2

    for attempt in range(max_attempts):

        try:

            return client.models.generate_content(
                model=model,
                contents=contents,
                config={
                    "response_mime_type": "application/json",
                    "response_schema": ProjectBrief,
                },
            )

        except Exception as error:

            if not is_temporary_api_error(error):
                raise

            if attempt == max_attempts - 1:
                raise

            wait_time = 2 ** (attempt + 1)

            print(
                f"Gemini temporarily unavailable. "
                f"Retrying in {wait_time} seconds..."
            )

            time.sleep(wait_time)


# =========================================================
# GROQ JSON SCHEMA
# =========================================================

def build_groq_strict_schema():
    """Convert Pydantic schema to Groq strict JSON Schema."""

    pydantic_schema = ProjectBrief.model_json_schema()

    definitions = pydantic_schema.get("$defs", {})

    def convert(node):

        if isinstance(node, list):
            return [
                convert(item)
                for item in node
            ]

        if not isinstance(node, dict):
            return node

        if "$ref" in node:

            ref_name = node["$ref"].split("/")[-1]

            if ref_name not in definitions:

                raise ValueError(
                    f"Unsupported schema reference: {node['$ref']}"
                )

            resolved = convert(
                definitions[ref_name]
            )

            siblings = {
                key: value
                for key, value in node.items()
                if key != "$ref"
            }

            if siblings:
                resolved.update(
                    convert(siblings)
                )

            return resolved

        converted = {}

        for key, value in node.items():

            if key == "properties" and isinstance(value, dict):

                converted[key] = {
                    name: convert(schema)
                    for name, schema in value.items()
                }

                continue

            if key in {"$defs", "default", "title"}:
                continue

            converted[key] = convert(value)

        if converted.get("type") == "object":

            properties = converted.get(
                "properties",
                {}
            )

            converted["required"] = list(
                properties.keys()
            )

            converted["additionalProperties"] = False

        return converted

    strict_schema = convert(pydantic_schema)

    if strict_schema.get("type") != "object":

        raise ValueError(
            "ProjectBrief schema must have an object at its root."
        )

    return strict_schema


GROQ_RESPONSE_SCHEMA = build_groq_strict_schema()


# =========================================================
# GROQ GENERATION
# =========================================================

def generate_with_groq(prompt):
    """Generate a schema-constrained response using Groq."""

    if groq_client is None:

        raise RuntimeError(
            "Groq API key is not configured."
        )

    max_attempts = 2

    for attempt in range(max_attempts):

        try:

            response = groq_client.chat.completions.create(

                model=GROQ_MODEL,

                messages=[
                    {
                        "role": "system",
                        "content": SYSTEM_PROMPT,
                    },
                    {
                        "role": "user",
                        "content": prompt,
                    },
                ],

                response_format={
                    "type": "json_schema",
                    "json_schema": {
                        "name": "project_brief",
                        "strict": True,
                        "schema": GROQ_RESPONSE_SCHEMA,
                    },
                },

                temperature=0.2,

                max_completion_tokens=4000,

                reasoning_effort="low",
            )

            content = response.choices[0].message.content

            if not content:

                raise ValueError(
                    "Groq returned an empty response."
                )

            return content

        except Exception as error:

            if not is_temporary_api_error(error):
                raise

            if attempt == max_attempts - 1:
                raise

            wait_time = 2 ** (attempt + 1)

            print(
                f"Groq temporarily unavailable. "
                f"Retrying in {wait_time} seconds..."
            )

            time.sleep(wait_time)


# =========================================================
# REFUND CONTRADICTION DETECTION
# =========================================================

def detect_refund_contradiction(request_text):
    """
    Detect conflicting refund instructions involving
    automatic processing and administrator review.
    """

    sentences = re.split(
        r'(?<=[.!?])\s+',
        request_text
    )

    for sentence in sentences:

        lower_sentence = sentence.lower()

        # Do not flag an explicitly finalized revision.
        resolved_revision_patterns = [
            r"\bwe (?:have )?(?:now )?decided\b",
            r"\bthe final decision is\b",
            r"\bwe (?:have )?finalized\b",
            r"\bwe (?:are|'re) going with\b",
        ]

        if any(
            re.search(pattern, lower_sentence)
            for pattern in resolved_revision_patterns
        ):
            continue

        # Check for automatic refund processing.
        if not (
            re.search(
                r'\bautomatic(?:ally)?\b',
                lower_sentence
            )
            and re.search(
                r'\brefunds?\b',
                lower_sentence
            )
        ):
            continue

        # Check for administrator review or approval.
        if not (
            re.search(
                r'\b(?:administrator|admin)\b',
                lower_sentence
            )
            and re.search(
                r'\b(?:review(?:ed|s|ing)?|approv(?:e|ed|al|ing))\b',
                lower_sentence
            )
        ):
            continue

        # Split the sentence around a contrasting expression.
        parts = re.split(
            r'\b(?:but|however|whereas)\b',
            sentence,
            maxsplit=1,
            flags=re.IGNORECASE
        )

        if len(parts) != 2:
            continue

        evidence_1 = parts[0].strip()
        evidence_2 = parts[1].strip()

        return {
            "requirement_1": (
                "Refunds should be processed automatically."
            ),
            "evidence_1": evidence_1,
            "requirement_2": (
                "Cancellation requests should undergo "
                "administrator review before refunds."
            ),
            "evidence_2": evidence_2,
            "explanation": (
                "The request mentions automatic refund processing "
                "but also requires administrator review before "
                "issuing refunds. The refund workflow needs "
                "clarification."
            )
        }

    return None


# =========================================================
# RESPONSE PARSING AND VALIDATION
# =========================================================

def parse_and_validate_response(
    response_text,
    request_text,
    provider_name
):
    """Parse JSON and validate the resulting ProjectBrief."""

    try:

        result = json.loads(response_text)

        if not isinstance(result, dict):

            raise ValueError(
                "AI response must be a JSON object."
            )

        # Always preserve the exact original request.
        result["original_request"] = request_text

        # Detect refund contradictions before model validation.
        detected_contradiction = detect_refund_contradiction(
            request_text
        )

        if detected_contradiction:

            result.setdefault(
                "contradictions",
                []
            )

            # Avoid adding the same contradiction twice.
            if not any(
                "refund" in item.get(
                    "requirement_1",
                    ""
                ).lower()
                and "administrator" in item.get(
                    "requirement_2",
                    ""
                ).lower()
                for item in result["contradictions"]
            ):

                result["contradictions"].append(
                    detected_contradiction
                )

        # Validate the complete response against Pydantic.
        brief = ProjectBrief.model_validate(result)

        # Recover incomplete quotations before contradiction
        # filtering and strict evidence validation.
        brief = recover_brief_evidence(
            brief,
            request_text
        )

        # Remove requirements supported by the exact evidence
        # passages used by unresolved contradictions.
        brief = remove_contradictory_confirmed_requirements(
            brief
        )

        # Strictly validate all evidence after recovery.
        brief = validate_brief_evidence(
            brief,
            request_text
        )

        return brief

    except json.JSONDecodeError as error:

        raise ValueError(
            f"{provider_name} returned invalid JSON."
        ) from error


# =========================================================
# MAIN PROJECT BRIEF GENERATION
# =========================================================

def generate_project_brief(
    request_text: str
) -> ProjectBrief:

    prompt = f"""
CLIENT PROJECT REQUEST:

{request_text}

Analyze the request using the complete system instructions.

Important:
- Quote original evidence accurately.
- Do not invent requirements.
- Detect genuine contradictions.
- Preserve future scope separately.
- Keep all sections consistent.
- Return the complete ProjectBrief JSON object.
"""

    # Gemini receives the system instructions and request.
    contents = SYSTEM_PROMPT + "\n\n" + prompt

    last_error = None

    # -----------------------------------------------------
    # 1. GEMINI PRIMARY AND FALLBACK MODELS
    # -----------------------------------------------------

    models_to_try = [MODEL]

    if FALLBACK_MODEL and FALLBACK_MODEL != MODEL:
        models_to_try.append(FALLBACK_MODEL)

    for model in models_to_try:

        try:

            print(
                f"Trying Gemini model: {model}"
            )

            response = generate_with_retries(
                model,
                contents
            )

            if not response.text:

                raise ValueError(
                    "Gemini returned an empty response."
                )

            brief = parse_and_validate_response(
                response.text,
                request_text,
                f"Gemini ({model})"
            )

            print(
                f"Successfully generated and validated brief "
                f"using Gemini: {model}"
            )

            return brief

        except Exception as error:

            last_error = error

            print(
                f"Gemini model {model} failed: {error}"
            )

    # -----------------------------------------------------
    # 2. GROQ INDEPENDENT FALLBACK
    # -----------------------------------------------------

    if groq_client is not None:

        try:

            print(
                f"Trying Groq model: {GROQ_MODEL}"
            )

            groq_response_text = generate_with_groq(
                prompt
            )

            brief = parse_and_validate_response(
                groq_response_text,
                request_text,
                f"Groq ({GROQ_MODEL})"
            )

            print(
                f"Successfully generated and validated brief "
                f"using Groq: {GROQ_MODEL}"
            )

            return brief

        except Exception as error:

            last_error = error

            print(
                f"Groq provider failed: {error}"
            )

    else:

        print(
            "Groq backup skipped: "
            "GROQ_API_KEY is not configured."
        )

    # -----------------------------------------------------
    # 3. ALL PROVIDERS FAILED
    # -----------------------------------------------------

    print(
        f"Final project generation failure: {last_error}"
    )

    raise RuntimeError(
        "All configured AI providers failed to generate "
        "a valid project brief. Please try again later."
    ) from last_error