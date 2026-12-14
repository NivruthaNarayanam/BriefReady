from models import ScopeChangeAnalysis, ScopeChangeItem
from services.scope_analyzer import validate_scope_evidence


original_request = "Users should browse products."

updated_request = "Customers should view products."


analysis = ScopeChangeAnalysis(
    added=[],
    modified=[],
    explicitly_removed=[],
    unchanged=[
        ScopeChangeItem(
            original_requirement="Users should browse products.",
            updated_requirement="Customers should view products.",
            original_evidence=[
                "Users should browse products."
            ],
            updated_evidence=[
                "Customers should view products."
            ],
            explanation="Valid paraphrasing."
        )
    ]
)


# Test 1: Valid evidence should be accepted.
try:
    validate_scope_evidence(
        analysis,
        original_request,
        updated_request
    )
    print("TEST 1 PASSED: Valid evidence accepted.")

except ValueError as error:
    print("TEST 1 FAILED:", error)


# Test 2: Fabricated evidence should be rejected.
analysis.unchanged[0].updated_evidence = [
    "Customers can track their orders."
]

try:
    validate_scope_evidence(
        analysis,
        original_request,
        updated_request
    )
    print("TEST 2 FAILED: Fabricated evidence was accepted.")

except ValueError:
    print("TEST 2 PASSED: Fabricated evidence rejected.")
from services.scope_analyzer import validate_no_duplicate_classifications


# Test 3: Duplicate classification should be rejected.

duplicate_analysis = ScopeChangeAnalysis(
    added=[
        ScopeChangeItem(
            original_requirement=None,
            updated_requirement="Users can track orders",
            original_evidence=[],
            updated_evidence=["Users can track orders."],
            explanation="New requirement."
        )
    ],
    modified=[],
    explicitly_removed=[],
    unchanged=[
        ScopeChangeItem(
            original_requirement="Users can track orders",
            updated_requirement="Users can track orders",
            original_evidence=["Users can track orders."],
            updated_evidence=["Users can track orders."],
            explanation="Unchanged requirement."
        )
    ]
)

try:
    validate_no_duplicate_classifications(duplicate_analysis)
    print("TEST 3 FAILED: Duplicate classification was accepted.")

except ValueError:
    print("TEST 3 PASSED: Duplicate classification rejected.")
from unittest.mock import patch
from models import ProjectBrief, ScopeChangeRequest
from services.scope_analyzer import analyze_scope_changes


# Test 4: All AI providers fail.

test_brief = ProjectBrief(
    project_title="Shopping Website",
    summary="An online shopping website.",
    confirmed_requirements=[],
    unclear_wording=[],
    missing_information=[],
    pending_decisions=[],
    original_request="Build a shopping website.",
    deliverables_checklist=[],
    client_questions=[]
)

test_request = ScopeChangeRequest(
    original_request="Build a shopping website.",
    original_brief=test_brief,
    updated_request="Build a shopping website with order tracking."
)

with patch(
    "services.scope_analyzer.generate_scope_with_gemini",
    side_effect=Exception("Gemini unavailable.")
), patch(
    "services.scope_analyzer.generate_scope_with_groq",
    side_effect=Exception("Groq unavailable.")
):

    try:
        analyze_scope_changes(test_request)

        print("TEST 4 FAILED: Expected RuntimeError.")

    except RuntimeError as error:

        if "all available AI providers" in str(error):
            print("TEST 4 PASSED: Provider failures handled safely.")
        else:
            print("TEST 4 FAILED:", error)
# Test: Responsive design must not be accepted
# as unchanged when absent from the updated request.

fake_analysis = ScopeChangeAnalysis(
    unchanged=[
        ScopeChangeItem(
            original_requirement="Responsive design",
            updated_requirement="Responsive design",
            original_evidence=[
                "Develop a responsive online shopping website for handmade products."
            ],
            updated_evidence=[
                "Develop a responsive online shopping website for handmade products."
            ],
            explanation="Unchanged requirement."
        )
    ]
)

try:
    validate_scope_evidence(
        fake_analysis,
        original_request,
        updated_request
    )

    print("FAILED: Invalid unchanged evidence was accepted.")

except ValueError as error:
    print("PASSED: Invalid unchanged evidence rejected.")
    print(error)            