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
| First evaluation | Completed evaluation results for saved answers | At least one result is completed |
| First session complete | Saved interview session state | At least one session is `completed` |
| Keep a steady rhythm | Saved session start dates and latest answer dates, converted to Vietnam time (UTC+7) | Three distinct activity days fall in the same ISO week |
| Practice consistently | Same activity dates as the dashboard heatmap | Seven distinct activity days are recorded |
| Answer with evidence | Completed evaluation evidence and the immutable submitted answer | A cited quote exactly matches its saved answer offsets |
| Improve your answer | Completed evaluations for adjacent revisions using the same rubric | At least one shared rubric criterion has a higher score in the later revision |
| Explore different topics | Categories of questions with saved answers | At least three distinct categories are represented |
| Growing capability | Per-skill status history from completed evaluations | One skill has at least two observations and later status improves |
| Complete a learning stage | Stage status in the active saved learning plan | At least one stage is marked `completed` |

The rhythm rules count a saved session start or a submitted answer as activity,
matching the dashboard's heatmap. The skill badge uses the existing competency
profile statuses (`unmet`, `partial`, `met`) and requires an upward step between
observations; insufficient evidence is excluded. Learning-stage progress remains
self-reported through the existing learning-path progress controls.

## Refresh points and presentation

Opening `/badges` reconciles all saved activity, so its counts and awards reflect
the latest answers, evaluations, and learning progress. The first completed-session
award is written directly when a session closes. Evaluation and learning-path
updates queue reconciliation in the background; answer submission stays on the
normal interview flow, and its mission progress is calculated from saved answers
when the badge catalog is opened. Refresh failures are logged without failing an
already-saved evaluation or learning action.

Each badge card displays the live count and task markers derived from those same
rules. Earned cards show the preserved artwork at full color and the earned state;
locked cards dim the artwork and show incomplete progress. Dashboard question XP
retains its existing calculation of 10 EXP per distinct solved question.
