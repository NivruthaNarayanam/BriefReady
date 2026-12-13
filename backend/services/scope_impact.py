import json
import logging
import time

from models import (
    ScopeImpactRequest,
    ScopeImpactAnalysis,
)

from services.brief_generator import (
    client,
    groq_client,
    MODEL,
    FALLBACK_MODEL,
    GROQ_MODEL,
    is_temporary_api_error,
    evidence_is_grounded,
)


logger = logging.getLogger(__name__)

MAX_ATTEMPTS = 2


# =========================================================
# IMPACT ANALYSIS SYSTEM PROMPT
# =========================================================

IMPACT_SYSTEM_PROMPT = """
You are BriefReady, an evidence-based project scope
impact analysis system.

Your task is to assess how reviewed project scope changes
may affect:

1. Budget
2. Timeline
3. Complexity
4. Resources

IMPORTANT RULES:

- Use the reviewed scope report as the source of truth.
- Consider reviewed_added, reviewed_modified and
  reviewed_explicitly_removed.
- Do not treat rejected findings as confirmed changes.
- Do not invent requirements, costs, durations,
  personnel numbers or technical details.
- Distinguish direct impacts from possible implications.
- Base every assessment on the supplied project requests
  and reviewed changes.
- Use exact supporting quotations from the supplied
  original or updated requests wherever available.
- Never fabricate or paraphrase evidence quotations.
- If the available information is insufficient to assess
  an impact reliably, use "undetermined".
- A lack of stated budget or timeline information does
  not automatically mean high impact.
- A change may have low or no meaningful impact.
- Explain why each impact level was selected.
- Do not assume that every added requirement needs
  additional staff, money or development time.
- Do not provide numerical cost or duration estimates
  unless explicitly supported by the supplied information.
  ADDITIONAL ASSESSMENT RULES:

BUDGET IMPACT:
- When budget information exists in both requests,
  compare the original and updated budget.
- Identify both values in the assessment.
- Include evidence quotations from both requests.
- Do not assume that a budget increase automatically
  means high impact. Explain the reasoning.

TIMELINE IMPACT:
- When timeline information exists in both requests,
  compare the original and updated timeline.
- Identify both durations in the assessment.
- Include evidence quotations from both requests.
- Explain the significance of the change.

RESOURCES IMPACT:
- Assess staffing, skills, infrastructure and other
  resource requirements only when supported by evidence.
- Do not infer staffing requirements merely because
  new features are introduced.
- If the available information does not establish
  resource requirements reliably, use "undetermined".

AFFECTED CHANGES AND EVIDENCE:
- Each affected change must correspond to an actual
  item in the reviewed scope report.
- Describe the specific difference between the original
  and updated requirement.
  - For modified requirements, affected_changes must
  describe the actual modification, not merely repeat
  the original requirement.

- For added requirements, identify the newly introduced
  capability.

- For explicitly removed requirements, clearly state
  that the capability was withdrawn.

- For budget and timeline, describe both the original
  and updated values in affected_changes.

- Do not list an unchanged original requirement as an
  affected change.
- For budget and timeline, identify both original and
  updated values.
- Evidence must be exact quotations from the supplied
  client requests.
- Include both original and updated evidence when
  describing a modification.
- Do not include unchanged requirements as affected changes.
- Do not include rejected findings.

IMPACT LEVELS:

high:
Substantial expected effect supported by the evidence.

medium:
Meaningful but manageable expected effect supported
by the evidence.

low:
Limited expected effect supported by the evidence.

undetermined:
Insufficient information to make a reliable assessment.

Return only valid JSON matching the requested schema.
"""


# =========================================================
# GROQ STRICT SCHEMA
# =========================================================

def make_impact_schema_strict(schema):
    """Prepare a Pydantic JSON schema for Groq strict output."""

    if isinstance(schema, dict):

        if schema.get("type") == "object" or "properties" in schema:
            schema["additionalProperties"] = False

            properties = schema.get("properties", {})
            schema["required"] = list(properties.keys())

        for value in schema.values():
            make_impact_schema_strict(value)

    elif isinstance(schema, list):

        for item in schema:
            make_impact_schema_strict(item)

    return schema


# =========================================================
# BUILD IMPACT PROMPT
# =========================================================

def build_impact_prompt(
    impact_request: ScopeImpactRequest,
) -> str:
    """Build an evidence-based scope impact prompt."""

    reviewed_report = (
        impact_request.reviewed_report.model_dump_json(
            indent=2
        )
    )

    return f"""
Assess the impact of the reviewed project scope changes.

ORIGINAL CLIENT REQUEST:
{impact_request.original_request}

UPDATED CLIENT REQUEST:
{impact_request.updated_request}

REVIEWED SCOPE REPORT:
{reviewed_report}

Assess budget, timeline, complexity and resources
independently.

For each assessment, provide:

- impact_level
- assessment
- affected_changes
- evidence

Use only the reviewed changes as confirmed scope changes.
Rejected AI findings must not be treated as confirmed.

Return the four required impact assessments.
"""


# =========================================================
# GEMINI GENERATION
# =========================================================

def generate_impact_with_gemini(model, prompt):
    """Generate impact analysis using Gemini."""

    contents = (
        IMPACT_SYSTEM_PROMPT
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
                    "response_schema": ScopeImpactAnalysis,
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

def generate_impact_with_groq(prompt):
    """Generate impact analysis using Groq."""

    if groq_client is None:
        raise RuntimeError(
            "Groq API key is not configured."
        )

    schema = ScopeImpactAnalysis.model_json_schema()

    schema = make_impact_schema_strict(schema)

    response = groq_client.chat.completions.create(
        model=GROQ_MODEL,
        messages=[
            {
                "role": "system",
                "content": IMPACT_SYSTEM_PROMPT,
            },
            {
                "role": "user",
                "content": prompt,
            },
        ],
        response_format={
            "type": "json_schema",
            "json_schema": {
                "name": "scope_impact_analysis",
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
            "Groq returned an empty impact analysis."
        )

    return result
# =========================================================
# VALIDATE IMPACT EVIDENCE
# =========================================================

def validate_impact_evidence(
    analysis: ScopeImpactAnalysis,
    original_request: str,
    updated_request: str,
) -> ScopeImpactAnalysis:
    """
    Ensure every impact evidence quotation is grounded
    in the original or updated client request.
    """

    assessments = [
        analysis.budget_impact,
        analysis.timeline_impact,
        analysis.complexity_impact,
        analysis.resource_impact,
    ]

    for assessment in assessments:

        for evidence in assessment.evidence:

            if not (
                evidence_is_grounded(
                    evidence,
                    original_request
                )
                or evidence_is_grounded(
                    evidence,
                    updated_request
                )
            ):

                raise ValueError(
                    "Unsupported impact evidence: "
                    f"{evidence}"
                )

    return analysis


# =========================================================
# MAIN SCOPE IMPACT ANALYSIS
# =========================================================

def analyze_scope_impact(
    impact_request: ScopeImpactRequest,
) -> ScopeImpactAnalysis:
    """
    Analyze the impact of reviewed scope changes.

    Provider order:
    1. Primary Gemini
    2. Fallback Gemini
    3. Groq
    """

    prompt = build_impact_prompt(
        impact_request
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
                "Starting scope impact analysis using Gemini: %s",
                model,
            )

            response = generate_impact_with_gemini(
                model,
                prompt,
            )

            if not response.text:
                raise ValueError(
                    "Gemini returned an empty impact analysis."
                )

            analysis = ScopeImpactAnalysis.model_validate(
                json.loads(response.text)
            )
            analysis = validate_impact_evidence(
    analysis,
    impact_request.original_request,
    impact_request.updated_request,
)

            logger.info(
                "Scope impact analysis completed using %s",
                model,
            )

            return analysis

        except Exception as error:

            logger.warning(
                "Gemini impact analysis failed using %s: %s",
                model,
                error,
            )

            last_error = error

    # -----------------------------------------------------
    # GROQ FALLBACK
    # -----------------------------------------------------

    try:

        logger.info(
            "Attempting scope impact analysis using Groq."
        )

        response_text = generate_impact_with_groq(
            prompt
        )

        analysis = ScopeImpactAnalysis.model_validate_json(
            response_text
        )
        analysis = validate_impact_evidence(
    analysis,
    impact_request.original_request,
    impact_request.updated_request,
)

        logger.info(
            "Scope impact analysis completed using Groq."
        )

        return analysis

    except Exception as error:

        logger.exception(
            "Groq scope impact analysis failed."
        )

        last_error = error

    # -----------------------------------------------------
    # ALL PROVIDERS FAILED
    # -----------------------------------------------------

    raise RuntimeError(
        "Scope impact analysis is temporarily unavailable. "
        "Please try again later."
    ) from last_error