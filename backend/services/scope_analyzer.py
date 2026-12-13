import json
import logging
import time

from models import (
    ScopeChangeRequest,
    ScopeChangeAnalysis,
)

from services.brief_generator import (
    client,
    groq_client,
    MODEL,
    FALLBACK_MODEL,
    GROQ_MODEL,
    evidence_is_grounded,
    is_temporary_api_error,
)


logger = logging.getLogger(__name__)

MAX_ATTEMPTS = 2
def make_groq_schema_strict(schema):
    """
    Make every object in a JSON schema compatible
    with Groq strict structured output.
    """

    if isinstance(schema, dict):

        if schema.get("type") == "object" or "properties" in schema:
            schema["additionalProperties"] = False

            properties = schema.get("properties", {})
            schema["required"] = list(properties.keys())

        for value in schema.values():
            make_groq_schema_strict(value)

    elif isinstance(schema, list):

        for item in schema:
            make_groq_schema_strict(item)

    return schema

# =========================================================
# SCOPE CHANGE SYSTEM PROMPT
# =========================================================

SCOPE_CHANGE_SYSTEM_PROMPT = """
You are BriefReady, an evidence-based project scope
change analysis system.

Compare the original project request and original
structured brief against the updated client request.

Classify requirements into exactly four categories:

1. ADDED
   New requirements explicitly introduced in the
   updated request.

2. MODIFIED
   Existing requirements whose meaning, functionality,
   constraints or expectations have changed.

3. EXPLICITLY REMOVED
   Requirements explicitly withdrawn, cancelled,
   discontinued or rejected by the client.

4. UNCHANGED
   Requirements that remain semantically equivalent.

IMPORTANT RULES:

- Do not invent requirements.
- Do not treat paraphrasing as a scope change.
- NEVER classify an omitted requirement as removed.
- Removal requires an explicit statement of withdrawal.
- Preserve the meaning of the client's statements.
- Every classification must include supporting evidence.
- Evidence must be copied exactly from its source.
- Never fabricate quotations.
- Do not invent budget or timeline estimates.

EXPLICIT REMOVAL RULES:

A requirement is EXPLICITLY REMOVED only when the
updated request clearly communicates that the specific
functionality is no longer wanted, required, supported,
included or intended.

Examples:

Original: Sellers should manage their products.
Updated: Sellers should no longer manage their products.
Classification: EXPLICITLY REMOVED.

Original: The platform should support online payments.
Updated: We have decided to remove online payments.
Classification: EXPLICITLY REMOVED.

Original: The website should include notifications.
Updated: Notifications are no longer required.
Classification: EXPLICITLY REMOVED.

IMPORTANT COUNTEREXAMPLES:

Original: Sellers should manage their products.
Updated: The website should be completed within 8 weeks.
Classification: Do NOT classify seller management as removed.
It was simply omitted.

Original: The platform should support online payments.
Updated: The platform should support cash on delivery.
Classification: Do not automatically assume online payments
were removed. Identify the actual change only when the
client explicitly withdraws the original functionality.

- The withdrawal statement must refer to the specific
  requirement being removed.
- An unrelated removal statement cannot justify removing
  another requirement.
- If removal is ambiguous, do not classify it as removed.

CLASSIFICATION RULES:

- Each logical requirement must appear in only ONE category.
- Never duplicate a requirement across categories.
- If an existing requirement is expanded with additional
  functionality, classify it as MODIFIED, not ADDED.
  - IMPORTANT: If an existing requirement is expanded by
  adding another option, channel, method or capability,
  classify the entire change as MODIFIED.

- Do not separately classify the newly added component
  as ADDED when it is part of an existing modified
  requirement.

Example:

Original: Email notifications should be sent to students.

Updated: Notifications should be sent through both
email and SMS.

Correct:
MODIFIED: Email notifications expanded to email and SMS.

Incorrect:
ADDED: SMS notifications.
MODIFIED: Email notifications expanded to email and SMS.
- If an existing requirement is narrowed or its constraints
  change, classify it as MODIFIED.
- Analyse combined requirements as separate logical
  functionalities when appropriate.
- Do not mark an entire combined requirement as unchanged
  when only part of it remains unchanged.
- When functionality is explicitly replaced, classify the
  withdrawn functionality as EXPLICITLY REMOVED and the
  replacement functionality as ADDED.
- Preserve genuinely unchanged parts separately.

EVIDENCE RULES:

- Original evidence must come from the original request.
- Updated evidence must come from the updated request.
- Added requirements require updated evidence.
- Modified requirements require evidence from both requests.
- Removed requirements require evidence from both requests.
- Unchanged requirements require evidence from both requests.
- For explicit removal, updated evidence MUST contain the
  actual withdrawal statement, not an unrelated sentence
  or the entire updated request.
- Never fabricate, paraphrase or combine quotations.

Return only valid JSON matching the requested schema.
"""

# =========================================================
# GEMINI GENERATION
# =========================================================

def generate_scope_with_gemini(model, prompt):
    """Generate scope analysis using Gemini."""

    contents = (
        SCOPE_CHANGE_SYSTEM_PROMPT
        + "\n\n"
        + prompt
    )

    for attempt in range(MAX_ATTEMPTS):

        try:
            return client.models.generate_content(
                model=model,
                contents=contents,
                config={
                    "response_mime_type": "application/json",
                    "response_schema": ScopeChangeAnalysis,
                },
            )

        except Exception as error:

            if not is_temporary_api_error(error):
                raise

            if attempt == MAX_ATTEMPTS - 1:
                raise

            time.sleep(2 ** (attempt + 1))


# =========================================================
# GROQ GENERATION
# =========================================================


def generate_scope_with_groq(prompt):
    """Generate scope analysis using Groq as fallback."""

    schema = ScopeChangeAnalysis.model_json_schema()
    schema = make_groq_schema_strict(schema)

    response = groq_client.chat.completions.create(
        model=GROQ_MODEL,
        messages=[
            {
                "role": "system",
                "content": SCOPE_CHANGE_SYSTEM_PROMPT,
            },
            {
                "role": "user",
                "content": prompt,
            },
        ],
        response_format={
            "type": "json_schema",
            "json_schema": {
                "name": "scope_change_analysis",
                "strict": True,
                "schema": schema,
            },
        },
        temperature=0.2,
        max_completion_tokens=4000,
    )

    result = response.choices[0].message.content

    if not result:
        raise ValueError(
            "Groq returned an empty response."
        )

    return result

# =========================================================
# COMPARISON PROMPT
# =========================================================

def build_scope_comparison_prompt(
    scope_request: ScopeChangeRequest
) -> str:
    """Build the prompt for comparing original and updated scope."""

    original_brief = (
        scope_request.original_brief.model_dump_json(
            indent=2
        )
    )

    return f"""
Analyze the following project scope update.

ORIGINAL CLIENT REQUEST:
{scope_request.original_request}

ORIGINAL STRUCTURED PROJECT BRIEF:
{original_brief}

UPDATED CLIENT REQUEST:
{scope_request.updated_request}

Classify requirements into:

- added
- modified
- explicitly_removed
- unchanged

EVIDENCE REQUIREMENTS:

1. original_evidence must contain exact quotations from
   the original client request.

2. updated_evidence must contain exact quotations from
   the updated client request.

3. Do not fabricate or paraphrase evidence.

4. Added requirements must have updated evidence.

5. Modified requirements must have both original and
   updated evidence.

6. Explicitly removed requirements must have evidence
   showing the original requirement and its explicit
   withdrawal in the updated request.

7. Unchanged requirements must have evidence from both
   requests.

8. Do not classify an omitted requirement as removed.

CLASSIFICATION REQUIREMENTS:

9. Each logical requirement must appear in only one category.

10. If an existing requirement is expanded with additional
    functionality, classify it as modified.

11. If a requirement changes its functionality, constraints,
    timeline or expectations, classify it as modified.

12. Do not classify a modified requirement as both added
    and unchanged.

13. Separate independent functionalities when one sentence
    contains multiple requirements.

14. If functionality is explicitly replaced, identify the
    withdrawn functionality as removed and the replacement
    as added.

15. Do not invent requirements or assumptions.

Return the complete analysis using the required JSON schema.
"""

def contains_explicit_withdrawal(
    text: str,
    requirement: str
) -> bool:
    """
    Check whether the text explicitly withdraws
    the specific requirement being analysed.
    """

    import re

    withdrawal_patterns = [
        r"\bno longer (?:need|want|require|include|support|provide|implement)\b",
        r"\bnot required anymore\b",
        r"\bno longer required\b",
        r"\bremove\b",
        r"\bdiscontinue\b",
        r"\bcancel\b",
        r"\bdrop\b",
        r"\bwithdraw\b",
        r"\beliminate\b",
        r"\bwill not (?:include|support|provide|implement)\b",
        r"\bdecided against\b",
        r"\bno longer\s+(?:manage|handle|provide|support|offer|include|allow|accept|process|use|require|need|want)\b",
        r"\bno longer be (?:processed|included|supported|provided|offered|required|available|used|accepted)\b",
    ]

    text_lower = text.lower()
    requirement_lower = requirement.lower()

    has_withdrawal = any(
        re.search(pattern, text_lower)
        for pattern in withdrawal_patterns
    )

    if not has_withdrawal:
        return False

    # Extract meaningful words from the original requirement.
    stop_words = {
        "the", "a", "an", "is", "are", "should",
        "must", "will", "shall", "and", "or",
        "to", "for", "of", "in", "on", "with",
        "their", "its", "be", "have", "has"
    }

    requirement_words = {
        word for word in re.findall(r"\b[a-z0-9]+\b", requirement_lower)
        if len(word) > 2 and word not in stop_words
    }

    text_words = set(
        re.findall(r"\b[a-z0-9]+\b", text_lower)
    )

    # Require at least one meaningful matching word.
    return bool(requirement_words & text_words)
# =========================================================
# EVIDENCE VALIDATION
# =========================================================


def validate_scope_evidence(
    analysis: ScopeChangeAnalysis,
    original_request: str,
    updated_request: str,
) -> ScopeChangeAnalysis:
    """Validate evidence and explicit requirement withdrawals."""

    categories = {
        "added": analysis.added,
        "modified": analysis.modified,
        "explicitly_removed": analysis.explicitly_removed,
        "unchanged": analysis.unchanged,
    }

    valid_removed = []

    for category, items in categories.items():

        for item in items:

            if category == "added":

                if not item.updated_evidence:
                    raise ValueError(
                        "Added requirements must include updated evidence."
                    )

            elif category == "explicitly_removed":

                if (
                    not item.original_evidence
                    or not item.updated_evidence
                ):
                    raise ValueError(
                        "Removed requirements must include evidence "
                        "from both requests."
                    )

            elif category in ("modified", "unchanged"):

                if (
                    not item.original_evidence
                    or not item.updated_evidence
                ):
                    raise ValueError(
                        f"{category} requirements must include "
                        "evidence from both requests."
                    )

            # Validate original evidence.
            for quote in item.original_evidence:

                if not evidence_is_grounded(
                    quote,
                    original_request
                ):
                    raise ValueError(
                        f"Invalid original evidence in {category}: {quote}"
                    )

            # Validate updated evidence.
            for quote in item.updated_evidence:

                if not evidence_is_grounded(
                    quote,
                    updated_request
                ):
                    raise ValueError(
                        f"Invalid updated evidence in {category}: {quote}"
                    )

            # Validate explicit withdrawals.
            if category == "explicitly_removed":

                withdrawal_found = any(
                    contains_explicit_withdrawal(
                        quote,
                        item.original_requirement or ""
                    )
                    for quote in item.updated_evidence
                )

                if withdrawal_found:

                    if not item.updated_requirement:
                        item.updated_requirement = " ".join(
                            item.updated_evidence
                        )

                    valid_removed.append(item)

    # Discard unsupported removal classifications.
    analysis.explicitly_removed = valid_removed

    return analysis
# =========================================================
# DUPLICATE CLASSIFICATION VALIDATION
# =========================================================

def validate_no_duplicate_classifications(
    analysis: ScopeChangeAnalysis
) -> ScopeChangeAnalysis:
    """
    Prevent identical updated requirements from appearing
    in multiple classification categories.
    """

    seen_requirements = {}

    categories = {
        "added": analysis.added,
        "modified": analysis.modified,
        "explicitly_removed": analysis.explicitly_removed,
        "unchanged": analysis.unchanged,
    }

    for category, items in categories.items():

        for item in items:

            if not item.updated_requirement:
                continue

            normalized = " ".join(
                item.updated_requirement.lower().split()
            )

            if normalized in seen_requirements:

                previous_category = seen_requirements[
                    normalized
                ]

                if previous_category != category:

                    raise ValueError(
                        "Duplicate requirement classification: "
                        f"the same updated requirement appears in "
                        f"{previous_category} and {category}."
                    )

            else:

                seen_requirements[normalized] = category

    return analysis


# =========================================================
# ANALYSIS VALIDATION PIPELINE
# =========================================================

def validate_scope_analysis(
    analysis: ScopeChangeAnalysis,
    scope_request: ScopeChangeRequest,
) -> ScopeChangeAnalysis:
    """Run all backend validation checks."""

    analysis = validate_scope_evidence(
        analysis,
        scope_request.original_request,
        scope_request.updated_request,
    )

    analysis = validate_no_duplicate_classifications(
        analysis
    )

    return analysis


# =========================================================
# MAIN SCOPE CHANGE ANALYSIS
# =========================================================

def analyze_scope_changes(
    scope_request: ScopeChangeRequest
) -> ScopeChangeAnalysis:
    """
    Compare original project scope with an updated request.

    Provider order:
    1. Primary Gemini
    2. Fallback Gemini
    3. Groq
    """

    prompt = build_scope_comparison_prompt(
        scope_request
    )

    last_error = None

    # -----------------------------------------------------
    # GEMINI PRIMARY AND FALLBACK
    # -----------------------------------------------------

    gemini_models = [MODEL]

    if FALLBACK_MODEL and FALLBACK_MODEL != MODEL:
        gemini_models.append(FALLBACK_MODEL)

    for model in gemini_models:

        try:

            logger.info(
                "Starting scope analysis using Gemini model: %s",
                model
            )

            response = generate_scope_with_gemini(
                model,
                prompt
            )

            if not response.text:
                raise ValueError(
                    "Gemini returned an empty response."
                )

            analysis = ScopeChangeAnalysis.model_validate(
                json.loads(response.text)
            )

            analysis = validate_scope_analysis(
                analysis,
                scope_request
            )

            logger.info(
                "Scope analysis completed successfully using %s",
                model
            )

            return analysis

        except Exception as error:

            logger.warning(
                "Gemini scope analysis failed using %s: %s",
                model,
                error,
            )

            last_error = error

    # -----------------------------------------------------
    # GROQ FALLBACK
    # -----------------------------------------------------

    try:

        logger.info(
            "Attempting scope analysis using Groq."
        )

        response_text = generate_scope_with_groq(
            prompt
        )

        analysis = ScopeChangeAnalysis.model_validate_json(
            response_text
        )

        analysis = validate_scope_analysis(
            analysis,
            scope_request
        )

        logger.info(
            "Scope analysis completed successfully using Groq."
        )

        return analysis

    except Exception as error:

        logger.exception(
            "Groq scope analysis failed."
        )

        last_error = error

    # -----------------------------------------------------
    # ALL PROVIDERS FAILED
    # -----------------------------------------------------

    raise RuntimeError(
        "Scope change analysis failed with all available AI providers."
    ) from last_error