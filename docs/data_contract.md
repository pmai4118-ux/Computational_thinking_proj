# Interview practice data contract (P03 draft)

Status: proposed domain contract based on the P01 baseline in
[`scope.md`](scope.md); team walkthrough and contract review remain pending. The
MVP has four question categories and one question per category in a session.
[C01 defines the skill IDs and coverage blueprint](content_guide.md). The example
records in this contract are for illustration only.

## Contract decisions

- An ID names one logical record and is never reused for a different record.
  Reusable content (`Question`, `Rubric`, `Exercise`) is immutable by version:
  edits keep the ID and increment the positive integer `version`. References to
  these records include both `id` and `version`.
- `Skill.id` is stable within the [C01 skill catalog](../data/seed/skills.json).
  Example IDs here are placeholders. A criterion ID is
  stable within a rubric family; a changed criterion meaning gets a new ID.
- Each question revision points to exactly one rubric revision. An answer records
  the question revision shown to the student. An evaluation snapshots the answer
  ID/revision and the exact question and rubric revisions it assessed.
- A new answer revision is saved as a new immutable answer record, consistent
  with the proposed retry/session flow in `PROJECT_PLAN.md`. The revision number
  distinguishes it from earlier submitted text; old answer and evaluation records
  remain addressable.
- A session ID identifies the mutable session aggregate; its state changes are
  recorded over time. A result ID identifies an evaluation for an answer; each
  reevaluation creates the next immutable result version. A retry reuses a
  completed version and never overwrites the saved answer.
- IDs are opaque strings. A prefix such as `question.`, `rubric.`, or `skill.` is
  recommended for readability, but no slug syntax or ID generator is selected.
  `version` and `revision` are positive integers starting at 1.
- Source URL, source revision, author, license identifier/URL, collection time,
  curator, reviewer, and review time are retained when known. Unknown values are
  null; null does not mean verified or approved. Only reviewed content with
  verified provenance can be published to a real question bank. Approval needs
  a curator, a different reviewer, a review timestamp, and completed source,
  license, content, and rubric checks. Timestamps serialize as ISO 8601 UTC.
- P01 selects Backend Intern/Fresher preparation and the four categories listed in
  `scope.md`. [C01](content_guide.md) defines the values used for content
  eligibility. F02 and C08 own typed model and seed validation.

## Records and ownership

| Record | Required identity and links | Notes |
| --- | --- | --- |
| `Skill` | Stable `skill_id` | The [C01 catalog](../data/seed/skills.json) lists the IDs. |
| `Question` | `question_id`, `version`, `rubric_ref`, `skill_ids`, `source_id`, review metadata | Prompt/adaptation and original source content stay distinguishable. |
| `Rubric` | `rubric_id`, `version`, criteria, review metadata | Criteria and score boundaries are versioned with the rubric. |
| `Criterion` | `criterion_id`, label, expected evidence, observable score levels | A criterion check refers to a criterion in the result's rubric version. |
| `Session` | `session_id`, state, ordered question refs, answer refs | Owner binding, expiration, legal transitions, and concurrency rules are finalized by P04/F02. |
| `Answer` | `answer_id`, `revision`, `session_id`, exact `question_ref`, original text, submission time | Keep submitted text immutable; provider failures do not replace it. |
| `Evidence` | `answer_ref` plus exact quote offsets or a bounded observation | Never treat model-generated text as a quote from the answer. |
| `EvaluationResult` | `evaluation_id`, version, status, `answer_ref`, `question_ref`, `rubric_ref`, criterion checks | Processing failure is not a student judgment. Evaluation/model/prompt versions are retained. |
| `Exercise` | `exercise_id`, version, related skills, prerequisites, source/review metadata | Durations are optional estimates; recommendation rules live in Service. |

P03 adds shared IDs in `source/Model/ids.py` and content/evaluation records in
`source/Model/question.py` and `source/Model/evaluation.py`. Session, Answer, and
Exercise Python records belong in the later F02 modules (`interview.py` and
`exercise.py`); their required links are defined here so the shared contract is
visible before those implementations exist. The modules contain data structures
only: invariants and deserialization validation are F02/import-boundary work.

## Status and null semantics

| Field/status | Meaning |
| --- | --- |
| Review `draft`, `pending_review`, `approved`, `rejected` | Editorial workflow. Only `approved` plus verified source/license review is publishable. |
| Evaluation `pending`, `processing`, `completed`, `failed` | Evaluation processing lifecycle. `failed` contains failure context and no assessment score. |
| Criterion `met` | Evidence satisfies the selected rubric level; score comes from that rubric. |
| Criterion `unmet` | Available answer evidence demonstrates a defined requirement was not met; score may be zero. |
| Criterion `insufficient_evidence` | The answer/context cannot support a judgment; `score` is null and a reason is required. |
| `total_score: 0` | A real computed zero under a decidable rubric. It must not be converted to null or omitted. |
| `score: null` / `total_score: null` | No defensible numeric judgment exists (for example, unresolved required evidence or processing failure). This is not zero. |
| Optional provenance such as `source_revision` or `license_url` is null | The value is unknown/not supplied. It does not indicate clearance. |

Each criterion declares its own allowed observable levels; this contract does not
fix a universal 0–2 scale. For this MVP proposal, a total is exposed only when all
criteria in the rubric (all required for this contract version) are decidable. If
any criterion is unresolved, keep its score and the total null while preserving
any other criterion checks. A provider/storage error is an evaluation failure,
never `unmet` or a skill gap.

Evidence quote offsets are zero-based, end-exclusive Python Unicode code-point
indices into the exact saved answer text. When a quote is supplied,
`answer.text[start_offset:end_offset]` must equal it. Observations must state what
was or was not available without pretending to be a literal quote. Each evidence
record contains exactly one form: a literal quote with both offsets, or an
observation without quote offsets.

## Linked illustrative record set

The following is one JSON-shaped fixture showing the links across question,
answer, result, and exercise. It is synthetic (`example_only: true`), has no
verified source/license or independent review, and must not be imported or shown
as reviewed content.

```json
{
  "schema_version": "p03-domain-example/1",
  "example_only": true,
  "source": {
    "id": "source.authored-demo",
    "url": null,
    "revision": null,
    "author": null,
    "license_identifier": null,
    "license_url": null,
    "license_status": "not_checked",
    "collected_at": null
  },
  "question": {
    "id": "question.python-default-demo",
    "version": 1,
    "category": "example_only",
    "language": "en",
    "prompt": "Explain when a mutable default argument is created.",
    "original_content": "Authored synthetic example; no external source.",
    "adaptation_note": null,
    "skill_ids": ["skill.python-default-demo"],
    "rubric": {"id": "rubric.python-default-demo", "version": 1},
    "source_id": "source.authored-demo",
    "review": {
      "status": "draft",
      "curator_id": "synthetic-curator",
      "reviewer_id": null,
      "reviewed_at": null,
      "checks": {
        "source_and_license_verified": null,
        "original_and_adaptation_preserved": null,
        "technical_correctness_checked": null,
        "rubric_levels_distinct": null,
        "equivalent_answers_checked": null,
        "review_cases_checked": null
      }
    }
  },
  "rubric": {
    "id": "rubric.python-default-demo",
    "version": 1,
    "criteria": [
      {
        "id": "criterion.default-lifetime",
        "label": "Explains the shared default value",
        "expected_evidence": ["Default values are created when the function is defined."],
        "levels": [
          {"score": 0, "description": "Gives an incorrect explanation."},
          {"score": 1, "description": "Identifies sharing but not when the value is created."},
          {"score": 2, "description": "Explains definition-time creation and shared mutation."}
        ],
        "equivalent_answers_note": "Accept technically equivalent wording."
      }
    ],
    "review": {
      "status": "draft",
      "curator_id": "synthetic-curator",
      "reviewer_id": null,
      "reviewed_at": null,
      "checks": {
        "source_and_license_verified": null,
        "original_and_adaptation_preserved": null,
        "technical_correctness_checked": null,
        "rubric_levels_distinct": null,
        "equivalent_answers_checked": null,
        "review_cases_checked": null
      }
    }
  },
  "session": {
    "id": "session.demo-01",
    "state": "completed",
    "question_refs": [{"id": "question.python-default-demo", "version": 1}],
    "answer_ids": ["answer.demo-01"]
  },
  "answer": {
    "id": "answer.demo-01",
    "revision": 1,
    "session_id": "session.demo-01",
    "question_ref": {"id": "question.python-default-demo", "version": 1},
    "text": "The default list is created again for each call.",
    "submitted_at": "2026-11-09T00:00:00Z"
  },
  "evaluation": {
    "id": "evaluation.demo-01",
    "version": 1,
    "status": "completed",
    "answer_ref": {"id": "answer.demo-01", "revision": 1},
    "question_ref": {"id": "question.python-default-demo", "version": 1},
    "rubric_ref": {"id": "rubric.python-default-demo", "version": 1},
    "criterion_checks": [
      {
        "criterion_id": "criterion.default-lifetime",
        "status": "unmet",
        "score": 0,
        "evidence": [
          {
            "answer_ref": {"id": "answer.demo-01", "revision": 1},
            "quote": "The default list is created again for each call.",
            "start_offset": 0,
            "end_offset": 48,
            "observation": null
          }
        ],
        "explanation": "The answer says the default is recreated for every call, which is incorrect.",
        "unresolved_reason": null
      }
    ],
    "total_score": 0,
    "maximum_score": 2,
    "failure_code": null,
    "failure_message": null,
    "prompt_version": "interpretation/1",
    "model_id": "fixture"
  },
  "exercise": {
    "id": "exercise.python-default-demo",
    "version": 1,
    "title": "Trace a mutable default argument",
    "related_skill_ids": ["skill.python-default-demo"],
    "prerequisite_ids": [],
    "source_id": "source.authored-demo",
    "review": {
      "status": "draft",
      "curator_id": "synthetic-curator",
      "reviewer_id": null,
      "reviewed_at": null,
      "checks": {
        "source_and_license_verified": null,
        "original_and_adaptation_preserved": null,
        "technical_correctness_checked": null,
        "rubric_levels_distinct": null,
        "equivalent_answers_checked": null,
        "review_cases_checked": null
      }
    },
    "estimated_duration_minutes": null
  },
  "recommendation": {
    "exercise_ref": {"id": "exercise.python-default-demo", "version": 1},
    "based_on_evaluation_id": "evaluation.demo-01",
    "criterion_ids": ["criterion.default-lifetime"],
    "skill_ids": ["skill.python-default-demo"]
  }
}
```

The links are valid because the answer points to question version 1; the result
points to that exact answer revision, question version, and rubric version; its
criterion ID belongs to that rubric; its evidence quotes that answer; and the
exercise/recommendation refer to the skill and evaluation gap. `total_score: 0`
is intentionally a numeric zero. An insufficient-evidence case instead uses
`score: null`, a required reason, and `total_score: null`; it is not the same
result.

Example of a rejected record (not a second valid fixture):

```json
{
  "answer": {"id": "answer.demo-01", "revision": 1},
  "evaluation": {
    "status": "completed",
    "answer_ref": {"id": "answer.missing", "revision": 1},
    "question_ref": {"id": "question.python-default-demo", "version": 2},
    "rubric_ref": {"id": "rubric.python-default-demo", "version": 1},
    "criterion_checks": [
      {"criterion_id": "criterion.unknown", "status": "insufficient_evidence", "score": 0}
    ],
    "total_score": 0
  }
}
```

Reject it because the answer reference does not resolve, question version 2 is
missing, the criterion is absent from rubric version 1, and an unresolved
criterion cannot carry score 0 or justify a computed total.

## Compatibility and remaining decisions

`QUESTION_JSON_FORMAT.md` is explicitly a pre-P03 proposal. Its `example.*.v1`
IDs put version text inside IDs and its review fixtures use a compact field shape;
the examples are not importer fixtures. Before C08/F02 consumes them, normalize
their IDs and references to this contract, preserve their illustrative-only
status, and agree the serialized schema in P04. No existing code, API payload,
or seed fixture consumes that proposal today.

The P01 baseline still needs team confirmation. P04 must finalize API
representations, session ownership, retry/idempotency and transitions. F02 must
implement the remaining Session/Answer/Exercise classes and invariant checks.
P05 must supply a reviewed question, rubric and source set.
E09: evaluate_saved_answer consumes an AnswerRevisionRef and returns its committed EvaluationResult plus feedback derived with the saved rubric version. save_evaluation(..., reuse_completed=True) returns the existing completed result for that revision or atomically stores the new result with its checks.

## Additive contract — Java self-study catalog (27/11/2026)

`data/learning/java_backend_v1.json` uses `schema_version=java-roadmap/1.0` and
is separate from the approved interview seed. See `source/Model/learning_path.py`
for the validated fields and `JAVA_BACKEND_IMPLEMENTATION.md` for the API.
Each lesson has stable ID, prerequisite IDs, skill IDs, at least three reading
units and two sourced local practices. Access/edition/publication date/check
date are distinct. `curated_single_researcher` does not mean independently
approved grading content. Completion is self-reported and never overwrites
Answer, EvaluationResult or competency-profile evidence.


## Compatibility change — 27/11/2026

Alternate-question practice has been removed at the user's request. The legacy
availability flags in recommendation/report DTOs remain for compatibility and
are always false. The former creation endpoint returns 410 FEATURE_RETIRED
after ownership validation. No data migration or deletion of historic sessions,
answers, evaluations, or learning-catalog practices is performed.

## Dashboard accuracy and weekly attendance — 29/11/2026

`GET /api/dashboard` keeps `kpis.rubric_average_percent` for compatibility;
the UI labels it “Độ chính xác trung bình” and displays a percentage. Compute
`mean(total_score / maximum_score) * 100` across completed, decidable latest
answer revisions, rounded once to one decimal place. Every answer contributes
equally even when rubric maxima differ (for example, 6 and 8). A real zero is
included; pending, failed and insufficient-evidence results are excluded. No
decidable results means null, displayed as “— %”, never a synthetic zero.

The dashboard heatmap and activity list use calendar dates in Vietnam time.
The default window includes today and starts the day after the same date in the
previous year (February 28 for a February 29 anniversary). The heatmap adds
blank future cells through the current Sunday. A selected past year covers
January 1 through December 31 of that year.

`heatmap.total_activities_52w` keeps its existing name and counts session starts
and submitted answers in the displayed window. Opening the website alone does
not count. `heatmap.total_activities_90d` counts today and the preceding 89 days
in the default view. It is zero in a historical year view.

The workspace hides hint controls and displays a lock for multi-question
`after_session` mock interviews. `per_question` guided sessions and single-question
practice keep hints available. This is a presentation rule for the session mode;
the public question-bank hint endpoints remain available for self-study.

## P0.3 · SQLite v5

Bổ sung practice_attempt_links theo [mục 5](INTERVIEW_PRACTICE_REDESIGN_SPEC.md#model) và practice_requests để ghi cả khóa phụ khi hai yêu cầu cùng mở một lượt dở. Chữ ký chỉ chứa các ref, tiêu chí và chế độ. BEGIN IMMEDIATE khóa trước khi kiểm tra lại quyền, phiên bản và ghi cả phiên lẫn liên kết. Phiên kho không có liên kết.

## P1.1 · Schema 6

`practice_results` khóa theo phiên luyện, tham chiếu đúng revision và phiên
bản evaluation đã hoàn tất. INSERT OR IGNORE khi đóng phiên hoặc chấm xong
và khi nâng cấp từ v5. Chỉ nhận same_version, kiểm tra lại hai chủ khi đọc.
`badge_awards.comparison_json` lưu hai bộ ref cùng tiêu chí của lần trao
improved-revision, không chứa nội dung trả lời. Mốc cũ giữ NULL.
