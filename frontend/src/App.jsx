import { useState } from "react";
import "./App.css";


const ANALYSIS_STEPS = [
  {
    number: "01",
    title: "Overview",
    subtitle: "Understand the project",
  },
  {
    number: "02",
    title: "Requirements",
    subtitle: "Review what is known",
  },
  {
    number: "03",
    title: "Planning",
    subtitle: "Identify what is needed",
  },
  {
    number: "04",
    title: "Questions",
    subtitle: "Clarify with the client",
  },
];


// ========================================
// MAIN APPLICATION
// ========================================

function App() {
  const [requestText, setRequestText] = useState("");
  const [brief, setBrief] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [copied, setCopied] = useState(false);
  const [activeStep, setActiveStep] = useState(0);


  // ========================================
  // UPDATE FUNCTIONS
  // ========================================

  const updateBriefField = (field, value) => {
    setBrief((previous) => ({
      ...previous,
      [field]: value,
    }));
  };


  const updateArrayItem = (field, index, key, value) => {
    setBrief((previous) => ({
      ...previous,
      [field]: (previous[field] || []).map((item, i) =>
        i === index ? { ...item, [key]: value } : item
      ),
    }));
  };


  // ========================================
  // GENERATE PROJECT BRIEF
  // ========================================

  const generateBrief = async () => {
    const trimmedRequest = requestText.trim();

    if (!trimmedRequest) {
      setError("Please enter your project requirements.");
      return;
    }

    if (trimmedRequest.length < 20) {
      setError(
        "Please provide at least 20 characters describing your project."
      );
      return;
    }

    if (trimmedRequest.length > 12000) {
      setError("Your project request cannot exceed 12,000 characters.");
      return;
    }

    setLoading(true);
    setError("");
    setBrief(null);

    try {
      const response = await fetch(
        `${import.meta.env.VITE_API_URL}/generate-brief`,
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            request_text: trimmedRequest,
          }),
        }
      );

      const data = await response.json();

      if (!response.ok) {
        let message = "Something went wrong. Please try again.";

        if (response.status === 422) {
          message =
            typeof data.detail === "string"
              ? data.detail
              : data.detail?.message ||
                data.detail?.[0]?.msg ||
                "Please check your project request and try again.";
        } else if (response.status === 503) {
          message =
            data.detail?.message ||
            "Our AI service is temporarily unavailable. Please try again shortly.";
        } else if (response.status === 500) {
          message =
            data.detail?.message ||
            "Something went wrong on our server. Please try again.";
        }

        throw new Error(message);
      }

      setBrief(data);
      setActiveStep(0);

      setTimeout(() => {
        document.getElementById("results")?.scrollIntoView({
          behavior: "smooth",
          block: "start",
        });
      }, 150);

    } catch (err) {
      if (err instanceof TypeError) {
        setError(
          "Unable to connect to BriefReady. Please check whether the backend is running."
        );
      } else {
        setError(err.message);
      }
    } finally {
      setLoading(false);
    }
  };


  // ========================================
  // CREATE EXPORTABLE BRIEF
  // ========================================

  const getBriefText = () => {
    if (!brief) return "";

    const formatItems = (
      items,
      formatter,
      emptyMessage = "None identified."
    ) =>
      (items || []).map(formatter).join("\n\n") || emptyMessage;

    return `
BRIEFREADY - PROJECT BRIEF

PROJECT TITLE
${brief.project_title}

PROJECT SUMMARY
${brief.summary}


========================================
BUSINESS OBJECTIVES
========================================

${formatItems(
  brief.business_objectives,
  (item) =>
    `- ${item.text}\n  Evidence: ${item.evidence}\n  Priority: ${item.priority}`
)}


========================================
CONFIRMED REQUIREMENTS
========================================

${formatItems(
  brief.confirmed_requirements,
  (item) =>
    `- ${item.text}\n  Evidence: ${item.evidence}\n  Priority: ${item.priority}`
)}


========================================
UNCLEAR WORDING
========================================

${formatItems(
  brief.unclear_wording,
  (item) =>
    `- ${item.phrase}\n  Evidence: ${item.evidence}\n  Explanation: ${item.why_unclear}`
)}


========================================
DETECTED CONTRADICTIONS
========================================

${formatItems(
  brief.contradictions,
  (item) =>
    `- Requirement 1: ${item.requirement_1}\n  Evidence: ${item.evidence_1}\n  Requirement 2: ${item.requirement_2}\n  Evidence: ${item.evidence_2}\n  Explanation: ${item.explanation}`,
  "No contradictions identified."
)}


========================================
MISSING INFORMATION
========================================

${formatItems(
  brief.missing_information,
  (item) =>
    `- ${item.topic}\n  Why needed: ${item.why_needed}\n  Priority: ${item.priority}`
)}


========================================
PENDING DECISIONS
========================================

${formatItems(
  brief.pending_decisions,
  (item) =>
    `- ${item.topic}\n  Why needed: ${item.why_needed}\n  Options: ${(item.options || []).join(", ")}`
)}


========================================
FEASIBILITY RISKS
========================================

${formatItems(
  brief.feasibility_risks,
  (item) =>
    `- Category: ${item.category}\n  Risk: ${item.risk}\n  Explanation: ${item.explanation}\n  Evidence: ${(item.evidence || []).join("; ")}`,
  "No significant feasibility risks identified."
)}


========================================
DELIVERABLES CHECKLIST
========================================

${formatItems(
  brief.deliverables_checklist,
  (item) =>
    `- ${item.title}\n  Description: ${item.description}\n  Classification: ${item.classification}`
)}


========================================
OPTIONAL AI RECOMMENDATIONS
========================================

${formatItems(
  brief.optional_recommendations,
  (item) =>
    `- ${item.title}\n  Reason: ${item.reason}\n  Potential benefit: ${item.potential_benefit}`,
  "No optional recommendations."
)}


========================================
QUESTIONS FOR THE CLIENT
========================================

${formatItems(
  (brief.client_questions || []).map((item, index) => ({
    ...item,
    number: index + 1,
  })),
  (item) =>
    `${item.number}. ${item.question}\n   Reason: ${item.reason}\n   Related to: ${item.related_to || "General"}\n   Priority: ${item.priority}`
)}


========================================
ORIGINAL CLIENT REQUEST
========================================

${brief.original_request}
`;
  };


  // ========================================
  // COPY BRIEF
  // ========================================

  const copyBrief = async () => {
    try {
      await navigator.clipboard.writeText(getBriefText());

      setCopied(true);

      setTimeout(() => {
        setCopied(false);
      }, 2000);

    } catch {
      alert(
        "Unable to copy. Please check browser clipboard permissions."
      );
    }
  };


  // ========================================
  // DOWNLOAD BRIEF
  // ========================================

  const downloadBrief = () => {
    const blob = new Blob([getBriefText()], {
      type: "text/plain;charset=utf-8",
    });

    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");

    link.href = url;
    link.download = "BriefReady_Project_Brief.txt";

    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);

    setTimeout(() => URL.revokeObjectURL(url), 1000);
  };


  // ========================================
  // START NEW ANALYSIS
  // ========================================

  const startNewBrief = () => {
    setBrief(null);
    setRequestText("");
    setError("");
    setCopied(false);
    setActiveStep(0);

    window.scrollTo({
      top: 0,
      behavior: "smooth",
    });
  };


  // ========================================
  // ANALYSIS STATISTICS
  // ========================================

  const categories = [
    {
      label: "Confirmed",
      description: "Explicitly requested",
      count: brief?.confirmed_requirements?.length || 0,
      color: "green",
    },
    {
      label: "Unclear",
      description: "Needs clarification",
      count: brief?.unclear_wording?.length || 0,
      color: "amber",
    },
    {
      label: "Missing",
      description: "Information needed",
      count: brief?.missing_information?.length || 0,
      color: "orange",
    },
    {
      label: "Decisions",
      description: "Client choices pending",
      count: brief?.pending_decisions?.length || 0,
      color: "blue",
    },
    {
      label: "Conflicts",
      description: "Contradictory instructions",
      count: brief?.contradictions?.length || 0,
      color: "red",
    },
  ];


  // ========================================
  // STEP NAVIGATION
  // ========================================

  const goToStep = (step) => {
    if (step < 0 || step >= ANALYSIS_STEPS.length) return;

    setActiveStep(step);

    window.scrollTo({
      top: 0,
      behavior: "smooth",
    });
  };


  // ========================================
  // WELCOME SCREEN
  // ========================================

  return (
    <div className="app">

      <header className="navbar">
        <div className="nav-inner">

          <button className="brand" onClick={startNewBrief}>
            <span className="brand-mark">B</span>
            <span>BriefReady</span>
          </button>

          <div className="nav-right">
            <span className="nav-indicator"></span>
            AI-powered requirement analysis
          </div>

        </div>
      </header>


      <main className="container">

        {!brief && (

          <section className="welcome-screen">

            <div className="hero">

              <div className="eyebrow">
                <span className="eyebrow-line"></span>
                SMARTER PROJECT PLANNING
                <span className="eyebrow-line"></span>
              </div>

              <h1>
                Turn vague ideas
                <br />
                into <span>clear project briefs.</span>
              </h1>

              <p>
                Stop guessing what your client really wants.
                Identify confirmed requirements, uncover missing details
                and clarify expectations before development begins.
              </p>

              <div className="hero-highlights">
                <span>✓ Evidence-based analysis</span>
                <span>✓ Editable project briefs</span>
                <span>✓ AI-powered clarification</span>
              </div>

            </div>


            <div className="input-section">

              <div className="input-heading">

                <div className="input-heading-main">
                  <span className="step-label">
                    STEP 01 · START HERE
                  </span>

                  <h2>What are you building?</h2>

                  <p>
                    Paste the client's message or describe the project
                    in your own words.
                  </p>
                </div>

                <div className="input-icon">01</div>

              </div>


              <div className="editor-label-row">
                <label htmlFor="request">PROJECT REQUEST</label>
                <span>YOUR ORIGINAL INPUT</span>
              </div>


              <div className="request-editor">

                <textarea
                  id="request"
                  maxLength={12000}
                  placeholder={`Tell us what the client needs...

For example:
I need an e-commerce website for my handmade jewellery business. Customers should be able to browse products, view prices and make online payments. The website should work well on mobile phones. I want a modern design, and I need it completed soon.

You don't need to have all the answers yet. BriefReady will help identify what's missing.`}
                  value={requestText}
                  onChange={(e) => setRequestText(e.target.value)}
                  disabled={loading}
                />

                <div className="editor-footer">

                  <span>
                    ✦ Include whatever details you currently know.
                  </span>

                  <span className="character-count">
                    {requestText.length.toLocaleString()} / 12,000
                  </span>

                </div>

              </div>


              {error && (
                <div className="error-message" role="alert">
                  <span>!</span>
                  {error}
                </div>
              )}


              <div className="generate-row">

                <div className="privacy-note">
                  <span>✦</span>
                  AI analysis · Structured results · Fully editable
                </div>

                <button
                  className="generate-button"
                  onClick={generateBrief}
                  disabled={loading}
                >

                  {loading ? (
                    <>
                      <span className="button-spinner"></span>
                      Analysing your request...
                    </>
                  ) : (
                    <>
                      Generate project brief
                      <span className="button-arrow">→</span>
                    </>
                  )}

                </button>

              </div>


              {loading && (
                <div className="loading-note">
                  <div className="loading-line"></div>

                  <p>
                    Analysing requirements, uncertainties and missing details...
                  </p>
                </div>
              )}

            </div>


            {/* HOW IT WORKS */}

            <div className="how-it-works">

              <div className="how-heading">
                <span className="step-label">SIMPLE WORKFLOW</span>

                <h2>Clarity at every stage.</h2>

                <p>
                  Three steps between a client message and a structured brief.
                </p>
              </div>


              <div className="steps-grid">

                <div className="step-card">
                  <div className="step-card-top">
                    <span className="step-card-number">01</span>
                    <span className="step-card-icon">↗</span>
                  </div>

                  <h3>Submit a request</h3>

                  <p>
                    Paste the client's message or project description.
                  </p>
                </div>


                <div className="step-card">
                  <div className="step-card-top">
                    <span className="step-card-number">02</span>
                    <span className="step-card-icon">⌕</span>
                  </div>

                  <h3>Analyse requirements</h3>

                  <p>
                    Identify confirmed details, unclear wording and gaps.
                  </p>
                </div>


                <div className="step-card">
                  <div className="step-card-top">
                    <span className="step-card-number">03</span>
                    <span className="step-card-icon">✓</span>
                  </div>

                  <h3>Prepare your brief</h3>

                  <p>
                    Review, edit and download an organised project brief.
                  </p>
                </div>

              </div>

            </div>

          </section>

        )}


        {/* ========================================
            GENERATED ANALYSIS
        ======================================== */}

        {brief && (

          <section className="results" id="results">


            {/* RESULTS HEADER */}

            <div className="results-topline">

              <div>
                <span className="step-label">
                  PROJECT ANALYSIS · COMPLETE
                </span>

                <h1>Project analysis</h1>

                <p>
                  Review your results one step at a time.
                </p>
              </div>

              <button
                className="new-brief-button"
                onClick={startNewBrief}
              >
                + New analysis
              </button>

            </div>


            {/* PROGRESS NAVIGATION */}

            <div className="analysis-navigation">

              <div className="analysis-progress-track">

                <div
                  className="analysis-progress-fill"
                  style={{
                    width: `${(activeStep / 3) * 100}%`,
                  }}
                />

              </div>


              <div className="analysis-step-list">

                {ANALYSIS_STEPS.map((step, index) => (

                  <button
                    key={step.number}
                    type="button"
                    className={`analysis-step ${
                      activeStep === index ? "active" : ""
                    } ${
                      activeStep > index ? "completed" : ""
                    }`}
                    onClick={() => goToStep(index)}
                    aria-current={
                      activeStep === index ? "step" : undefined
                    }
                  >

                    <span className="analysis-step-number">
                      {activeStep > index ? "✓" : step.number}
                    </span>

                    <span className="analysis-step-text">
                      <strong>{step.title}</strong>
                      <small>{step.subtitle}</small>
                    </span>

                  </button>

                ))}

              </div>

            </div>


            {/* ========================================
                STEP 01 — PROJECT OVERVIEW
            ======================================== */}

            {activeStep === 0 && (

              <div className="wizard-page">

                <PageHeading
                  eyebrow="STEP 01 · PROJECT OVERVIEW"
                  title="Start with the big picture."
                  description="A quick overview of the project and what the AI identified in the client's request."
                />


                <div className="brief-header">

                  <div className="brief-header-label">
                    <span className="nav-indicator"></span>
                    GENERATED PROJECT BRIEF
                  </div>


                  <label className="field-label">
                    PROJECT TITLE
                  </label>

                  <input
                    className="edit-title"
                    value={brief.project_title || ""}
                    onChange={(e) =>
                      updateBriefField("project_title", e.target.value)
                    }
                  />


                  <label
                    className="field-label"
                    htmlFor="brief-summary"
                  >
                    PROJECT SUMMARY
                  </label>

                  <textarea
                    id="brief-summary"
                    className="summary-editor"
                    value={brief.summary || ""}
                    onChange={(e) =>
                      updateBriefField("summary", e.target.value)
                    }
                  />


                  <div className="brief-meta">
                    <span>✎ Editable document</span>
                    <span>·</span>
                    <span>
                      {(brief.original_request || "").length.toLocaleString()} characters analysed
                    </span>
                  </div>

                </div>


                {/* ANALYSIS OVERVIEW */}

                <div className="overview">

                  <div className="overview-heading">

                    <div>
                      <span className="step-label">AT A GLANCE</span>
                      <h2>Analysis overview</h2>
                    </div>

                    <span className="overview-note">
                      Your request, broken down.
                    </span>

                  </div>


                  <div className="overview-grid">

                    {categories.map((category) => (

                      <div
                        className={`overview-card ${category.color}`}
                        key={category.label}
                      >

                        <span className="overview-number">
                          {category.count}
                        </span>

                        <span className="overview-label">
                          {category.label}
                        </span>

                        <span className="overview-description">
                          {category.description}
                        </span>

                      </div>

                    ))}

                  </div>

                </div>


                {/* BUSINESS OBJECTIVES */}

                <BriefSection
                  number="01"
                  title="Business objectives"
                  subtitle="The outcomes the client wants to achieve through this project."
                  count={(brief.business_objectives || []).length}
                  color="blue"
                  items={brief.business_objectives || []}
                  field="business_objectives"
                  updateItem={updateArrayItem}
                  render={(item, index, update) => (
                    <>

                      <Field
                        label="Business objective"
                        value={item.text}
                        onChange={(value) => update("text", value)}
                        multiline
                      />

                      <Field
                        label="Supporting evidence from client"
                        value={item.evidence}
                        onChange={(value) => update("evidence", value)}
                        multiline
                      />

                      <Field
                        label="Priority"
                        value={item.priority}
                        onChange={(value) => update("priority", value)}
                        select
                        options={["high", "medium", "low"]}
                      />

                    </>
                  )}
                />


                {/* ORIGINAL REQUEST */}

                <details className="original-request">

                  <summary>

                    <div>
                      <span className="step-label">SOURCE MATERIAL</span>

                      <h3>Original client request</h3>

                      <p>
                        View the exact text submitted for analysis.
                      </p>
                    </div>

                    <span className="expand-indicator">+</span>

                  </summary>


                  <div className="original-request-content">
                    {brief.original_request}
                  </div>

                </details>

              </div>

            )}


            {/* ========================================
                STEP 02 — REQUIREMENTS ANALYSIS
            ======================================== */}

            {activeStep === 1 && (

              <div className="wizard-page">

                <PageHeading
                  eyebrow="STEP 02 · REQUIREMENTS ANALYSIS"
                  title="What do we actually know?"
                  description="Separate explicit client instructions from unclear wording and conflicting expectations."
                />


                <BriefSection
                  number="01"
                  title="Confirmed requirements"
                  subtitle="What the client explicitly requested."
                  count={(brief.confirmed_requirements || []).length}
                  color="green"
                  items={brief.confirmed_requirements || []}
                  field="confirmed_requirements"
                  updateItem={updateArrayItem}
                  render={(item, index, update) => (
                    <>

                      <Field
                        label="Requirement"
                        value={item.text}
                        onChange={(value) => update("text", value)}
                      />

                      <Field
                        label="Supporting evidence from client"
                        value={item.evidence}
                        onChange={(value) => update("evidence", value)}
                        multiline
                      />

                      <Field
                        label="Priority"
                        value={item.priority}
                        onChange={(value) => update("priority", value)}
                        select
                        options={["high", "medium", "low"]}
                      />

                    </>
                  )}
                />


                <BriefSection
                  number="02"
                  title="Unclear wording"
                  subtitle="Terms and expectations that need clarification."
                  count={(brief.unclear_wording || []).length}
                  color="amber"
                  items={brief.unclear_wording || []}
                  field="unclear_wording"
                  updateItem={updateArrayItem}
                  render={(item, index, update) => (
                    <>

                      <Field
                        label="Unclear phrase"
                        value={item.phrase}
                        onChange={(value) => update("phrase", value)}
                      />

                      <Field
                        label="Original evidence"
                        value={item.evidence}
                        onChange={(value) => update("evidence", value)}
                        multiline
                      />

                      <Field
                        label="Why clarification is needed"
                        value={item.why_unclear}
                        onChange={(value) => update("why_unclear", value)}
                        multiline
                      />

                    </>
                  )}
                />


                <BriefSection
                  number="03"
                  title="Detected contradictions"
                  subtitle="Conflicting instructions that need resolution."
                  count={(brief.contradictions || []).length}
                  color="red"
                  items={brief.contradictions || []}
                  field="contradictions"
                  updateItem={updateArrayItem}
                  render={(item, index, update) => (
                    <>

                      <Field
                        label="First conflicting requirement"
                        value={item.requirement_1}
                        onChange={(value) => update("requirement_1", value)}
                        multiline
                      />

                      <Field
                        label="Evidence for first requirement"
                        value={item.evidence_1}
                        onChange={(value) => update("evidence_1", value)}
                        multiline
                      />

                      <Field
                        label="Second conflicting requirement"
                        value={item.requirement_2}
                        onChange={(value) => update("requirement_2", value)}
                        multiline
                      />

                      <Field
                        label="Evidence for second requirement"
                        value={item.evidence_2}
                        onChange={(value) => update("evidence_2", value)}
                        multiline
                      />

                      <Field
                        label="Explanation"
                        value={item.explanation}
                        onChange={(value) => update("explanation", value)}
                        multiline
                      />

                    </>
                  )}
                />

              </div>

            )}


          {/* ========================================
    STEP 03 — PROJECT PLANNING
======================================== */}

{activeStep === 2 && (

  <div className="wizard-page">

    <PageHeading
      eyebrow="STEP 03 · PROJECT PLANNING"
      title="What still needs to be decided?"
      description="Identify the information, decisions and expected outputs needed to move the project forward."
    />

    <BriefSection
      number="04"
      title="Missing information"
      subtitle="Details needed before the project can be properly scoped."
      count={(brief.missing_information || []).length}
      color="orange"
      items={brief.missing_information || []}
      field="missing_information"
      updateItem={updateArrayItem}
      render={(item, index, update) => (
        <>
          <Field
            label="Information needed"
            value={item.topic}
            onChange={(value) => update("topic", value)}
          />

          <Field
            label="Why this information matters"
            value={item.why_needed}
            onChange={(value) => update("why_needed", value)}
            multiline
          />
        </>
      )}
    />

    <BriefSection
      number="05"
      title="Pending decisions"
      subtitle="Choices the client has not finalised."
      count={(brief.pending_decisions || []).length}
      color="blue"
      items={brief.pending_decisions || []}
      field="pending_decisions"
      updateItem={updateArrayItem}
      render={(item, index, update) => (
        <>
          <Field
            label="Decision topic"
            value={item.topic}
            onChange={(value) => update("topic", value)}
          />

          <Field
            label="Why a decision is needed"
            value={item.why_needed}
            onChange={(value) => update("why_needed", value)}
            multiline
          />

          <Field
            label="Possible options"
            value={(item.options || []).join(", ")}
            onChange={(value) =>
              update(
                "options",
                value.split(",").map((option) => option.trim())
              )
            }
            hint="Separate options using commas."
          />
        </>
      )}
    />

    <BriefSection
      number="06"
      title="Deliverables checklist"
      subtitle="The outputs identified for this project."
      count={(brief.deliverables_checklist || []).length}
      color="green"
      items={brief.deliverables_checklist || []}
      field="deliverables_checklist"
      updateItem={updateArrayItem}
      render={(item, index, update) => (
        <>
          <Field
            label="Deliverable"
            value={item.title}
            onChange={(value) => update("title", value)}
          />

          <Field
            label="Description"
            value={item.description}
            onChange={(value) => update("description", value)}
            multiline
          />

          <Field
            label="Classification"
            value={item.classification}
            onChange={(value) => update("classification", value)}
            select
            options={[
              "explicitly_requested",
              "inferred",
              "suggested",
            ]}
          />
        </>
      )}
    />

    <BriefSection
      number="07"
      title="Feasibility Risks"
      subtitle="Potential challenges that may affect project execution."
      count={(brief.feasibility_risks || []).length}
      color="orange"
      items={brief.feasibility_risks || []}
      field="feasibility_risks"
      updateItem={updateArrayItem}
      render={(item, index, update) => (
        <>
          <Field
            label="Risk Category"
            value={item.category}
            onChange={(value) => update("category", value)}
          />

          <Field
            label="Risk"
            value={item.risk}
            onChange={(value) => update("risk", value)}
          />

          <Field
            label="Explanation"
            value={item.explanation}
            onChange={(value) => update("explanation", value)}
            multiline
          />

          <Field
            label="Evidence"
            value={(item.evidence || []).join("\n")}
            onChange={(value) => update("evidence", value.split("\n"))}
            multiline
          />
        </>
      )}
    />

    <BriefSection
      number="08"
      title="Optional AI Recommendations"
      subtitle="Additional suggestions that could improve the project but were not explicitly requested."
      count={(brief.optional_recommendations || []).length}
      color="blue"
      items={brief.optional_recommendations || []}
      field="optional_recommendations"
      updateItem={updateArrayItem}
      render={(item, index, update) => (
        <>
          <Field
            label="Recommendation"
            value={item.title}
            onChange={(value) => update("title", value)}
          />

          <Field
            label="Reason"
            value={item.reason}
            onChange={(value) => update("reason", value)}
            multiline
          />

          <Field
            label="Potential Benefit"
            value={item.potential_benefit}
            onChange={(value) => update("potential_benefit", value)}
            multiline
          />
        </>
      )}
    />

  </div>

)}
            {/* ========================================
                STEP 04 — CLIENT QUESTIONS
            ======================================== */}

            {activeStep === 3 && (

              <div className="wizard-page">

                <PageHeading
                  eyebrow="STEP 04 · CLIENT CLARIFICATION"
                  title="Let's get the answers."
                  description="Use these questions to resolve uncertainties and establish clear expectations with the client."
                />


                <div className="questions-intro">

                  <div className="questions-intro-icon">
                    ?
                  </div>

                  <div>
                    <h3>Before development begins</h3>

                    <p>
                      These questions are generated from the gaps and
                      uncertainties identified in the project request.
                      Review and edit them before sharing with the client.
                    </p>
                  </div>

                </div>


                <BriefSection
                  number="07"
                  title="Questions for the client"
                  subtitle="Clarifications to discuss before development begins."
                  count={(brief.client_questions || []).length}
                  color="blue"
                  items={brief.client_questions || []}
                  field="client_questions"
                  updateItem={updateArrayItem}
                  render={(item, index, update) => (
                    <>

                      <Field
                        label="Question to ask"
                        value={item.question}
                        onChange={(value) => update("question", value)}
                        multiline
                      />

                      <Field
                        label="Reason for asking"
                        value={item.reason}
                        onChange={(value) => update("reason", value)}
                        multiline
                      />

                      <Field
                        label="Related to"
                        value={item.related_to || ""}
                        onChange={(value) => update("related_to", value)}
                      />

                      <Field
                        label="Priority"
                        value={item.priority}
                        onChange={(value) => update("priority", value)}
                        select
                        options={["high", "medium", "low"]}
                      />

                    </>
                  )}
                />


                {/* FINAL EXPORT PANEL */}

                <div className="action-panel">

                  <div>
                    <span className="step-label">READY TO FINALISE?</span>

                    <h3>Your project brief is ready.</h3>

                    <p>
                      Your edits across all four steps will be included
                      in the exported document.
                    </p>
                  </div>


                  <div className="action-buttons">

                    <button
                      className="secondary-button"
                      onClick={copyBrief}
                    >
                      {copied ? "✓ Copied!" : "Copy brief"}
                    </button>

                    <button
                      className="primary-button"
                      onClick={downloadBrief}
                    >
                      Download brief ↓
                    </button>

                  </div>

                </div>


                <button
                  className="restart-analysis"
                  onClick={startNewBrief}
                >
                  + Start another project analysis
                </button>

              </div>

            )}


            {/* ========================================
                BOTTOM NAVIGATION
            ======================================== */}

            <div className="wizard-navigation">

              <button
                type="button"
                className="wizard-back-button"
                onClick={() => goToStep(activeStep - 1)}
                disabled={activeStep === 0}
              >
                ← Back
              </button>


              <span className="wizard-page-indicator">
                STEP {activeStep + 1} OF 4
              </span>


              {activeStep < 3 ? (

                <button
                  type="button"
                  className="wizard-next-button"
                  onClick={() => goToStep(activeStep + 1)}
                >
                  Continue
                  <span>→</span>
                </button>

              ) : (

                <button
                  type="button"
                  className="wizard-next-button"
                  onClick={downloadBrief}
                >
                  Download brief
                  <span>↓</span>
                </button>

              )}

            </div>

          </section>

        )}

      </main>


      {/* FOOTER */}

      <footer className="footer">

        <div className="footer-inner">

          <div className="footer-brand">
            <span className="brand-mark">B</span>
            <span>BriefReady</span>
          </div>

          <p>Clear requirements. Better projects.</p>

          <span>© 2026 BriefReady</span>

        </div>

      </footer>

    </div>
  );
}


// ========================================
// PAGE HEADING
// ========================================

function PageHeading({ eyebrow, title, description }) {
  return (
    <div className="wizard-page-heading">

      <span className="step-label">
        {eyebrow}
      </span>

      <h2>{title}</h2>

      <p>{description}</p>

    </div>
  );
}


// ========================================
// REUSABLE INPUT FIELD
// ========================================

function Field({
  label,
  value,
  onChange,
  multiline = false,
  select = false,
  options = [],
  hint,
}) {
  return (
    <div className="field-group">

      <label>{label}</label>

      {select ? (

        <select
          value={value || ""}
          onChange={(e) => onChange(e.target.value)}
        >
          {options.map((option) => (
            <option value={option} key={option}>
              {option.charAt(0).toUpperCase() + option.slice(1)}
            </option>
          ))}
        </select>

      ) : multiline ? (

        <textarea
          value={value || ""}
          onChange={(e) => onChange(e.target.value)}
          rows={3}
        />

      ) : (

        <input
          value={value || ""}
          onChange={(e) => onChange(e.target.value)}
        />

      )}

      {hint && (
        <span className="field-hint">
          {hint}
        </span>
      )}

    </div>
  );
}


// ========================================
// GET ITEM HEADING
// ========================================

function getItemHeading(field, item) {
 const headingFields = {
    business_objectives: "text",
    confirmed_requirements: "text",
    unclear_wording: "phrase",
    missing_information: "topic",
    pending_decisions: "topic",
    contradictions: "requirement_1",
    deliverables_checklist: "title",
    feasibility_risks: "risk",
    optional_recommendations: "title",
    client_questions: "question",
};

  return item[headingFields[field]] || "Untitled item";
}


// ========================================
// COMPACT EDITABLE ITEM CARD
// ========================================

function BriefItemCard({
  item,
  index,
  field,
  title,
  render,
  updateItem,
}) {
  const [expanded, setExpanded] = useState(false);

  const priority = String(
    item.priority || "medium"
  ).toLowerCase();

  return (
    <div className="brief-item">

      <div className="item-card-top">

        <div className="item-card-heading">

          <span className="item-index">
            {String(index + 1).padStart(2, "0")}
          </span>

          <div className="item-main-text">

            <p className="item-title">
              {getItemHeading(field, item)}
            </p>

            <span className="item-category">
              {title} #{index + 1}
            </span>

          </div>

        </div>


        {item.priority && (

          <span className={`priority-badge priority-${priority}`}>
            {priority.charAt(0).toUpperCase() + priority.slice(1)}
          </span>

        )}

      </div>


      <button
        type="button"
        className="item-details-toggle"
        onClick={() => setExpanded(!expanded)}
        aria-expanded={expanded}
      >

        <span>
          {expanded ? "Hide details" : "View / edit details"}
        </span>

        <span className="item-details-arrow">
          {expanded ? "−" : "+"}
        </span>

      </button>


      {expanded && (

        <div className="item-content">

          {render(item, index, (key, value) =>
            updateItem(field, index, key, value)
          )}

        </div>

      )}

    </div>
  );
}


// ========================================
// REUSABLE ANALYSIS SECTION
// ========================================

function BriefSection({
  number,
  title,
  subtitle,
  count,
  color,
  items,
  render,
  updateItem,
  field,
}) {
  const [open, setOpen] = useState(false);

  return (
    <section
      className={`brief-section ${color} ${open ? "is-open" : ""}`}
    >

      <button
        type="button"
        className="brief-section-heading"
        onClick={() => setOpen(!open)}
        aria-expanded={open}
      >

        <div className="section-title-group">

          <span className="section-number">
            {number}
          </span>

          <div>

            <h3>{title}</h3>

            <p>{subtitle}</p>

          </div>

        </div>


        <div className="section-heading-right">

          <span className="section-count">
            {count} {count === 1 ? "item" : "items"}
          </span>

          <span className={`expand-indicator ${open ? "expanded" : ""}`}>
            +
          </span>

        </div>

      </button>


      {open && (

        <div className="brief-section-content">

          {items.length === 0 ? (

            <div className="empty-state">

              <span>✓</span>

              <div>
                <strong>Nothing to clarify here.</strong>

                <p>
                  No items were identified in this category.
                </p>
              </div>

            </div>

          ) : (

            <div className="brief-items">

              {items.map((item, index) => (

                <BriefItemCard
                  key={index}
                  item={item}
                  index={index}
                  field={field}
                  title={title}
                  render={render}
                  updateItem={updateItem}
                />

              ))}

            </div>

          )}

        </div>

      )}

    </section>
  );
}


export default App;