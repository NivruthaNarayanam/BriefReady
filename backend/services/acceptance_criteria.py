import json

from models import (
    AcceptanceCriteriaRequest,
    AcceptanceCriteriaResult,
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


ACCEPTANCE_CRITERIA_SYSTEM_PROMPT = """
You are an expert software project analyst.

Your task is to generate measurable acceptance criteria
for the confirmed requirements in a project brief.

STRICT RULES:

1. Generate criteria ONLY for confirmed requirements.

2. Do not generate criteria for unclear wording, missing
   information, pending decisions, or optional recommendations.

3. Each criterion must describe a specific, observable,
   testable condition for successful completion.

4. Avoid vague words such as good, user-friendly,
   efficient, or appropriate unless measurable.

5. Provide a practical verification method for every criterion.

6. Evidence must be an exact continuous quotation from
   either the original request or the evidence attached
   to the corresponding confirmed requirement.

7. Never invent requirements, features, or constraints.

8. Do not combine unrelated requirements into one criterion.

9. A requirement may have multiple acceptance criteria
   when necessary.

10. The requirement field must exactly match one of the
    supplied confirmed requirement texts.

11. Return valid JSON matching the requested schema.

12. STRICT EVIDENCE-GROUNDED GENERATION:

    - Every acceptance criterion must verify only what
      the corresponding confirmed requirement explicitly
      establishes.

    - Do not convert reasonable implementation assumptions
      into mandatory acceptance conditions.

    - Do not introduce additional features, user actions,
      system behavior, technical architecture, or
      implementation constraints.

    - Verification methods must describe how to verify
      the stated requirement without introducing new
      functionality.

    - Do not assume unique IDs, confirmation messages,
      database structures, deletion operations, specific
      browsers, or authentication mechanisms unless
      explicitly supported by the requirement.

    - When a requirement does not provide enough detail
      for a specific measurable condition, generate a
      conservative criterion and identify the limitation
      in the verification method.

    - Prefer simple, directly testable criteria over
      elaborate implementation-specific criteria.
"""


def build_acceptance_criteria_prompt(request):
    brief = request.project_brief

    return f"""
Generate measurable acceptance criteria for this project.

PROJECT TITLE:
{brief.project_title}

CONFIRMED REQUIREMENTS:
{json.dumps(
    [item.model_dump() for item in brief.confirmed_requirements],
    indent=2,
    ensure_ascii=False
)}

DELIVERABLES:
{json.dumps(
    [item.model_dump() for item in brief.deliverables_checklist],
    indent=2,
    ensure_ascii=False
)}

ORIGINAL CLIENT REQUEST:
{brief.original_request}

IMPORTANT:

- Generate criteria only for confirmed requirements.
- Copy each requirement field exactly from the supplied
  confirmed requirement text.
- Evidence must be an exact continuous quotation from
  the original request or the evidence attached to its
  corresponding confirmed requirement.
- Do not invent evidence or unsupported details.
- Make every criterion measurable and testable.

Return the result in the required JSON schema.
"""


def validate_acceptance_criteria(result, request):
    brief = request.project_brief

    confirmed_requirements = [
        item.text for item in brief.confirmed_requirements
    ]

    if not confirmed_requirements and result.acceptance_criteria:
        raise ValueError(
            "Acceptance criteria cannot be generated without "
            "confirmed requirements."
        )

    seen = set()

    for item in result.acceptance_criteria:

        if item.requirement not in confirmed_requirements:
            raise ValueError(
                "Acceptance criterion references an "
                "unconfirmed requirement."
            )

        if not item.criterion.strip():
            raise ValueError(
                "Acceptance criterion cannot be empty."
            )

        if not item.verification_method.strip():
            raise ValueError(
                "Verification method cannot be empty."
            )

        requirement_item = next(
            (
                requirement
                for requirement in brief.confirmed_requirements
                if requirement.text == item.requirement
            ),
            None
        )

        if requirement_item is None:
            raise ValueError(
                "Acceptance criterion references an unknown requirement."
            )

        # Evidence must come from the original request
        # or the evidence attached to its confirmed requirement.
        evidence_is_valid = (
            evidence_is_grounded(
                item.evidence,
                brief.original_request
            )
            or evidence_is_grounded(
                item.evidence,
                requirement_item.evidence
            )
        )

        if not evidence_is_valid:
            raise ValueError(
                "Acceptance criterion contains unsupported evidence."
            )

        # Prevent duplicate acceptance criteria.
        key = (
            item.requirement.strip().lower(),
            item.criterion.strip().lower(),
        )

        if key in seen:
            raise ValueError(
                "Duplicate acceptance criterion detected."
            )

        seen.add(key)

        # Ensure every confirmed requirement has at least
    # one generated acceptance criterion.

    covered_requirements = {
        item.requirement
        for item in result.acceptance_criteria
    }

    missing_requirements = (
        set(confirmed_requirements) - covered_requirements
    )

    if missing_requirements:
        raise ValueError(
            "Acceptance criteria are missing for confirmed "
            f"requirements: {sorted(missing_requirements)}"
        )

    return result


def generate_acceptance_criteria(request):

    prompt = build_acceptance_criteria_prompt(request)

    if client is not None:
        try:
            response = client.models.generate_content(
                model=MODEL,
                contents=prompt,
                config={
                    "system_instruction": (
                        ACCEPTANCE_CRITERIA_SYSTEM_PROMPT
                    ),
                    "response_mime_type": "application/json",
                    "response_schema": AcceptanceCriteriaResult,
                    "temperature": 0.1,
                },
            )

            result = AcceptanceCriteriaResult.model_validate_json(
                response.text
            )

            return validate_acceptance_criteria(
                result,
                request
            )

        except Exception as error:

            if not is_temporary_api_error(error):
                raise

            print(
                "Primary Gemini model temporarily unavailable:",
                repr(error)
            )

            try:
                response = client.models.generate_content(
                    model=FALLBACK_MODEL,
                    contents=prompt,
                    config={
                        "system_instruction": (
                            ACCEPTANCE_CRITERIA_SYSTEM_PROMPT
                        ),
                        "response_mime_type": "application/json",
                        "response_schema": AcceptanceCriteriaResult,
                        "temperature": 0.1,
                    },
                )

                result = AcceptanceCriteriaResult.model_validate_json(
                    response.text
                )

                return validate_acceptance_criteria(
                    result,
                    request
                )

            except Exception as fallback_error:
                print(
                    "Gemini fallback failed:",
                    repr(fallback_error)
                )
    if groq_client is not None:
        try:
            schema = AcceptanceCriteriaResult.model_json_schema()

            def enforce_strict_schema(node):
                if isinstance(node, dict):
                    if node.get("type") == "object" or "properties" in node:
                        node["additionalProperties"] = False

                        if "properties" in node:
                            node["required"] = list(node["properties"].keys())

                    for value in node.values():
                        enforce_strict_schema(value)

                elif isinstance(node, list):
                    for item in node:
                        enforce_strict_schema(item)

            enforce_strict_schema(schema)

            response = groq_client.chat.completions.create(
                model=GROQ_MODEL,
                messages=[
                    {
                        "role": "system",
                        "content": ACCEPTANCE_CRITERIA_SYSTEM_PROMPT,
                    },
                    {
                        "role": "user",
                        "content": prompt,
                    },
                ],
                response_format={
                    "type": "json_schema",
                    "json_schema": {
                        "name": "acceptance_criteria",
                        "strict": True,
                        "schema": schema,
                    },
                },
                temperature=0.1,
                max_tokens=6000,
            )

            result = AcceptanceCriteriaResult.model_validate_json(
                response.choices[0].message.content
            )

            return validate_acceptance_criteria(
                result,
                request
            )

        except Exception as error:
            print(
                "Groq acceptance criteria generation failed:",
                repr(error)
            )

    raise RuntimeError(
        "All AI providers failed to generate acceptance criteria."
    )