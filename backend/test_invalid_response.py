from services import brief_generator as bg

# Simulate both Gemini providers failing
def fail_gemini(model, contents):
    raise RuntimeError("Simulated Gemini failure")

# Simulate Groq returning invalid JSON
def invalid_groq(prompt):
    return '{"project_title": "Broken Brief"}'

bg.generate_with_retries = fail_gemini
bg.generate_with_groq = invalid_groq

request = (
    "I need a website for my photography business "
    "with a gallery and contact information."
)

try:
    bg.generate_project_brief(request)
    print("ERROR: Invalid response was accepted")

except RuntimeError as error:
    print("INVALID RESPONSE TEST PASSED")
    print("Handled error:", error)