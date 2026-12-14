import json
import logging
import time
from models import (
    ScopeChangeRequest,
    ScopeChangeAnalysis,
    ScopeChangeItem,
    ProjectBrief,
)

from services.brief_generator import (
    API_KEY,
    genai,
    types,
    groq_client,
    MODEL,
    FALLBACK_MODEL,
    GROQ_MODEL,
    evidence_is_grounded,
    is_temporary_api_error,
)
# Dedicated Gemini client for Scope Change Detection
scope_client = genai.Client(
    api_key=API_KEY,
    http_options=types.HttpOptions(timeout=60000)
)


logger = logging.getLogger(__name__)

MAX_ATTEMPTS = 2
def make_groq_schema_strict(schema):
    """
    Convert a Pydantic JSON schema into a Groq-compatible
    strict JSON schema by resolving references and removing
    unsupported metadata.
    """

    definitions = schema.get("$defs", {})

    def convert(node):
        if isinstance(node, list):
            return [convert(item) for item in node]

        if not isinstance(node, dict):
            return node

        # Resolve references to definitions.
        if "$ref" in node:
            ref_name = node["$ref"].split("/")[-1]

            if ref_name not in definitions:
                raise ValueError(
                    f"Unsupported schema reference: {node['$ref']}"
                )

            resolved = convert(definitions[ref_name])

            siblings = {
                key: value
                for key, value in node.items()
                if key != "$ref"
            }

            if siblings:
                resolved.update(convert(siblings))

            return resolved

        converted = {}

        for key, value in node.items():

            if key in {"$defs", "default", "title"}:
                continue

            converted[key] = convert(value)

        # Enforce strict object schemas.
        if converted.get("type") == "object":
            properties = converted.get("properties", {})

            converted["required"] = list(properties.keys())
            converted["additionalProperties"] = False

        return converted

    strict_schema = convert(schema)

    if strict_schema.get("type") != "object":
        raise ValueError(
            "ScopeChangeAnalysis schema must have an object at its root."
        )

    return strict_schema

# =========================================================
# SCOPE CHANGE SYSTEM PROMPT
# =========================================================

SCOPE_CHANGE_SYSTEM_PROMPT ='''You are BriefReady, an evidence-based project scope change analysis system.

Compare the ORIGINAL CLIENT REQUEST with the UPDATED CLIENT REQUEST to identify changes in project requirements.

Classify requirements into exactly five categories:

1. ADDED
2. MODIFIED
3. EXPLICITLY_REMOVED
4. UNCHANGED
5. NOT_ADDRESSED

Follow the category definitions and classification rules provided in the user's comparison instructions.

CORE RULES:

- Never invent requirements, evidence, assumptions, budgets, or timelines.
- Never treat omission as explicit removal.
- Explicit removal requires a clear withdrawal statement referring to the specific original requirement.
- Do not classify a requirement as removed based on an unrelated statement.
- Preserve genuinely unchanged functionality when independent functionality is added.
- Separate independent requirements and constraints.
- Never duplicate a logical requirement across categories.
- Do not force a classification when evidence is insufficient.

EVIDENCE INTEGRITY:

- Use only the ORIGINAL CLIENT REQUEST and UPDATED CLIENT REQUEST as evidence sources.
- Copy evidence verbatim as continuous quotations.
- Never paraphrase, reconstruct, shorten, or combine quotations from separate passages.
- Original evidence must come from the original request.
- Updated evidence must come from the updated request.
- Follow the category-specific evidence requirements in the comparison instructions.
- Never use the original structured brief or generated content as classification evidence.

OUTPUT:

Return the complete analysis as valid JSON matching the supplied ScopeChangeAnalysis schema.

Include all five classification categories, even when a category has no findings.
Do not include explanations or text outside the JSON.
'''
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
            return scope_client.models.generate_content(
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
    logger.warning(
    "GROQ STRICT SCHEMA:\n%s",
    json.dumps(schema, indent=2)
)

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
        max_completion_tokens=6000,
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
Analyze the project scope update by comparing the original
and updated client requests.

ORIGINAL CLIENT REQUEST:
{scope_request.original_request}

ORIGINAL STRUCTURED PROJECT BRIEF:
{original_brief}

UPDATED CLIENT REQUEST:
{scope_request.updated_request}

Classify requirements into exactly these five categories:

1. ADDED:
A genuinely new, independent functionality, capability,
constraint, or requirement introduced in the updated request
that was not established in the original client request.

2. MODIFIED:
An existing requirement whose functionality, behavior,
method, constraints, ownership, or expectations have changed.

3. EXPLICITLY_REMOVED:
An original requirement that the updated request explicitly
withdraws or states is no longer required.

4. UNCHANGED:
An original requirement explicitly reaffirmed or clearly
retained with the same meaning in the updated request.

5. NOT_ADDRESSED:
An original requirement that is neither reaffirmed,
modified, nor explicitly removed in the updated request.

EVIDENCE REQUIREMENTS:

1. SOURCE RESTRICTION
   - original_evidence must come exclusively from ORIGINAL CLIENT REQUEST.
   - updated_evidence must come exclusively from UPDATED CLIENT REQUEST.
   - The ORIGINAL STRUCTURED PROJECT BRIEF is supplementary context only.
   - Never use generated acceptance criteria, deliverables,
     recommendations, summaries, or other AI-generated content as evidence.

2. EXACT QUOTATIONS
   - Copy every evidence quotation verbatim.
   - Each evidence entry must be a continuous passage from its source.
   - Never paraphrase, summarize, reconstruct, shorten, or combine
     text from separate passages.
   - Never use ellipses, placeholders, or omitted words.
   - Prefer complete sentences.
   - If a sentence contains multiple independent requirements,
     it may support separate classifications.
   - Do not alter pronouns or wording to make a quotation
     grammatically independent.

3. CATEGORY-SPECIFIC EVIDENCE
   - Added: exact updated evidence is required.
   - Modified: exact original and updated evidence are required.
   - Explicitly removed: exact original evidence and exact
     updated evidence explicitly establishing withdrawal are required.
   - Unchanged: exact evidence from both requests is required.
   - Not addressed: exact original evidence is required;
     updated_evidence must be an empty list.

4. OMISSION AND WITHDRAWAL
   - Omission alone never establishes explicit removal.
   - An omitted original requirement must be classified
     as not_addressed unless it is explicitly withdrawn.
   - Determine omission by comparing both complete client requests.
   - Never use unrelated updated-request text as evidence of omission.
   - Never infer withdrawal from silence or changes to another requirement.

5. ORIGINAL-SCOPE VERIFICATION
   - An original requirement must be supported by the original
     client request.
   - Do not treat information appearing only in the original
     structured brief as proof of original scope.

REQUIREMENT DECOMPOSITION:

6. Identify and classify each independent requirement separately.

7. Separate independent:
   - Functionalities and capabilities.
   - User roles and their responsibilities.
   - Business rules and workflows.
   - Budget and development timeline.
   - Platform and device compatibility.
   - Language and security requirements.
   - Notification channels and payment methods.

8. When one existing requirement is accompanied by a new,
   independent capability:
   - Preserve the original functionality separately.
   - Classify the new capability as added.
   - Do not classify the original functionality as modified
     unless it actually changes.

9. When an existing functionality changes its method,
   behavior, constraints, or responsible role, classify
   that functionality as modified.

10. When an existing functionality is replaced:
    - Verify that the original functionality is established
      by the original client request.
    - Classify it as modified if the underlying functionality
      continues with a changed method or behavior.
    - Classify it as explicitly_removed if it is withdrawn
      without a replacement.
    - Classify a genuinely independent new capability as added.
    - Never classify the same logical requirement as both
      modified and explicitly_removed.

11. When responsibility transfers between roles:
    - Classify the responsibility change as modified.
    - Identify the previous and new responsible roles.
    - Do not retain the old responsibility as unchanged.

12. When an existing workflow is replaced:
    - Do not retain the discontinued workflow as unchanged.
    - Preserve only the supported current workflow in the revised scope.

13. Separate responsibilities belonging to different roles,
    even when they appear in the same sentence.

14. Never assume functionality that the original request
    does not establish.

    For example, if administrators originally manage users,
    products, and orders, and the updated request introduces
    administrator approval of refunds:
    - General administrator management may remain unchanged.
    - Refund approval is added.
    - Do not assume automatic refund processing existed originally.

15. ATOMIC REQUIREMENT CLASSIFICATION:

    - Every output item must represent exactly ONE
      independent logical requirement.

    - Split compound statements whenever they contain
      multiple independently changeable requirements.

    - Separate requirements by functionality, user role,
      responsibility, business rule, constraint, or capability.

    - Do not group requirements simply because they appear
      in the same sentence or paragraph.

    - Classify each independent requirement separately,
      using its own original and updated evidence.

    - If one part of a compound statement changes while
      another part remains unchanged, classify each part
      independently.

    - Apply this rule consistently across all project domains,
      including e-commerce, healthcare, education, finance,
      food delivery, event management, and other applications.

    - Preserve the original meaning and exact evidence
      when decomposing requirements.

    - Never create a requirement that is not supported
      by the client requests.
16A. BUDGET AND TIMELINE CLASSIFICATION:

    - Always treat project budget and development timeline
      as two independent requirements.

    - Never combine budget and timeline into one
      Modified finding, even when they appear in
      the same sentence.

    - If the budget changes while the timeline remains
      the same:
        - Classify budget as MODIFIED.
        - Classify timeline as UNCHANGED.

    - If the timeline changes while the budget remains
      the same:
        - Classify timeline as MODIFIED.
        - Classify budget as UNCHANGED.

    - If both change, classify each independently
      as MODIFIED.

    - Use separate original and updated evidence
      quotations for each requirement.      

CLASSIFICATION CONSISTENCY:

16. Each logical requirement must appear in only one category.

17. Every original confirmed requirement must be accounted
    for exactly once in modified, explicitly_removed,
    unchanged, or not_addressed.

18. A requirement classified as modified must not also
    appear as unchanged or explicitly_removed.

19. Do not classify an original requirement as unchanged
    merely because one part of it is reaffirmed.

20. Cross-check all five categories for duplicate,
    overlapping, or contradictory classifications.

21. Do not force a classification when evidence is insufficient.
    Never invent requirements, evidence, or assumptions.

FINAL VERIFICATION:

Before returning the JSON:
- Verify every evidence quotation against its permitted source.
- Verify that all independent original requirements are accounted for.
- Verify that added requirements are genuinely new.
- Verify that omissions are not classified as removals.
- Verify that no logical requirement appears in multiple categories.
- Verify that the revised classifications do not contradict each other.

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

    has_withdrawal = any(
        re.search(pattern, text_lower)
        for pattern in withdrawal_patterns
    )

    if not has_withdrawal:
        return False

    def normalize_words(value):
        words = re.findall(
            r"\b[a-z0-9]+\b",
            value.lower()
        )

        normalized = set()

        word_map = {
            "cancellation": "cancel",
            "cancellations": "cancel",
            "cancelled": "cancel",
            "registrations": "registration",
        }

        for word in words:
            word = word_map.get(word, word)

            if word.endswith("s") and len(word) > 3:
                word = word[:-1]

            normalized.add(word)

        return normalized

    stop_words = {
        "the", "a", "an", "is", "are", "should",
        "must", "will", "shall", "and", "or",
        "to", "for", "of", "in", "on", "with",
        "their", "its", "be", "have", "has",
        "able", "during", "checkout", "students",
        "customers", "apply"
    }

    requirement_words = (
        normalize_words(requirement) - stop_words
    )

    text_words = normalize_words(text)

    if not requirement_words:
        return False

    matching_words = requirement_words & text_words

    overlap_ratio = (
        len(matching_words) / len(requirement_words)
    )

    return overlap_ratio >= 0.5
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
        "not_addressed": analysis.not_addressed,
    }

    valid_removed = []

    for category, items in categories.items():

        for item in items:

            # Validate required evidence for each category.
            if category == "added":

                if not item.updated_evidence:
                    raise ValueError(
                        "Added requirements must include updated evidence."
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

            elif category == "not_addressed":

                if not item.original_evidence:
                    raise ValueError(
                        "Not-addressed requirements must include original evidence."
                    )

                if item.updated_evidence:
                    raise ValueError(
                        "Not-addressed requirements must not claim updated evidence."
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

            # Validate explicitly removed requirements.
            if category == "explicitly_removed":

                if (
                    not item.original_requirement
                    or not item.original_evidence
                    or not item.updated_evidence
                ):
                    continue

                # Ensure the original requirement is supported
                # by its original evidence.
                import re

                stop_words = {
                    "the", "and", "for", "with", "that",
                    "this", "should", "must", "will",
                    "shall", "from", "into", "their",
                    "have", "has", "been", "being",
                    "were", "was", "are", "can", "could",
                    "would", "could", "used"
                }

                requirement_words = {
                    word
                    for word in re.findall(
                        r"\b[a-z0-9]+\b",
                        item.original_requirement.lower()
                    )
                    if len(word) > 2 and word not in stop_words
                }

                evidence_words = set(
                    re.findall(
                        r"\b[a-z0-9]+\b",
                        " ".join(item.original_evidence).lower()
                    )
                )

                # Every meaningful term in the removed
                # requirement must be supported by its
                # original evidence.
                if (
                    not requirement_words
                    or not requirement_words.issubset(evidence_words)
                ):
                    continue

                # Check whether the updated request explicitly
                # withdraws this specific original requirement.
                withdrawal_found = any(
                    contains_explicit_withdrawal(
                        quote,
                        item.original_requirement
                    )
                    for quote in item.updated_evidence
                )

                if not withdrawal_found:
                    continue

                if not item.updated_requirement:
                    item.updated_requirement = " ".join(
                        item.updated_evidence
                    )

                valid_removed.append(item)

    # Discard unsupported removal classifications.
    analysis.explicitly_removed = valid_removed

    return analysis
def normalize_text(text):
    """Normalize text for requirement comparison."""

    import re

    return re.sub(
        r"[^\w₹]+",
        " ",
        str(text).lower()
    ).split()
def validate_original_requirement_coverage(
    analysis: ScopeChangeAnalysis,
    original_brief: ProjectBrief,
) -> ScopeChangeAnalysis:

    """
    Ensure every atomic confirmed original requirement
    is represented in the scope comparison.
    """

    print(">>> ORIGINAL REQUIREMENT COVERAGE VALIDATOR EXECUTED <<<")

    categories = [
        analysis.modified,
        analysis.explicitly_removed,
        analysis.unchanged,
        analysis.not_addressed,
    ]
    print(
    "COVERAGE INPUT:",
    len(original_brief.confirmed_requirements),
    "original requirements;",
    len(analysis.not_addressed),
    "already not addressed"
)

    def normalize_requirement(value):
        return " ".join(normalize_text(value))

    logger.info(
        "COVERAGE CHECK: Original requirements=%d | Not addressed before validation=%d",
        len(original_brief.confirmed_requirements),
        len(analysis.not_addressed)
    )

    for requirement in original_brief.confirmed_requirements:

        requirement_text = normalize_requirement(
            requirement.text
        )

        if not requirement_text or not requirement.evidence.strip():
            continue

        already_classified = False

        for items in categories:

            for item in items:

                if not item.original_requirement:
                    continue

                classified_text = normalize_requirement(
                    item.original_requirement
                )

                if classified_text == requirement_text:
                    already_classified = True
                    break

            if already_classified:
                break

        if not already_classified:

            analysis.not_addressed.append(
                ScopeChangeItem(
                    original_requirement=requirement.text,
                    updated_requirement=None,
                    original_evidence=[requirement.evidence],
                    updated_evidence=[],
                    explanation=(
                        "This original confirmed requirement "
                        "was not reliably classified in the "
                        "updated scope. It is retained as "
                        "not addressed."
                    )
                )
            )
            logger.info(
    "COVERAGE RESULT: Not-addressed requirements=%d | Items=%s",
    len(analysis.not_addressed),
    [item.original_requirement for item in analysis.not_addressed]
)
            print(
    "COVERAGE OUTPUT:",
    [item.original_requirement for item in analysis.not_addressed]
)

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
        "not_addressed": analysis.not_addressed,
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
    f"'{normalized}' appears in "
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

    analysis = validate_original_requirement_coverage(
    analysis,
    scope_request.original_brief,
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
                "SCOPE PROVIDER: Gemini | Model: %s | Status: SUCCESS",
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

    logger.warning(
        "Both Gemini models failed. Switching to Groq fallback."
    )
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
            "SCOPE PROVIDER: Groq | Model: %s | Status: SUCCESS",
            GROQ_MODEL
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