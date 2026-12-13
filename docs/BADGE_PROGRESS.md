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

| Badge | Progress source | Complete when |
| --- | --- | --- |
| Start the journey | Saved answer revisions | At least one answer is submitted |
| First evaluation | Completed evaluation results for saved answers in finished sessions | At least one result is completed |
| First session complete | Saved interview session state | At least one session is `completed` |
| Keep a steady rhythm | Submission dates from `PracticeActivity.days` in Vietnam time (UTC+7) | Three distinct practice days in the same ISO week, Monday through Sunday |
| Practice consistently | Same submission dates | Seven distinct practice days across all weeks, consecutive or otherwise |
| Answer with evidence (retired) | Existing awards only | No new awards. Excluded from both active counts |
| Improve your answer | Comparable completed results | A higher score on the linked retry target, or any valid increase across adjacent revisions |
| Explore different topics | Categories of questions with saved answers | At least three distinct categories are represented |
| Growing capability | Per-skill status history from completed evaluations | One skill has at least two observations and later status improves |
| Complete a learning stage | Stage status in the active saved learning plan | At least one stage is marked `completed` |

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

Each badge card displays the live count and task markers derived from those same
rules. Earned cards show the preserved artwork at full color and the earned state;
locked cards dim the artwork and show incomplete progress. Dashboard question XP
retains its existing calculation of 10 EXP per distinct solved question.

## P1.1 · Cải thiện câu trả lời

Cặp luyện lại chỉ xét điểm tăng hợp lệ trên tiêu chí đã chọn lúc tạo phiên.
Hai revision liền kề cùng bài vẫn xét từng tiêu chí có căn cứ. Nguồn đi
cùng lần ghi huy hiệu đầu tiên. Không suy đoán nguồn cho huy hiệu cũ.

## P1.2 · Navigation

The profile links to `/profile?tab=progress` and `/badges`. Notification
anchors remain stable. Retired awards retain their dates under a separate
group. Active totals cover nine entries. Habit badges link to
`/history?tab=activity` where a learner can inspect dates and submissions.
