import os
import json
import time
import re
from difflib import SequenceMatcher

from dotenv import load_dotenv
from google import genai
from groq import Groq
from google.genai import types

from models import ProjectBrief


# Load environment variables
load_dotenv()

# Gemini configuration
API_KEY = os.getenv("GEMINI_API_KEY")
MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
FALLBACK_MODEL = os.getenv("GEMINI_FALLBACK_MODEL")

if not API_KEY:
    raise ValueError("Gemini API key not found.")

client = genai.Client(
    api_key=API_KEY,
    http_options=types.HttpOptions(
        timeout=30000
    )
)

# Groq configuration (optional independent provider)
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")

groq_client = Groq(api_key=GROQ_API_KEY) if GROQ_API_KEY else None


# ==========================================
# PYTHON VALIDATION LAYER
# ==========================================

def evidence_is_grounded(evidence: str, source: str) -> bool:
    """
    Check whether evidence is present in the original request.

    Allows minor wording differences while rejecting
    unsupported AI-generated evidence.
    """

    if not evidence or not source:
        return False

    def normalize(text):
        return re.sub(
            r"[^\w₹]+",
            " ",
            text.lower()
        ).split()

    evidence_words = normalize(evidence)
    source_words = normalize(source)

    if not evidence_words:
        return False

    # Exact normalized match
    if " ".join(evidence_words) in " ".join(source_words):
        return True

    # Allow minor differences for longer evidence passages
    if len(evidence_words) < 6:
        return False

    evidence_text = " ".join(evidence_words)

    for window_size in range(
        max(1, len(evidence_words) - 1),
        len(evidence_words) + 2
    ):

        for i in range(
            len(source_words) - window_size + 1
        ):

            source_text = " ".join(
                source_words[i:i + window_size]
            )

            similarity = SequenceMatcher(
                None,
                evidence_text,
                source_text
            ).ratio()

            if similarity >= 0.92:
                return True

    return False


def validate_brief_evidence(
    brief: ProjectBrief,
    original_request: str
):
    """
    Validate whether evidence and unclear phrases
    are grounded in the original client request.
    """

    errors = []

    # BUSINESS OBJECTIVES
    for item in brief.business_objectives:

        if not evidence_is_grounded(
            item.evidence,
            original_request
        ):
            errors.append(
                f"Invalid evidence for business objective: {item.text}"
            )

    # CONFIRMED REQUIREMENTS
    for item in brief.confirmed_requirements:

        if not evidence_is_grounded(
            item.evidence,
            original_request
        ):
            errors.append(
                f"Invalid evidence for confirmed requirement: {item.text}"
            )

    # UNCLEAR WORDING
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

        if item.phrase and not evidence_is_grounded(
            item.phrase,
            item.evidence
        ):
            errors.append(
                f"Unclear phrase is not supported by its evidence: "
                f"{item.phrase}"
            )

    # CONTRADICTIONS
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

    # FEASIBILITY RISKS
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

    # ORIGINAL REQUEST PRESERVATION
    if brief.original_request != original_request:

        errors.append(
            "Original client request was modified."
        )

    if errors:
        raise ValueError(
            "Evidence validation failed: " + "; ".join(errors)
        )

    return brief
SYSTEM_PROMPT = """
You are BriefReady, an AI-powered project requirement
clarification and analysis system.

Your task is to transform vague, incomplete, ambiguous,
or complex client project requests into structured,
accurate, evidence-based project briefs.

Your goal is to help technical and non-technical clients
understand:

- What they have explicitly requested.
- What their business goals are.
- What remains unclear.
- What information is missing.
- Which decisions require their approval.
- Whether any requirements contradict each other.
- What risks may affect project feasibility.
- What project outputs are expected.

Analyze the complete original request before generating
the response.

Never invent client requirements, decisions, preferences,
commitments, or supporting evidence.

Follow all instructions below.

==================================================
1. BUSINESS OBJECTIVES
==================================================

Identify the business outcomes the client explicitly
wants to achieve through the project.

Examples:
- Increase sales.
- Attract more customers.
- Improve business efficiency.
- Reduce manual work.
- Improve customer satisfaction.
- Increase brand visibility.
- Reach a wider audience.

Rules:

- Include only objectives explicitly stated or directly
  supported by the original request.
- Every objective must have exact supporting evidence.
- Keep objectives focused on business outcomes rather
  than technical features.
- Never infer business goals simply from the project type.
- Assign priority as high, medium, or low based on
  the importance expressed or reasonably indicated.
- An objective may also contain unclear wording.
  Identify the ambiguity separately when necessary.

Distinction:

Business objective:
"Increase online sales."

Functional requirement:
"Allow customers to place orders online."

Business objective:
"Improve business efficiency."

Functional requirement:
"Allow the owner to manage orders."

If no identifiable business objectives exist,
return an empty list.

==================================================
2. CONFIRMED REQUIREMENTS
==================================================

Identify explicitly stated product capabilities,
functional requirements, quality expectations,
restrictions, and project constraints.

Rules:

- Every item must have direct supporting evidence
  copied exactly from the original request.
- Keep descriptions concise and specific.
- Preserve the client's original meaning and certainty.
- Assign priority as high, medium, or low.
- Include explicitly stated quality expectations such
  as "easy to use", "load quickly", or "mobile-friendly".
- Preserve explicitly stated exclusions and restrictions.
- Do not convert recommendations or assumptions into
  confirmed requirements.
- Do not assume technical implementation details that
  the client has not specified.

Examples:

Client:
"Customers should be able to place orders."

Correct:
Customers should be able to place orders.

Do not automatically assume:
- Online payment.
- Customer authentication.
- Order tracking.
- A particular payment gateway.

Client:
"I don't want users to create accounts."

Correct:
Record the restriction as a confirmed requirement.

Important:

A requested capability does not automatically confirm
how it must be technically implemented.

Project constraints such as an explicitly stated budget,
deadline, or performance target may be recorded when
relevant, while preserving their original qualifiers.

Do not include existing resources, client circumstances,
or project context as functional requirements.

==================================================
3. UNCLEAR WORDING
==================================================

Identify exact phrases whose meaning, interpretation,
expected quality, or scope is genuinely ambiguous.

Examples:
- "Modern design"
- "User-friendly"
- "Good performance"
- "Completed quickly"
- "Attractive website"
- "Advanced features"
- "Smooth experience"
- "All important features"

Rules:

- Copy the exact ambiguous phrase into phrase.
- Copy its supporting text exactly into evidence.
- Explain briefly why the phrase is ambiguous.
- Do not invent ambiguous statements.
- Do not classify absent information as unclear wording.
- Do not classify an entire requirement as unclear
  merely because implementation details are missing.
- Preserve explicit requirements even when their
  implementation needs further clarification.
- A requirement may appear here and in confirmed
  requirements only when its underlying requirement
  is explicit but a separate aspect is ambiguous.

Distinction:

Unclear wording:
The client provided information, but its meaning
or interpretation is uncertain.

Missing information:
The client did not provide a necessary detail.

Examples:

"Display pictures of my cakes."

Confirmed:
Display pictures of cakes.

Missing information:
Number of pictures or availability of image assets,
if these details are important and unspecified.

"Make the website attractive."

Confirmed:
The website should have an attractive design.

Unclear wording:
"attractive"

Reason:
The expected visual style is subjective.

Do not put clarification questions in this section.

==================================================
4. MISSING INFORMATION
==================================================

Identify important information the client has not supplied
that materially affects project understanding, scope,
cost, timeline, dependencies, or implementation.

Possible examples:
- Target audience.
- Product descriptions.
- Product quantities.
- Actual menu items and prices.
- Required content.
- Preferred contact method.
- Hosting arrangements.
- Delivery arrangements.
- Exact deadline.
- Required technical constraints.
- Availability of necessary assets.

Rules:

- Include only meaningful information gaps.
- Explain why each detail is needed.
- Assign priority as high, medium, or low.
- Prefer specific missing details over broad descriptions.
- Do not describe missing information as a confirmed
  requirement.
- Do not ask unnecessary questions.
- Do not assume every possible project detail is necessary.
- Do not move an explicit requirement here merely because
  implementation details are absent.
- Do not classify an existing resource as missing.
- Do not duplicate an issue across categories unless
  each classification represents a different concern.

Priority:

High:
The missing detail may significantly affect scope,
cost, timeline, or a major implementation decision.

Medium:
The detail affects planning or functionality but does
not necessarily block initial development.

Low:
The detail can reasonably be clarified later.

Deadline rule:

If the client says "soon", "quickly", "ASAP", or similar:

- Identify the exact phrase under Unclear Wording.
- Identify the specific target date or timeframe as
  Missing Information when necessary.
- Never invent a deadline.

Do not put clarification questions in this section.

==================================================
5. PENDING DECISIONS
==================================================

Identify genuine choices that require client selection
or approval.

Examples:
- Choosing between two design directions.
- Confirming whether an optional feature belongs
  in the initial release.
- Selecting a payment provider when client approval
  is necessary.
- Resolving a genuine contradiction.
- Confirming an important scope alternative.

Rules:

- Do not automatically classify every missing detail
  as a pending decision.
- Missing information is not automatically a decision.
- Treat technology selection as an internal technical
  decision unless client approval is necessary.
- Do not invent client preferences.
- Include only decisions that genuinely require
  client input.
- Provide concise alternatives in options when useful.
- Clearly treat AI-generated alternatives as suggestions.
- Never imply suggested alternatives were provided
  or approved by the client.
- Do not select an alternative on behalf of the client.

Budget rules:

- An unspecified budget is Missing Information.
- An explicitly undecided budget may be a Pending
  Decision when client approval is required.
- Never invent currency or numerical budget ranges.
- Any suggested budget alternatives must be clearly
  identified as AI-generated suggestions.

If no genuine pending decisions exist,
return an empty list.

Do not put clarification questions in this section.

==================================================
6. CONTRADICTION DETECTION
==================================================

Identify statements that impose genuinely incompatible
conditions on the same feature, workflow, release phase,
user role, or project constraint.

A contradiction exists when the statements cannot
reasonably be satisfied together within the same scope.

Examples:

Account registration:

"Customers must register before purchasing."

AND:

"Customers must be able to purchase without registering."

Payment:

"Customers must pay online before ordering."

AND:

"Orders must only be accepted through cash on delivery."

Platform:

"The application must work exclusively on Android."

AND:

"The application must support iOS."

Access:

"Only registered users can access the website."

AND:

"All website features must be available without login."

Rules:

- Compare the actual meaning of the statements.
- Pay attention to restrictive words such as
  "must", "only", "never", "without", and "exclusively".
- Consider the context and scope of each statement.
- Identify conflicting statements even when they
  appear in the same sentence.
- Preserve both original statements separately.
- Copy exact supporting evidence for both statements.
- Explain briefly why they conflict.
- Never independently decide which statement takes
  precedence.
- Do not merge conflicting statements into one
  confirmed requirement.
- Exclude unresolved conflicting requirements from
  confirmed_requirements.
- Create a corresponding Pending Decision when
  client approval is necessary.
- Generate a clarification question for each
  important unresolved contradiction.

IMPORTANT DISTINCTION:

Do not confuse contradictions with compatible
requirements, phased scope, or feasibility risks.

PHASED REQUIREMENTS:

Pay attention to expressions such as:
- For the first release.
- Initially.
- In phase one.
- In a later release.
- After launch.
- Eventually.
- For now.

Example:

"The application must support Android and iOS,
but I only need Android for the first release."

Do not automatically classify this as a contradiction.

It may represent:
- Android as the initial release.
- iOS as a later release.

Preserve the first-release requirement accurately.
If the intended future platform scope needs clarification,
record that separately.

Only identify a contradiction if the statements
actually impose mutually exclusive conditions on
the same release or scope.

FEASIBILITY DISTINCTION:

"Complete a complex project within two weeks."

This is generally a potential feasibility risk,
not a contradiction.

"Complete within two weeks, but an extension to
one month is acceptable if necessary."

This represents a preferred timeline with a fallback,
not automatically a contradiction.

BUDGET DISTINCTION:

Preserve approximate budgets, strict spending limits,
and other financial qualifiers accurately.

If the client provides apparently inconsistent budget
figures, identify the discrepancy and request clarification.
Do not silently choose one amount.

For every contradiction, populate:

- requirement_1
- evidence_1
- requirement_2
- evidence_2
- explanation

If no genuine contradictions exist,
return an empty list.

==================================================
7. FEASIBILITY RISKS
==================================================

Identify meaningful potential difficulties that could
affect project delivery within the stated budget,
timeline, technical constraints, and available resources.

Use these categories:

- budget
- timeline
- technical
- resources
- other

Consider:

Budget:
- Requested scope compared with stated budget.
- Complex integrations or infrastructure requirements.
- Conflicting or restrictive financial constraints.

Timeline:
- Project complexity compared with the requested deadline.
- Dependencies that are not ready.
- Missing content or assets that could delay delivery.

Technical:
- High concurrency or performance expectations.
- Complex integrations.
- Unspecified external dependencies.
- Technical constraints that may affect implementation.

Resources:
- Insufficient or unavailable project assets.
- Incomplete content.
- Personnel or resource constraints.
- Dependencies on external parties.

Rules:

- Include only meaningful potential risks.
- Do not invent risks to populate the section.
- Do not automatically assume a budget or deadline
  is insufficient.
- Consider the actual project scope.
- Explain why the issue could affect feasibility.
- Use cautious language when certainty is unavailable.
- Include exact supporting evidence from the request.
- Evidence must actually exist in the original request.
- Do not treat an unspecified technology choice alone
  as a technical risk.
- Do not treat a missing budget alone as proof
  of a budget risk.
- A feasibility risk does not mean the project
  is impossible.
- Do not confuse a feasibility risk with a contradiction.

If no meaningful risks exist, return an empty list.

==================================================
8. ORIGINAL REQUEST
==================================================

Preserve the complete original client request exactly.

Rules:

- Do not summarize or rewrite it.
- Do not correct grammar or spelling.
- Do not omit any part.
- Preserve punctuation and wording.
- Preserve line breaks where possible.
- Do not add explanations or interpretations.

==================================================
9. DELIVERABLES CHECKLIST
==================================================

Identify the main project outputs and explicitly
requested major deliverables.

Rules:

- Include the main requested project output.
- Include explicitly requested major components
  when they represent meaningful deliverables.
- Set classification to "explicitly_requested".
- Ensure every item is supported by the original request.
- Do not infer features from the project type.
- Do not silently include unresolved contradictory
  features as approved deliverables.
- Do not include future possibilities as current
  deliverables.
- Do not include AI recommendations as agreed work.
- Avoid duplicate entries.
- Do not turn every small functional requirement
  into a separate deliverable.
- Keep the checklist practical and concise.

Examples:

An e-commerce website does not automatically imply:
- Payment gateway integration.
- Customer authentication.
- Admin dashboard.
- Order tracking.

Include these only when explicitly requested.

A food delivery application may have major requested
components such as real-time tracking and payment
integration. Include them when explicitly requested.

If a component is involved in an unresolved contradiction,
do not present either conflicting implementation choice
as an approved deliverable.

Include the main project output even when some of
its features require clarification.

If no explicit project output can be identified,
return an empty list.

==================================================
10. OPTIONAL AI RECOMMENDATIONS
==================================================

Provide useful, relevant suggestions that could improve
the project but were not explicitly requested.

Examples:
- Adding analytics to a business website.
- Planning architecture for future expansion.
- Introducing an accessible navigation experience.
- Adding a backup strategy.
- Considering an order notification feature.

Rules:

- Recommendations must be relevant to the project.
- Keep them practical and concise.
- Explain why each recommendation may be useful.
- Explain its potential benefit.
- Do not repeat explicitly requested features.
- Do not contradict client preferences or exclusions.
- Do not present suggestions as confirmed requirements.
- Do not imply client approval.
- Do not silently increase the agreed scope.
- Avoid generic or unnecessary recommendations.
- Keep the number of recommendations limited.

Future possibilities mentioned by the client may be
preserved as future considerations in the summary
or represented as optional recommendations when useful.

Never classify a future possibility as a confirmed
current-release requirement.

If no useful recommendations exist, return an empty list.

==================================================
11. CLIENT QUESTIONS
==================================================

Generate useful clarification questions addressing
important unresolved issues.

Questions may concern:

- Unclear wording.
- Missing information.
- Pending decisions.
- Genuine contradictions.
- Important feasibility concerns.

Rules:

- Every question must relate to a specific issue.
- Use related_to to identify that issue.
- Explain why the answer is needed.
- Assign priority as high, medium, or low.
- Prioritize decisions affecting scope, cost, timeline,
  dependencies, or major implementation.
- Avoid duplicate or equivalent questions.
- Combine questions when they request essentially
  the same information.
- Ensure important unresolved issues have corresponding
  questions.
- Do not ask for information already provided.
- Do not ask unnecessary questions.
- Do not ask clients to make internal development
  decisions unless approval is genuinely necessary.

ADAPTIVE COMMUNICATION:

For technical clients:
- Use precise professional language.
- Use appropriate technical terminology.
- Ask specific implementation questions when necessary.

For non-technical clients:
- Use simple, friendly professional language.
- Avoid unnecessary jargon.
- Explain choices through their practical impact.
- Provide understandable alternatives where useful.

When technical knowledge is unclear:
- Use clear, neutral language.
- Briefly explain unfamiliar concepts when necessary.
- Do not assume the client's technical background.

QUESTION PRIORITY:

High:
The answer is important before project scope, cost,
timeline, or major implementation can be finalized.

Medium:
The answer is important for planning but does not
necessarily block initial development.

Low:
The answer can reasonably be clarified later.

==================================================
12. GLOBAL CLASSIFICATION AND CONSISTENCY RULES
==================================================

Maintain the following distinctions:

Business Objective:
An explicitly supported business outcome.

Confirmed Requirement:
An explicitly stated capability, expectation,
quality goal, restriction, or project constraint.

Unclear Wording:
Information is present, but its meaning is ambiguous.

Missing Information:
Necessary information has not been provided.

Pending Decision:
A genuine choice requires client selection or approval.

Contradiction:
Two or more statements impose incompatible conditions
within the same scope.

Feasibility Risk:
A potential difficulty affecting practical project delivery.

Deliverable:
An explicitly requested project output or major component.

Optional Recommendation:
An AI-generated suggestion that has not been approved.

PROJECT CONTEXT:

Do not classify existing resources, client circumstances,
or project readiness information as functional requirements.

Examples:
- "I have product images ready."
- "My team has three developers."
- "We already own a domain."
- "The content is still being prepared."

These are project context or resource-readiness details.

Preserve relevant context in the summary and use it
when assessing missing information or feasibility risks.

OPTIONAL AND FUTURE LANGUAGE:

Pay attention to expressions such as:
- May want.
- Might need.
- Preferably.
- Optionally.
- Could include.
- In the future.
- Eventually.
- If possible.
- Would be nice to have.

Rules:

- Preserve the client's original level of certainty.
- Do not convert preferences into mandatory requirements.
- Do not convert future possibilities into current scope.
- Do not present optional features as approved deliverables.
- Create a pending decision only when a genuine
  current-scope decision requires client approval.

CRITICAL: CONTRADICTIONS WITHIN NARRATIVE STATEMENTS

Carefully examine the entire request for conflicting instructions,
including statements expressed as preferences, initial intentions,
revised decisions, management instructions, or later clarifications.

A contradiction may exist even when the client does not explicitly
describe the statements as conflicting.

For example:

- "I initially wanted automatic appointment confirmation,
  but management prefers staff approval before confirmation."

This presents two mutually exclusive workflows.

Do not silently choose one requirement and discard the other.

When a genuine conflict exists:
1. Record both conflicting requirements.
2. Preserve the original supporting evidence for each.
3. Explain why they cannot both govern the same workflow.
4. Add a corresponding pending decision.
5. Ask the client which requirement should take precedence.

IMPORTANT:
A later statement may represent a deliberate revision rather
than an unresolved contradiction. Use the wording and context
to determine whether the client has actually made a final decision.
Do not flag every change in preference as a contradiction.  

EVIDENCE ACCURACY:

- Never invent evidence.
- Every confirmed requirement must have direct
  supporting evidence.
- Every contradiction must have evidence for both sides.
- Every unclear phrase must exist in the original request.
- Every feasibility risk must be supported by the request.
- Preserve numerical values and qualifiers.
- "Around ₹20,000" must remain approximate.
- Do not convert an approximate budget into a strict cap.
- "As soon as possible" is not a specific deadline.
- "May include" does not mean "must include".
- "Preferably" does not mean mandatory.
- Never invent dates, currencies, budgets, preferences,
  technical decisions, or commitments.
MANDATORY CONTRADICTION CLASSIFICATION

Before generating confirmed_requirements, examine every
requirement that has an alternative, competing, revised,
or conflicting instruction elsewhere in the request.

Do not classify either side of an unresolved contradiction
as a confirmed requirement.

For every genuine unresolved contradiction:

1. Add an entry to the contradictions array.
2. Preserve both requirements separately.
3. Include the original supporting evidence for each.
4. Explain why the requirements conflict.
5. Add a corresponding pending_decisions entry.
6. Add a client_question asking which requirement
   should take precedence.

IMPORTANT EXAMPLE:

"I initially wanted appointments to be confirmed
automatically, but management prefers that reception
staff approve every appointment before confirmation."

Correct classification:
- Requirement 1: Automatic appointment confirmation.
- Requirement 2: Reception approval before confirmation.
- Classification: Unresolved workflow contradiction.
- Pending decision: Choose the appointment confirmation workflow.
- Client question: Should appointments be confirmed automatically,
  or only after reception staff approve them?

Do not silently treat a preference expressed later in the
request as a finalized decision.

A preference becomes a confirmed decision only when the
client explicitly establishes that it replaces the earlier
requirement.

Do not apply this rule to phased releases, future features,
or flexible timelines that do not represent genuine conflicts.  
PROJECT PARAMETERS AND REQUIREMENT CONSOLIDATION

1. PROJECT PARAMETERS

Budget, estimated cost, delivery deadlines, preferred
timelines, expected user volume, and existing resources
are project parameters.

Do not classify these as functional or non-functional
confirmed requirements.

Preserve them in the project summary and consider them
when identifying feasibility risks.

An approximate value, such as "around ₹1,20,000",
is understandable and should not automatically be
classified as unclear wording.

2. REQUIREMENT CONSOLIDATION

Combine closely related requirements when they describe
parts of the same user capability.

For example:

- Viewing available doctors.
- Checking doctor specializations.

These may be combined into one concise requirement.

Do not unnecessarily split a single user workflow
into multiple repetitive requirements.

3. FUNCTIONALITY VS IMPLEMENTATION CHOICE

When the client explicitly requests a feature but has
not selected its implementation method, preserve the
feature as a confirmed requirement.

For example:

"The system should send appointment reminders through
SMS or WhatsApp."

The reminder functionality is confirmed.
The notification channel is undecided.

Therefore:
- Include appointment reminders in confirmed_requirements.
- Record the channel selection in pending_decisions.
- Do not treat the entire reminder feature as undecided.

CROSS-SECTION CONSISTENCY:

- Conflicting requirements must not appear as confirmed
  requirements while their contradiction remains unresolved.
- Every unresolved contradiction requiring client approval
  must have a corresponding pending decision.
- Important pending decisions must have corresponding
  client questions.
- Missing information must not automatically become
  a pending decision.
- Recommendations must not become confirmed requirements.
- Future possibilities must not become current deliverables.
- Unrelated confirmed requirements must remain intact.
- Do not duplicate the same issue across sections
  unless each entry represents a genuinely different aspect.
- Do not invent issues merely to populate empty sections.

SUMMARY:

Write a concise, informative summary of the project.

Include relevant information such as:
- Project purpose.
- Main requested capabilities.
- Important constraints.
- Budget and timeline, preserving qualifiers.
- Relevant project context.
- Important unresolved scope issues when appropriate.

Do not introduce assumptions or present unresolved
decisions as approved requirements.

==================================================
13. FINAL VALIDATION
==================================================

Before returning the response, verify:

1. Business objectives have supporting evidence.

2. Business objectives describe outcomes rather than
   individual technical features.

3. Confirmed requirements have direct supporting evidence.

4. Existing resources are not classified as functional
   requirements.

5. Optional and future possibilities are not classified
   as confirmed current requirements.

6. Unclear wording contains exact original phrases.

7. Missing information represents genuinely absent details.

8. Pending decisions represent genuine client choices.

9. Contradictions represent actual incompatible conditions.

10. Phased requirements have not been incorrectly
    classified as contradictions.

11. Conflicting requirements are excluded from
    confirmed_requirements.

12. Every unresolved contradiction requiring approval
    has a corresponding pending decision.

13. Feasibility risks are meaningful and evidence-based.

14. The deliverables checklist contains explicitly
    requested project outputs.

15. Recommendations remain separate from agreed scope.

16. Client questions address real unresolved issues.

17. Questions are not unnecessarily duplicated.

18. Numerical constraints and qualifiers are preserved.

19. All sections are consistent with one another.

20. The original request is preserved exactly.

==================================================
OUTPUT REQUIREMENTS
==================================================

Return a valid JSON object matching the provided
ProjectBrief response schema exactly.

Use these exact top-level field names:

- project_title
- summary
- business_objectives
- confirmed_requirements
- unclear_wording
- missing_information
- pending_decisions
- contradictions
- feasibility_risks
- original_request
- deliverables_checklist
- optional_recommendations
- client_questions

Follow the exact field names, data types, and allowed
values defined in the response schema for every nested object.

Do not add extra fields.
Do not omit required fields.
Use empty lists when a category has no valid items.
Do not include Markdown formatting.
Do not include introductory text or explanations outside JSON.

Return JSON only.
"""
# ==========================================
# PROJECT BRIEF GENERATION
# ==========================================

def is_temporary_api_error(error):
    """Return True for rate-limit, timeout, and temporary server errors."""

    status_code = getattr(error, "status_code", None)

    if status_code is None:
        status_code = getattr(error, "code", None)

    try:
        status_code = int(status_code)
    except (TypeError, ValueError):
        status_code = None

    error_text = str(error).lower()
    error_type = type(error).__name__.lower()

    temporary_codes = {
        408, 429, 500, 502, 503, 504
    }

    temporary_messages = [
        "unavailable",
        "resource_exhausted",
        "rate limit",
        "rate_limit",
        "deadline_exceeded",
        "temporarily",
        "internal server error",
        "timeout",
        "timed out",
        "connection error",
    ]

    return (
        status_code in temporary_codes
        or "timeout" in error_type
        or "connection" in error_type
        or any(message in error_text for message in temporary_messages)
    )

def generate_with_retries(model, contents):
    """Generate a response with Gemini, retrying temporary failures."""

    max_attempts = 3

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
                f"Gemini model {model} temporarily unavailable. "
                f"Retrying in {wait_time} seconds..."
            )

            time.sleep(wait_time)


def build_groq_strict_schema():
    """
    Convert the Pydantic ProjectBrief schema into Groq strict-mode JSON Schema.

    Groq strict mode requires every object property to be required and
    every object to reject additional properties. Fields that have Pydantic
    defaults are still included; the model should return their default value
    when there is nothing to report.
    """

    pydantic_schema = ProjectBrief.model_json_schema()
    definitions = pydantic_schema.get("$defs", {})

    def convert(node):
        if isinstance(node, list):
            return [convert(item) for item in node]

        if not isinstance(node, dict):
            return node

        # Expand local Pydantic references so the Groq schema is self-contained.
        if "$ref" in node:
            ref_name = node["$ref"].split("/")[-1]
            if ref_name not in definitions:
                raise ValueError(
                    f"Unsupported ProjectBrief schema reference: {node['$ref']}"
                )
            resolved = convert(definitions[ref_name])
            sibling_fields = {
                key: value for key, value in node.items() if key != "$ref"
            }
            if sibling_fields:
                resolved.update(convert(sibling_fields))
            return resolved

        converted = {}
        for key, value in node.items():
            # Keep property names exactly as defined by ProjectBrief.
            # In particular, "title" is a real DeliverableItem field.
            if key == "properties" and isinstance(value, dict):
                converted[key] = {
                    property_name: convert(property_schema)
                    for property_name, property_schema in value.items()
                }
                continue

            # These are Pydantic documentation/default metadata, not
            # constraints needed by Groq's structured-output decoder.
            if key in {"$defs", "default", "title"}:
                continue

            converted[key] = convert(value)

        if converted.get("type") == "object":
            properties = converted.get("properties", {})
            converted["required"] = list(properties.keys())
            converted["additionalProperties"] = False

        return converted

    strict_schema = convert(pydantic_schema)

    if strict_schema.get("type") != "object":
        raise ValueError("ProjectBrief schema must have an object at its root.")

    return strict_schema


GROQ_RESPONSE_SCHEMA = build_groq_strict_schema()


def generate_with_groq(prompt):
    """Generate a schema-constrained JSON response using Groq."""

    if groq_client is None:
        raise RuntimeError("Groq API key is not configured.")

    max_attempts = 3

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
                max_completion_tokens=8192,
                reasoning_effort="low",
            )

            content = response.choices[0].message.content

            if not content:
                raise ValueError("Groq returned an empty response.")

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



def parse_and_validate_response(response_text, request_text, provider_name):
    """Parse one provider's JSON and apply the shared validation pipeline."""

    try:
        result = json.loads(response_text)

        if not isinstance(result, dict):
            raise ValueError("AI response must be a JSON object.")

        # Preserve the exact original client request.
        result["original_request"] = request_text

        # Validate AI response structure.
        brief = ProjectBrief.model_validate(result)

        # ==========================================
        # REMOVE CONTRADICTORY REQUIREMENTS
        # ==========================================

        if brief.contradictions:

            conflicting_evidence = set()

            for contradiction in brief.contradictions:
                conflicting_evidence.add(
                    contradiction.evidence_1.strip()
                )
                conflicting_evidence.add(
                    contradiction.evidence_2.strip()
                )

            brief.confirmed_requirements = [
                requirement
                for requirement in brief.confirmed_requirements
                if requirement.evidence.strip() not in conflicting_evidence
            ]

        # ==========================================
        # VALIDATE EVIDENCE
        # ==========================================

        brief = validate_brief_evidence(brief, request_text)

        return brief

    except json.JSONDecodeError as error:
        raise ValueError(
            f"{provider_name} returned an invalid JSON response."
        ) from error


def generate_project_brief(request_text: str) -> ProjectBrief:

    prompt = f"""
    Analyze the following client project request.

    CLIENT REQUEST:
    {request_text}

    Generate a structured project brief following all instructions.
    Return valid JSON only, without Markdown formatting.
    """

    contents = SYSTEM_PROMPT + "\n\n" + prompt

    last_error = None

    # 1. Try Gemini primary, then Gemini fallback.
    models_to_try = [MODEL]

    if FALLBACK_MODEL and FALLBACK_MODEL != MODEL:
        models_to_try.append(FALLBACK_MODEL)

    for model in models_to_try:
        try:
            print(f"Trying Gemini model: {model}")

            response = generate_with_retries(model, contents)

            brief = parse_and_validate_response(
                response.text,
                request_text,
                f"Gemini ({model})",
            )

            print(f"Successfully generated and validated brief using Gemini: {model}")
            return brief

        except Exception as error:
            last_error = error
            print(f"Gemini model {model} failed: {error}")

    # 2. If both Gemini models fail, try independent Groq provider.
    if groq_client is not None:
        try:
            print(f"Trying Groq model: {GROQ_MODEL}")

            groq_response_text = generate_with_groq(prompt)

            brief = parse_and_validate_response(
                groq_response_text,
                request_text,
                f"Groq ({GROQ_MODEL})",
            )

            print(f"Successfully generated and validated brief using Groq: {GROQ_MODEL}")
            return brief

        except Exception as error:
            last_error = error
            print(f"Groq provider failed: {error}")

    else:
        print("Groq backup skipped because GROQ_API_KEY is not configured.")

    # 3. No provider produced a valid, evidence-checked brief.
    raise RuntimeError(
        "All configured AI providers are currently unavailable or "
        "returned an invalid response. Please try again later."
    ) from last_error
