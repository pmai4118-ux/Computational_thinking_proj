> **Language update — 4 December 2026:** VI/EN controls the presentation of
> home, question bank, active questions, both learning roadmaps and historical
> summaries/reviews. The bank shows 48 logical families per locale. Source seed
> remains 48 VI + 40 EN; eight EN presentations are display adaptations, not
> independently approved native EN records. Session references, answers, quotes,
> offsets and deterministic scores remain immutable. Untranslated historical
> free-form feedback has an explicit fallback and a separate original. See
> [implementation and limits](BILINGUAL_LANGUAGE_HANDOFF.md). This supersedes the
> earlier UI-only behavior; it does not certify bilingual evaluation fairness.

# P01 MVP scope: Backend Intern/Fresher interview practice

> **MVP flow update — 27 November 2026:** Sessions require all answers in
> order before the summary, evidence or exercise recommendations are visible.
> Submitted answers are locked; drafts and unfinished progress are saved for
> resumption. Evaluation runs in the background and may be pending or failed
> when the summary opens. A one-question practice session unlocks at 1/1.

Status: scope baseline selected for implementation on 9 November 2026. It follows
the current project plan and the user's request to complete P01. A team walkthrough
and individual confirmation are still required before describing this as a
team-wide agreement. Unresolved choices remain explicit below.

## Audience and format

- Audience: Software Engineering students preparing for Backend Intern/Fresher
  technical interviews.
- Language: Vietnamese interface and question content; original source text is
  retained separately when material is translated or adapted.
- Session: four text-answer questions, one from each fixed MVP category:
  programming knowledge, technical case, algorithm explanation, and AI-code
  critique. The first release uses fixed coverage; adaptive probing is deferred.
- Feedback: criterion-level rubric outcome, score when evidence supports one,
  explanation, and evidence linked to the exact saved answer. Unresolved evidence
  remains distinct from a zero score or a processing failure.

## Student outcome and MVP boundary

A student starts a practice session, answers the four questions, receives
evidence-linked rubric feedback, reviews the session's observed gaps, and opens a
reviewed exercise related to a gap. A failed evaluation preserves the saved answer
so the student can retry. Session history stays within the same anonymous browser
session. Results describe performance on the selected questions; the app does not
predict hiring outcomes or diagnose overall ability from one answer.

Include the browser application and Python backend, local demonstration with
synthetic profiles, fixture-based evaluation for development, answer persistence,
failure/retry handling, a session summary, and reviewed exercise recommendations.
Gemini remains the provisional live provider in the delivery plan; account access,
model choice, quota, and budget must be checked before live or paid use.

Content target from the delivery plan: at least eight reviewed questions, with
twelve as a target and at least two variants per category. These are planning
targets to validate against team capacity, not permission to import unreviewed
content.

## Content and review policy

Select questions and reusable materials from open-source sources whose license
covers the specific item. Preserve the original content, source URL, revision,
author, license, and required attribution. Record translation/adaptation changes.
The team writes and reviews the rubric. A reviewer other than the curator checks
source and license, technical correctness, observable rubric boundaries, and
equivalent valid answers before content is approved. Team members and reviewers
remain unassigned until the user allocates them.

## Deferred from the first release

- Job-description analysis, broad job-market collection, and multiple career
  tracks.
- Study schedules, multi-session skill trends, and a complete course recommender.
- Adaptive question selection and Decision Replay.
- Voice input, screen monitoring, arbitrary code execution, and automatic
  question generation.
- Hosted deployment unless the class requirements make it necessary.

## Schedule and open decisions

The current planning estimate is approximately three to four weeks for the
eight-person team, with relative weeks used until a real submission date is known.
The exact deadline, member availability, reviewer assignments, content capacity,
hosting requirement, Gemini account/quota/model, and project budget remain open.
Do not assume a paid provider tier or claim these choices were agreed by the team.

## Scope walkthrough

Use this canonical scenario when confirming the scope with each teammate: a
Vietnamese-speaking Software Engineering student starts a Backend Intern/Fresher
session, answers one text question in each of the four categories, receives
criterion feedback linked to the saved answer, checks an observed gap, and opens a
reviewed exercise for that gap. If evaluation fails, the answer remains saved for
retry. The walkthrough is documented here; individual teammate confirmations have
not yet been recorded.
