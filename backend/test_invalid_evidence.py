from services import brief_generator as bg

# Simulate both Gemini models failing
def fail_gemini(model, contents):
    raise RuntimeError("Simulated Gemini failure")

# Return valid JSON containing fabricated evidence
def fake_groq(prompt):
    return """
    {
        "project_title": "Photography Website",
        "summary": "A website for a photography business.",
        "confirmed_requirements": [
            {
                "text": "Include online payment functionality",
                "evidence": "The client requires online payment functionality",
                "priority": "high"
            }
        ],
        "unclear_wording": [],
        "missing_information": [],
        "pending_decisions": [],
        "contradictions": [],
        "original_request": "",
        "deliverables_checklist": [],
        "client_questions": []
    }
    """

bg.generate_with_retries = fail_gemini
bg.generate_with_groq = fake_groq

request = (
    "I need a website for my photography business "
    "with a gallery and contact information."
)

try:
    bg.generate_project_brief(request)
    print("ERROR: Fabricated evidence was accepted")

except RuntimeError as error:
    print("INVALID EVIDENCE TEST PASSED")
    print("Handled error:", error)