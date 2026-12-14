# Badge progress and awards

The authenticated badge catalog is calculated from the learner's saved interview,
evaluation, and learning-path records. `source/service/badge_service.py` owns the
earning rules; `source/Model/repositories/badge_repository.py` stores each award
under the owner's token hash. Award insertion is unique by owner and badge, so page
reloads and activity retries cannot create duplicate awards. When a badge is newly persisted,
`NotificationService.record_badge_earned` records one `badge` notification linking
to `/badges#badge-title-<badge_id>` (logged and skipped on failure so badge awards
are never blocked).

## Earning rules

The [four-tier table](STREAK_BADGES_VERIFICATION.md#ngưỡng-đang-áp-dụng)
lists all 14 current badges. [BADGE_TARGETS](../source/Model/badge.py) owns the
thresholds. The table below describes the first tier.

| Badge | Progress source | Complete when |
| --- | --- | --- |
| Daily streak | Longest run of consecutive submission days | Three days |
| Weekly streak | Longest run of ISO weeks with a submission | Two weeks |
| Goal weeks | Weeks meeting their effective weekly commitment | One week |
| Explore questions | Distinct canonical question IDs across translations | Five questions |
| Explore replays | Replay runs that visited a node other than the root | One run |
| Start the journey | Saved answer revisions | At least one answer is submitted |
| First evaluation | Completed evaluation results for saved answers in finished sessions | At least one result is completed |
| First session complete | Saved interview session state | At least one session is `completed` |
| Keep a steady rhythm | Submission dates from `PracticeActivity.days` in Vietnam time (UTC+7) | Three distinct practice days in the same ISO week, Monday through Sunday |
| Practice consistently | Same submission dates | Five distinct practice days across all weeks, consecutive or otherwise |
| Answer with evidence | Completed evaluation evidence and the immutable answer in a finished session | A cited quote exactly matches its saved answer offsets |
| Improve your answer | Comparable adjacent revisions or an explicit retry of a saved answer | A shared criterion improves on revision, or the selected retry criterion improves. Count the original once |
| Explore different topics | Categories of questions with saved answers | One distinct category |
| Growing capability | Per-skill status history from completed evaluations | One skill has at least two observations and later status improves |
| Complete a learning stage (legacy) | Stage status in the active saved learning plan | At least one stage is marked `completed`. Shown separately only when earned |

The dashboard, learning path and rhythm badges count each Vietnam calendar day
with at least one saved answer once. Earlier revisions keep their submission
dates even when a later revision replaces them in the results. A pending or
failed evaluation still counts. Opening a session, saving a draft or requesting
a new evaluation does not add a practice day. Session starts remain separate
events in the dashboard history.

The badge thresholds are fixed regardless of the learner's weekly goal.
Previously earned badges keep their original award dates and notifications.
The skill badge uses the existing competency profile statuses (`unmet`, `partial`,
`met`) and requires an upward step between observations. Insufficient evidence
is excluded. Each badge read passes its owner-scoped activity and completed
evaluations to `CompetencyProfileService.build_progression_from_activity`.
Only the latest revision per question in a completed or early-ended session
contributes to skill history. The profile page still loads its own report via
`build_progression(owner_token_hash)`. Learning-stage progress remains
self-reported through the existing learning-path progress controls.

## Refresh points and presentation

Opening `/badges` reconciles all saved activity, so its counts and awards reflect
the latest answers, evaluations, and learning progress. The first completed-session
award is written when the session becomes complete, including when a saved
session is resumed. Finishing a session, saving an evaluation for a finished
session, or updating a learning path queues reconciliation in the background.
Refresh failures are logged without failing the already-saved learner action.

Cards preserve the highest tier and show the current run alongside the record
when they differ. The next milestone uses the largest positive fraction below
one, with catalog order breaking ties. The two streaks use the live run for
this comparison. Maxed badges and broken runs at zero are excluded.
The dialog shows award dates in Vietnam time and labels locked tiers alongside the original four medal designs.

## Pinned titles and celebrations

One title per owner is stored by base ID in `badge_preferences`. Reads resolve
the highest earned tier so the pinned title advances automatically. The sidebar,
profile and account screens read persisted awards without recomputing evaluations.
The sidebar shows the same V4 medal as the collection and uses the tier color
for the account border. In the collapsed sidebar the medal replaces the avatar.
Unpinning restores the regular account link and avatar.
The account invitation appears only when at least one title is available.

SQLite adds `celebration_pending` with a default of zero for historical rows.
Only the highest newly reached tier is queued. In the same transaction the
store clears queued lower levels of that badge. The in-memory store performs
both steps under its lock. The notification center has a separate delivery flag.

The shell reuses the unread-count request, also refreshing it when grading
finishes during summary polling. A toast groups the returned titles. Only the
displayed keys are acknowledged. A failed acknowledgement can cause redelivery
on the next page. Two tabs can show the same pending toast before either sends
its acknowledgement. An older acknowledgement cannot clear a later upgrade.
See the [endpoint contract](api_contract.md#danh-hiệu-ghim-và-lời-chúc-lên-cấp).

The summary reads owner-scoped submission timestamps in one SQLite query.
It only shows the daily confirmation on sessions with a submission today.
Without a weekly goal, the dashboard shows days practiced and hides the
percentage. The dashboard API still includes `week_share_percent`.
