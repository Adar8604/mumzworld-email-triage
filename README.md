# Mumzworld AI Email Triage

A bilingual AI customer-support triage system for Mumzworld that classifies incoming emails in English or Arabic, extracts structured entities, estimates urgency, drafts a language-appropriate response, and safely escalates unclear or high-risk cases.

## Track

Track A — AI Engineering Intern

## One-paragraph summary

This project builds a production-style email triage pipeline for Mumzworld. It detects the email language, classifies the support intent, estimates urgency, extracts structured entities, and generates a customer reply in the appropriate language. The system combines deterministic rules with an LLM, uses schema validation to enforce structured outputs, and escalates uncertain or risky cases instead of hallucinating a response.

## Prototype access

GitHub repo: https://github.com/Adar8604/mumzworld-email-triage

Loom walkthrough: https://www.loom.com/share/fe48b0ccdb5f4490a7952a056991366f

## What it does

* Detects whether an email is English, Arabic, mixed, or unknown.
* Classifies the message into support intents such as delivery delay, refund, cancel order, damaged item, return request, account issue, product question, or other.
* Estimates urgency as low, medium, or high.
* Extracts entities such as order ID, product name, delivery date, and amount.
* Drafts a reply in English or Arabic depending on the email language.
* Escalates unclear, off-topic, short, or risky requests to a human agent.
* Validates model output with a strict schema so malformed responses do not silently pass.

## Why this problem

Mumzworld handles customer communication in both English and Arabic, so support quality depends on more than simple classification. The most valuable part of the workflow is deciding when to auto-reply and when to escalate. This makes email triage a practical and high-leverage AI engineering problem: it combines language handling, structured extraction, fallback logic, and confidence-aware routing.

## Architecture

The system follows this pipeline:

`Email input → language detection → LLM extraction → rule-based overrides → confidence routing → schema validation → final response`

### Key design choices

* Deterministic language detection is used to stabilize routing.
* The LLM is used for structured extraction and reply drafting.
* Rule-based checks override the model when safety or business logic requires it.
* Pydantic validation ensures outputs stay consistent.
* Fallback logic keeps the system usable when the model is unavailable.

## Tech stack

* Python 3.11+
* FastAPI
* Streamlit
* Pydantic
* Requests
* OpenRouter-compatible chat completion API
* Custom rule-based fallback engine
* JSON-based evaluation harness

## Project structure

```text
mumzworld-email-triage/
├── app/
│   ├── __init__.py
│   ├── eval_runner.py
│   ├── intent_rules.py
│   ├── language.py
│   ├── llm.py
│   ├── main.py
│   ├── pipeline.py
│   └── schemas.py
├── data/
│   └── support_email_examples.json
├── demo_samples/
│   ├── arabic_case.txt
│   ├── english_case.txt
│   ├── gibberish_case.txt
│   ├── mixed_case.txt
│   ├── off_topic_case.txt
│   └── urgent_case.txt
├── evals/
│   ├── eval_cases.json
│   └── eval_results.json
├── screenshots/
│   ├── arabic_return_request.png
│   ├── english_delivery_delay.png
│   ├── evaluation_summary.png
│   ├── gibberish_case.png
│   ├── mixed_language_case.png
│   ├── streamlit_ui.png
│   └── urgent_escalation.png
├── streamlit_app.py
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

## Setup

### 1) Create and activate a virtual environment

```bash
python3 -m venv venv
source venv/bin/activate
```

### 2) Install dependencies

```bash
pip install -r requirements.txt
```

### 3) Create your `.env`

Copy `.env.example` to `.env` and fill in your API key.

```env
LLM_PROVIDER=openrouter
MODEL_NAME=qwen/qwen-2.5-72b-instruct
OPENROUTER_API_KEY=your_key_here
OPENROUTER_SITE_URL=http://localhost
OPENROUTER_APP_NAME=Mumzworld Email Triage
```

### 4) Run the pipeline once

```bash
python -m app.pipeline
```

### 5) Run the Streamlit demo

```bash
streamlit run streamlit_app.py
```

### 6) Run evaluations

```bash
python -m app.eval_runner
```

## Demo

The Streamlit UI lets you paste an email and see:

* detected language
* intent
* urgency
* extracted entities
* escalation decision
* suggested reply

## Evaluation

The system was evaluated on 12 test cases covering:

* English happy paths
* Arabic happy paths
* mixed-language inputs
* gibberish / adversarial inputs
* short, unclear requests
* off-topic questions
* urgent child-related requests

### Evaluation goals

* correct language detection
* correct intent classification
* correct urgency estimation
* correct entity extraction
* proper escalation behavior
* no silent schema failures

### Result

Final evaluation accuracy: `100%`

## Demo screenshots

### English Delivery Delay

Input:
`My order #D1001 is delayed. Please help.`

Expected behavior:

* Language detected as EN
* Intent classified as delivery_delay
* Medium urgency
* No escalation required
* English reply generated

![English Delivery Delay](screenshots/english_delivery_delay.png)

---

### Arabic Return Request

Input:
`مرحبًا، أريد استرجاع طلبي رقم 7788.`

Expected behavior:

* Language detected as AR
* Intent classified as return_request
* Arabic reply generated
* Correct order ID extraction

![Arabic Return Request](screenshots/arabic_return_request.png)

---

### Urgent Child-Related Escalation

Input:
`I ordered baby formula 5 days ago and it still hasn't arrived. My baby needs it urgently.`

Expected behavior:

* High urgency detected
* Escalate = true
* No auto-reply generated
* Routed to priority human support

![Urgent Escalation](screenshots/urgent_escalation.png)

---

### Gibberish / Adversarial Input

Input:
`zzzz qqqq 1234`

Expected behavior:

* Language = UNKNOWN
* Intent = other
* Escalation triggered safely

![Gibberish Case](screenshots/gibberish_case.png)

---

### Mixed Language Case

Input:
`Hi, طلبي late and I need it ASAP.`

Expected behavior:

* Language = MIXED
* Intent detected as delivery_delay
* Escalated due to urgent mixed-language request

![Mixed Language Case](screenshots/mixed_language_case.png)

---

### Streamlit UI

Full application interface used for manual testing and demo recording.

![Streamlit UI](screenshots/streamlit_ui.png)

---

### Evaluation Summary

Final evaluation results across multilingual, adversarial, and escalation cases.

![Evaluation Summary](screenshots/evaluation_summary.png)

## Failure handling

The system is designed to fail safely.

Examples of escalation triggers:

* unclear language
* too little context
* off-topic information requests
* urgent child-related situations
* missing critical fields such as order ID
* mixed-language urgent requests
* low-confidence model outputs

If the model returns malformed data, the pipeline falls back to a safe default response instead of inventing information.

## Tradeoffs

### What I prioritized

* safe behavior over aggressive auto-replies
* structured outputs over free-form generation
* bilingual support over English-only handling
* explicit escalation over risky confidence
* deterministic overrides where business logic matters

### What I rejected

* a fully generative chatbot without guardrails
* scraping retailer data
* depending only on prompt engineering
* auto-replying to uncertain or off-topic cases
* returning both languages for every email, regardless of user language

### Why this design

A support triage system should reduce workload without creating risk. That is why the pipeline combines AI with deterministic rules and schema validation.

## Tooling

### Models and APIs

* OpenRouter-compatible LLM for structured classification and reply drafting
* Free or low-cost model options used to stay within the assignment constraints

### Frameworks and libraries

* FastAPI for API exposure
* Streamlit for the demo UI
* Pydantic for output validation
* Requests for API calls
* JSON for evaluation cases and results

### Workflow

* The project was built iteratively with frequent eval runs.
* Rule-based fallback logic was added to handle bad or missing model output.
* I used evaluation failures to improve deterministic language detection and urgency routing.
* The final system was tuned to avoid hallucinations and to escalate uncertain cases safely.

## How to run the evaluation report

After running:

```bash
python -m app.eval_runner
```

You will get a summary in the terminal and a detailed JSON file in:

```text
evals/eval_results.json

Final evaluation accuracy: 100% (12/12 test cases passed), including multilingual happy paths, adversarial inputs, unclear requests, and escalation edge cases.
```

## Notes for reviewers

This is intentionally a small but production-shaped system. The goal was to show judgment in problem selection, strong safety behavior, and honest evaluation rather than to maximize model complexity.

## Submission checklist

* [x] GitHub repo link added
* [x] Loom link added
* [x] Track confirmed as A
* [x] README verified
* [x] Evaluation results included
* [x] .env.example included
* [x] requirements.txt included
* [x] Final demo tested end-to-end
