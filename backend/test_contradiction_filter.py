from types import SimpleNamespace

from services.brief_generator import remove_contradictory_confirmed_requirements

shared_evidence = (
    "The platform should support online payments "
    "and provide order tracking."
)

brief = SimpleNamespace(

    contradictions=[
        SimpleNamespace(
            requirement_1="Enable online payments",
            evidence_1=shared_evidence,
            requirement_2="Disable online payments",
            evidence_2="The platform must not process online payments.",
            explanation="Conflicting payment requirements."
        )
    ],

    confirmed_requirements=[
        SimpleNamespace(
            text="Enable online payments",
            evidence=shared_evidence
        ),
        SimpleNamespace(
            text="Provide order tracking",
            evidence=shared_evidence
        ),
        SimpleNamespace(
            text="Allow product browsing",
            evidence="Customers should browse products."
        )
    ]
)


brief = remove_contradictory_confirmed_requirements(brief)


remaining = [
    item.text
    for item in brief.confirmed_requirements
]

print("Remaining requirements:", remaining)

assert "Enable online payments" not in remaining
assert "Provide order tracking" in remaining
assert "Allow product browsing" in remaining

print("\nALL TESTS PASSED!")