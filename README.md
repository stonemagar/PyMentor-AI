# PyMentor AI V2.0

PyMentor AI V2.0 is an ontology-based adaptive intelligent tutoring system for introductory Python control flow, designed as a locally hosted academic prototype. The application reads the supplied OWL 2 RDF/XML file directly through RDFLib. It uses explicit Python rules for adaptation, not an LLM or a runtime description-logic reasoner. The original ontology schema and question identifiers are preserved; 34 curated code-tracing questions have been added.

## Quick start and reproducibility

Download or clone the repository, extract it if necessary, and open the project folder. Python 3.12 or 3.13 and internet access for initial dependency installation are required. The application runs locally; GitHub does not host the running FastAPI server.

| Task | Windows | Evidence |
| --- | --- | --- |
| Run the application | Double-click `RUN_WINDOWS.bat`, then open http://127.0.0.1:8000 | Dashboard, diagnostic, adaptive practice, feedback and progress |
| Run regression tests | Double-click `RUN_TESTS.bat` | Expected: 48 passing tests |
| Reproduce evaluation | Double-click `RUN_EVALUATION.bat` | New output in `evaluation/reproduced/`; original results remain in `evaluation/results/` |
| Inspect ontology | Open `PyMentorAI_Ontology.owl` in Protégé | Concepts, properties, individuals and DL queries |

The batch launchers provide a convenient way to run the application, tests and evaluation. A Windows reproduction using Python 3.12.10 was reported on 14 December 2026: all 48 tests passed, with one deprecation warning, and the evaluation reproduced the reported counts and simulation outcomes. If they do not run, use the manual instructions below. To evaluate on macOS/Linux, activate the environment and run `PYTHONPATH=. python evaluation/evaluate.py evaluation/reproduced`. Do not rerun `extend_ontology.py` on the final ontology. The evaluation reproduces results for simulated learners, not human learning outcomes.

## Windows setup

Install Python 3.12 or 3.13. The original packaged regression used Python 3.13.5; the reported Windows reproduction used Python 3.12.10. Open Command Prompt in the extracted PyMentorAI folder and run:

```bat
py -m venv .venv
.venv\Scripts\activate.bat
python -m pip install -r requirements.txt
python -m uvicorn app:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000 in your browser. Keep the command prompt open. Press Ctrl+C to stop the server. To restart, activate the existing environment and repeat the uvicorn command. If port 8000 is busy, change it to 8001 and open that port instead. For macOS/Linux, use `python3 -m venv .venv` and `source .venv/bin/activate`.

## Using the prototype

1. Open the dashboard. A random local learner profile is created automatically; no name or email is required.
2. Answer four initial diagnostic questions. The diagnostic can sample concepts before their prerequisites are mastered.
3. Continue to adaptive practice. The engine checks concept prerequisites, targets a difficulty level and selects an available question. Incorrect mapped answers trigger targeted feedback. An unmapped answer does not trigger a specific diagnosis.
4. Explore the learning centre, progress page and ontology relationships. Refreshing a pending question does not create a second attempt.

## Architecture and source files

- `app.py`: FastAPI routes, local profile cookie, answer submission and server-rendered UI.
- `engine.py`: RDFLib ontology retrieval, option-specific feedback, adaptive recommendations and SQLite storage.
- `templates/index.html`, `static/style.css`: responsive interface.
- `PyMentorAI_Ontology.owl`: supplied domain ontology, 17 concepts and 102 code-tracing questions.
- `tests/test_pymentor.py`: automated tests.
- `requirements.txt`, `requirements-dev.txt`: dependency versions from the test environment.
- `TEST_RESULTS.txt`: actual automated test result and environment details.

`learner.db` is created automatically on first run. It stores pseudonymous profile tokens and answers; the browser cookie identifies the profile. Clearing the cookie creates a new profile but does not delete the previous database record. Back up the database before removing it. Deleting the database while the server is stopped removes all profiles and attempts. Do not share it as part of the submission if it contains real learner records.

## Adaptive method

The score is the percentage correct across up to five recent attempts per concept, including diagnostic attempts. At least three attempts are required to assign a category. Thresholds: below 40% struggling, 40–69% developing, 70–89% proficient, and at least 90% mastered. Practice selects concepts whose direct prerequisites are mastered; unmastered concepts are prioritised, and a recent incorrect eligible concept is revisited. Difficulty is selected from existing question levels; unavailable target levels fall back to the closest available level. If another eligible concept exists, practice rotates after three consecutive questions on one concept. Within one level of the target, lower exposure counts take precedence over difficulty distance; immediate repeats are avoided when alternatives exist. After two incorrect attempts on the same concept, the feedback page presents its ontology lesson. Questions can still repeat when the suitable bank is exhausted. These thresholds are unvalidated design heuristics, not estimates of actual learning outcomes.

## Run tests

```bat
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

The tests check ontology loading, answer mappings, adaptive states, prerequisites, diagnostic transition, persistence, profile isolation, page responses, CSRF tokens, invalid inputs and duplicate submission. They do not establish learning effectiveness, full accessibility compliance or production security. Tests use temporary databases, although importing the application creates the default local database if one is not already present.

## Ontology validation and limitations

FastAPI and RDFLib replaced the initially proposed Streamlit and Owlready2 to support local application integration. The runtime uses asserted ontology relationships and rule-based adaptation, rather than formal OWL reasoning. The separate Protégé inspection is documented in the assignment report. The knowledge base contains original template-based and 34 additional curated code-tracing questions; all 17 concepts now have all three difficulty labels, which are design judgements rather than calibrated difficulty measures. New distractors are deliberately unmapped when they cannot support a specific misconception. The engine selects questions but does not generate new ones. The optional chatbot, achievements and public deployment are not implemented. The UI is intended for local use on loopback HTTP, not internet hosting. The application never executes learner-submitted code. No participant study has been conducted. AI assistance contributed to development and documentation; the assignment report provides a separate declaration of AI assistance and distinguishes reported practical work from assisted evidence.

## Version 2 evaluation

- `extend_ontology.py` documents the one-time addition of 34 questions. Do not rerun it against the already extended ontology.
- `evaluation_v1_policy.py` preserves the original recommendation function solely for comparison.
- `evaluation/evaluate.py` reproduces the three-arm comparison using the same expanded bank for each arm. On Windows Command Prompt, from the application folder, run `set PYTHONPATH=.` then `python evaluation/evaluate.py evaluation/reproduced`. Only bundled trusted examples are executed by this evaluation; the application does not run learner code.
- `evaluation/results/` contains raw traces, counts and performance measurements. `evaluation/pytest.txt` and `pytest.xml` record the regression run. The four simulated profiles each answer 4 diagnostic and 40 practice questions in each of three arms (528 total). No human participants or learning-gain measurements are involved.
- The original policy and revised policy both respect prerequisites during practice. Rotation does not unlock dependent topics without mastery. The new policy may rotate to a mastered topic if no other unmastered eligible topic exists, and repetition remains possible.

## Protégé validation evidence

All ten manually executed Protégé DL queries were reported to match their expected instance counts. The programming-concept count of 17 is supported by a screenshot in the assignment report; the other nine counts remain self-reported. Screenshots dated 15 December 2026 show HermiT 1.4.3.456 active and the inferred class hierarchy displayed. These observations are separate from the bundled programmatic competency checks and do not establish the correctness of every OWL axiom. The saved annotation revision has not been independently inspected. Public deployment has not been implemented.
