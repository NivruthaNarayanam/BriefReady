from services import brief_generator as bg

def fail_gemini(model, contents):
    raise RuntimeError("Simulated Gemini failure")

# Simulate Groq returning a valid response with genuine evidence
def valid_groq(prompt):
    return """
    {
        "project_title": "Photography Website",
        "summary": "A website for a photography business.",
        "confirmed_requirements": [
            {
                "text": "Include a gallery",
                "evidence": "with a gallery",
                "priority": "high"
            },
            {
                "text": "Include contact information",
                "evidence": "contact information",
                "priority": "medium"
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
bg.generate_with_groq = valid_groq

request = (
    "I need a website for my photography business "
    "with a gallery and contact information."
)

try:
    brief = bg.generate_project_brief(request)

    print("VALID EVIDENCE TEST PASSED")
    print("Project title:", brief.project_title)
    print("Confirmed requirements:", len(brief.confirmed_requirements))
    print("Original request preserved:", brief.original_request == request)

except Exception as error:
    print("VALID EVIDENCE TEST FAILED")
    print("Error:", error)