import json
import logging
import time

from models import (
    ClientResponseRequest,
    ClientResponseResult,
    ProjectBrief,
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
# CLIENT RESPONSE SYSTEM PROMPT
# =========================================================

CLIENT_RESPONSE_SYSTEM_PROMPT = """
You are BriefReady, an evidence-based client response
integration system.

Your task is to analyse client answers to clarification
questions and update an existing project brief.

IMPORTANT RULES:

1. QUESTION MATCHING

- Match each client response to its corresponding
  clarification question.
- Do not apply an answer to an unrelated requirement.
- Preserve the original clarification question.

2. RESPONSE CLASSIFICATION

Classify every response as one of:

resolved:
The client has provided sufficient, clear information
to resolve the question.

partially_resolved:
The client has provided some useful information, but
important details remain unclear.

unresolved:
The answer is missing, irrelevant, contradictory,
or insufficient to resolve the question.

3. CONFIRMED REQUIREMENTS

- Add a requirement to confirmed_requirements only
  when the client's answer clearly supports it.
- Use the client's actual answer as supporting evidence.
- Do not invent additional requirements.
- Preserve existing confirmed requirements.
- Do not duplicate existing requirements.

4. UNRESOLVED INFORMATION

- Remove missing information only when it has been
  sufficiently resolved.
- Remove pending decisions only when the client has
  clearly made the relevant decision.
- Preserve partially resolved and unresolved items.
- Do not assume that an unanswered question is resolved.

5. EXISTING PROJECT BRIEF

- Preserve the project title and original request.
- Preserve unrelated existing requirements.
- Preserve existing business objectives and deliverables.
- Update only information supported by client responses.
- Do not invent budget, timeline, technical details,
  resources or business decisions.

6. EVIDENCE

- Use exact quotations from client answers as evidence
  for newly confirmed requirements.
- Never fabricate evidence.
- Do not treat your own explanation as client evidence.

7. RESPONSE OUTCOMES

For every submitted response, return:
- question
- answer
- status
- explanation
- updated_requirement, when resolved with a
  confirmed requirement.

If no requirement is confirmed, updated_requirement
must be null.

Return only valid JSON matching the requested schema.
"""


# =========================================================
# GROQ STRICT SCHEMA
# =========================================================

def make_client_response_schema_strict(schema):
    """Prepare the Pydantic schema for Groq strict output."""

    if isinstance(schema, dict):

        if schema.get("type") == "object" or "properties" in schema:
            schema["additionalProperties"] = False

            properties = schema.get("properties", {})
            schema["required"] = list(properties.keys())

        for value in schema.values():
            make_client_response_schema_strict(value)

    elif isinstance(schema, list):

        for item in schema:
            make_client_response_schema_strict(item)

    return schema


# =========================================================
# BUILD CLIENT RESPONSE PROMPT
# =========================================================

def build_client_response_prompt(
    request: ClientResponseRequest,
) -> str:
    """Build the client response integration prompt."""

    brief = request.project_brief.model_dump_json(
        indent=2
    )

    responses = [
        response.model_dump()
        for response in request.responses
    ]

    return f"""
Update the existing project brief using the supplied
client responses.

EXISTING PROJECT BRIEF:
{brief}

SUBMITTED CLIENT RESPONSES:
{json.dumps(responses, indent=2, ensure_ascii=False)}

Analyse every submitted response individually.

Update confirmed requirements only when supported
by the corresponding client answer.

Preserve unanswered and partially resolved questions.

Return the complete updated project brief and
response outcomes.
"""


# =========================================================
# VALIDATE CLIENT RESPONSE RESULT
# =========================================================

def validate_client_response_result(
    result: ClientResponseResult,
    request: ClientResponseRequest,
) -> ClientResponseResult:
    """
    Validate response matching, confirmed requirements
    and supporting evidence.
    """

    original_brief = request.project_brief

    submitted_responses = {
        response.question: response.answer
        for response in request.responses
    }

    returned_questions = [
        outcome.question
        for outcome in result.response_outcomes
    ]

    # Every submitted question must have one outcome.
    if (
        len(returned_questions) != len(submitted_responses)
        or set(returned_questions) != set(submitted_responses)
    ):
        raise ValueError(
            "Response outcomes do not match submitted questions."
        )

    # Validate each outcome.
    for outcome in result.response_outcomes:

        expected_answer = submitted_responses[
            outcome.question
        ]

        if outcome.answer != expected_answer:
            raise ValueError(
                "Returned answer does not match the submitted answer."
            )

        if outcome.status == "resolved":

            if outcome.updated_requirement is None:
                raise ValueError(
                    "Resolved responses must include "
                    "a confirmed requirement."
                )

            evidence = outcome.updated_requirement.evidence

            if not evidence_is_grounded(
                evidence,
                expected_answer
            ):
                raise ValueError(
                    "Confirmed requirement evidence must "
                    "come from the corresponding client answer."
                )

        elif outcome.updated_requirement is not None:

            raise ValueError(
                "Partially resolved or unresolved responses "
                "cannot introduce confirmed requirements."
            )
            # Ensure every resolved client response is reflected
    # in the updated project's confirmed requirements.

    existing_requirement_texts = {
        " ".join(item.text.lower().split())
        for item in result.updated_brief.confirmed_requirements
    }

    for outcome in result.response_outcomes:

        if (
            outcome.status == "resolved"
            and outcome.updated_requirement is not None
        ):

            requirement = outcome.updated_requirement

            requirement_key = " ".join(
                requirement.text.lower().split()
            )

            if requirement_key not in existing_requirement_texts:

                result.updated_brief.confirmed_requirements.append(
                    requirement.model_copy(deep=True)
                )

                existing_requirement_texts.add(
                    requirement_key
                )

    updated_brief = result.updated_brief
        # Preserve all original questions except those fully resolved.
    resolved_questions = {
        " ".join(outcome.question.lower().split())
        for outcome in result.response_outcomes
        if outcome.status == "resolved"
    }

    updated_brief.client_questions = [
        question.model_copy(deep=True)
        for question in original_brief.client_questions
        if " ".join(question.question.lower().split())
        not in resolved_questions
    ]

    # Preserve the original request.
    if (
        updated_brief.original_request
        != original_brief.original_request
    ):
        raise ValueError(
            "The original project request must not be modified."
        )

    # Preserve existing confirmed requirements.
    existing_requirements = {
        item.text
        for item in original_brief.confirmed_requirements
    }

    updated_requirements = {
        item.text
        for item in updated_brief.confirmed_requirements
    }

    if not existing_requirements.issubset(
        updated_requirements
    ):
        raise ValueError(
            "Existing confirmed requirements must be preserved."
        )

    # Every newly confirmed requirement must be supported
    # by a resolved client response.
    supported_new_requirements = {
        outcome.updated_requirement.text
        for outcome in result.response_outcomes
        if (
            outcome.status == "resolved"
            and outcome.updated_requirement is not None
        )
    }

    new_requirements = (
        updated_requirements - existing_requirements
    )

    if not new_requirements.issubset(
        supported_new_requirements
    ):
        raise ValueError(
            "The updated brief contains unsupported "
            "new confirmed requirements."
        )

    return result


# =========================================================
# GEMINI GENERATION
# =========================================================

def generate_client_response_with_gemini(
    model,
    prompt,
):
    """Generate client response integration using Gemini."""

    contents = (
        CLIENT_RESPONSE_SYSTEM_PROMPT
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
                    "response_schema": ClientResponseResult,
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

def generate_client_response_with_groq(prompt):
    """Generate client response integration using Groq."""

    if groq_client is None:
        raise RuntimeError(
            "Groq API key is not configured."
        )

    schema = ClientResponseResult.model_json_schema()

    schema = make_client_response_schema_strict(schema)

    response = groq_client.chat.completions.create(
        model=GROQ_MODEL,
        messages=[
            {
                "role": "system",
                "content": CLIENT_RESPONSE_SYSTEM_PROMPT,
            },
            {
                "role": "user",
                "content": prompt,
            },
        ],
        response_format={
            "type": "json_schema",
            "json_schema": {
                "name": "client_response_result",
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
            "Groq returned an empty client response result."
        )

    return result


# =========================================================
# MAIN CLIENT RESPONSE INTEGRATION
# =========================================================

def integrate_client_responses(
    request: ClientResponseRequest,
) -> ClientResponseResult:
    """
    Integrate client answers into the existing project brief.

    Provider order:
    1. Primary Gemini
    2. Fallback Gemini
    3. Groq
    """

    if not request.responses:
        raise ValueError(
            "At least one client response is required."
        )

    prompt = build_client_response_prompt(request)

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
                "Starting client response integration using %s",
                model,
            )

            response = generate_client_response_with_gemini(
                model,
                prompt,
            )

            if not response.text:
                raise ValueError(
                    "Gemini returned an empty response."
                )

            result = ClientResponseResult.model_validate(
                json.loads(response.text)
            )

            result = validate_client_response_result(
                result,
                request,
            )

            logger.info(
                "Client response integration completed using %s",
                model,
            )

            return result

        except Exception as error:

            logger.warning(
                "Gemini client response integration failed "
                "using %s: %s",
                model,
                error,
            )

            last_error = error

    # -----------------------------------------------------
    # GROQ FALLBACK
    # -----------------------------------------------------

    try:

        logger.info(
            "Attempting client response integration using Groq."
        )

        response_text = generate_client_response_with_groq(
            prompt
        )

        result = ClientResponseResult.model_validate_json(
            response_text
        )

        result = validate_client_response_result(
            result,
            request,
        )

        logger.info(
            "Client response integration completed using Groq."
        )

        return result

    except Exception as error:

        logger.exception(
            "Groq client response integration failed."
        )

        last_error = error

    # -----------------------------------------------------
    # ALL PROVIDERS FAILED
    # -----------------------------------------------------

    raise RuntimeError(
        "Client response integration is temporarily unavailable. "
        "Please try again later."
    ) from last_error