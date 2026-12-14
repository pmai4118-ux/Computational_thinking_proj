# Third-Party Notices

This repository includes third-party open-source skills and adapted educational
interview materials. Their original licenses, URLs, commit revisions, and
copyright notices are preserved below.

## 1. Agent skills (`.agents/skills/`)

- Source: [wshobson/agents](https://github.com/wshobson/agents)
- License: MIT License (see [`.agents/THIRD_PARTY_LICENSES/wshobson-agents.LICENSE`](../.agents/THIRD_PARTY_LICENSES/wshobson-agents.LICENSE) and [`.agents/README.md`](../.agents/README.md)).

## 2. Curated interview question & exercise sources (`data/seed/`)

### 2.1. Python Official Documentation — CPython (`source.cpython.faq.mutable_defaults`, `source.cpython.faq.late_binding_closures`)
- Repository: [python/cpython](https://github.com/python/cpython)
- File: `Doc/faq/programming.rst` @ commit `94276402cf3b3a5e1fa96cedb33a4dc498a77ed2`
- License: Python Software Foundation License Version 2 (`PSF-2.0`) — `https://github.com/python/cpython/blob/94276402cf3b3a5e1fa96cedb33a4dc498a77ed2/LICENSE`
- Copyright Notice: Copyright (c) 2001-2026 Python Software Foundation; All Rights Reserved.
- Adaptation: Translated and adapted into two Vietnamese Backend Intern/Fresher programming-knowledge questions (`prog.c02.mutable_default_arg.v1`, `prog.c02.closure_late_binding.v1`) and follow-up exercise (`exercise.programming.mutable_defaults_and_binding`).

### 2.2. PostgreSQL Official Documentation (`source.c03.concurrent_inventory`, `source.postgres.mvcc.deadlocks`)
- Repository: [postgres/postgres](https://github.com/postgres/postgres)
- File: `doc/src/sgml/mvcc.sgml` @ commit `83cefb7b738c32a66a91537aa502d99891a63b11`
- License: The PostgreSQL License (`PostgreSQL`) — `https://github.com/postgres/postgres/blob/83cefb7b738c32a66a91537aa502d99891a63b11/COPYRIGHT`
- Copyright Notice: Portions Copyright (c) 1996-2026, PostgreSQL Global Development Group. Portions Copyright (c) 1994, The Regents of the University of California.
- Adaptation: Adapted into two Vietnamese Backend Intern/Fresher technical case variants (`case.c03.inventory_race.v1`, `case.c03.transfer_deadlock.v1`) and follow-up exercises (`exercise.backend.atomic_transaction_locking`, `exercise.backend.rollback_invariant_test`).

### 2.3. TheAlgorithms / Python (`source.thealgorithms.python.bisect_left`, `source.thealgorithms.python.balanced_parentheses`, `source.thealgorithms.python.binary_search_fn`)
- Repository: [TheAlgorithms/Python](https://github.com/TheAlgorithms/Python)
- Files:
  - `searches/binary_search.py` @ commit `30507bbe41397065728167fb09aa820f9fce8dc7`
  - `data_structures/stacks/balanced_parentheses.py` @ commit `30507bbe41397065728167fb09aa820f9fce8dc7`
- License: MIT License (`MIT`) — `https://github.com/TheAlgorithms/Python/blob/30507bbe41397065728167fb09aa820f9fce8dc7/LICENSE.md`
- Copyright Notice: Copyright (c) 2016-2026 TheAlgorithms and contributors. Licensed under the MIT License.
- Adaptation: Used as reference code for two Vietnamese algorithm-explanation questions (`algo.c04.bisect_left_bounds.v1`, `algo.c04.balanced_brackets_stack.v1`) and one code-review critique exercise (`review.c05.binary_search_precheck.v1` analyzing the $O(n)$ `pairwise` precheck under an $O(\log n)$ endpoint contract).

### 2.4. OWASP Cheat Sheet Series (`source.owasp.query_parameterization`)
- Repository: [OWASP/CheatSheetSeries](https://github.com/OWASP/CheatSheetSeries)
- File: `cheatsheets/Query_Parameterization_Cheat_Sheet.md` @ commit `7af0ef1b745f1a38ce905c00c5a592d5b3a515a9`
- License: Creative Commons Attribution-ShareAlike 4.0 International (`CC-BY-SA-4.0`) — `https://creativecommons.org/licenses/by-sa/4.0/`
- Copyright Notice: Copyright (c) OWASP Foundation. Adapted material in `review.c05.sql_query_parameterization.v1` and `exercise.engineering.contract_and_security_review` is shared under CC-BY-SA-4.0. Note: defects in the candidate snippet of `review.c05.sql_query_parameterization.v1` were intentionally seeded by the project team for educational code review and do not appear in OWASP's safe reference code.

### 2.5. Tech Interview Handbook (`source.tech_interview_handbook.array_stack`)
- Repository: [yangshun/tech-interview-handbook](https://github.com/yangshun/tech-interview-handbook)
- File: `apps/website/contents/algorithms/array.md` @ commit `e1d28e8886c0b6ff3e50da991ce0e895134ddc59`
- License: MIT License (`MIT`) — `https://github.com/yangshun/tech-interview-handbook/blob/e1d28e8886c0b6ff3e50da991ce0e895134ddc59/LICENSE`
- Copyright Notice: Copyright (c) Yangshun Tay. Licensed under the MIT License.
- Adaptation: Used for corner-case checklist structure in `exercise.algorithms.loop_invariant_and_bounds`.

### 2.6. System Design Primer (`source.system_design_primer`)
- Repository: [donnemartin/system-design-primer](https://github.com/donnemartin/system-design-primer)
- File: `README.md` @ commit `ae9bbd7b02d90b9866215de185217d33f39ab733`
- License: MIT License (`MIT`) — `https://github.com/donnemartin/system-design-primer/blob/ae9bbd7b02d90b9866215de185217d33f39ab733/LICENSE.md`
- Copyright Notice: Copyright (c) 2017 Donne Martin. Licensed under the MIT License.
- Adaptation: Adapted into bilingual (VI + EN) Python Backend technical case interview questions (`case.bt.*`).

### 2.7. FastAPI (`source.fastapi.readme`)
- Repository: [fastapi/fastapi](https://github.com/fastapi/fastapi)
- File: `README.md` @ commit `0f7b6fd38a70f53680cc4b78123873c41c6ae04a`
- License: MIT License (`MIT`) — `https://github.com/fastapi/fastapi/blob/0f7b6fd38a70f53680cc4b78123873c41c6ae04a/LICENSE`
- Copyright Notice: Copyright (c) 2018 Sebastian Ramirez. Licensed under the MIT License.
- Adaptation: Adapted into bilingual (VI + EN) async Python code-review questions (`review.bt.*`).

### Auto-ingested Source (`source.auto.postgres_transaction_isolation_serializable`)
- URL: `https://github.com/postgres/postgres/blob/872b20aa5649f9b90781961cbc404409783dab2b/doc/src/sgml/mvcc.sgml`
- File: `doc/src/sgml/mvcc.sgml` @ commit `872b20aa5649f9b90781961cbc404409783dab2b`
- License: `PostgreSQL` — `https://github.com/postgres/postgres/blob/872b20aa5649f9b90781961cbc404409783dab2b/COPYRIGHT`
- Copyright Notice: Portions Copyright (c) 1996-2026, PostgreSQL Global Development Group. Portions Copyright (c) 1994, The Regents of the University of California. Licensed under The PostgreSQL License.
- Approved Questions: `case.auto.serializable_write_skew_anomaly.vi.v1`, `case.auto.serializable_write_skew_anomaly.en.v1`

### Auto-ingested Source (`source.auto.cpython_asyncio_task_cancellation`)
- URL: `https://github.com/python/cpython/blob/90acf7155497286abfe02d5ea8c8563da63cdbc5/Doc/library/asyncio-task.rst`
- File: `Doc/library/asyncio-task.rst` @ commit `90acf7155497286abfe02d5ea8c8563da63cdbc5`
- License: `PSF-2.0` — `https://github.com/python/cpython/blob/90acf7155497286abfe02d5ea8c8563da63cdbc5/LICENSE`
- Copyright Notice: Copyright (c) 2001-2026 Python Software Foundation; All Rights Reserved. Licensed under the PSF License Agreement Version 2.
- Approved Questions: `prog.auto.asyncio_task_cancellation_cleanup.vi.v1`, `prog.auto.asyncio_task_cancellation_cleanup.en.v1`

### Auto-ingested Source (`source.auto.owasp_sqli_dynamic_order_by_review`)
- URL: `https://github.com/OWASP/CheatSheetSeries/blob/9a91ba5afc717829ef2dbc1b97feeaad65cc7510/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.md`
- File: `cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.md` @ commit `9a91ba5afc717829ef2dbc1b97feeaad65cc7510`
- License: `CC-BY-SA-4.0` — `https://github.com/OWASP/CheatSheetSeries/blob/9a91ba5afc717829ef2dbc1b97feeaad65cc7510/LICENSE`
- Copyright Notice: Copyright (c) OWASP Foundation. Adapted material is shared under Creative Commons Attribution-ShareAlike 4.0 International (CC-BY-SA-4.0).
- Approved Questions: `review.auto.sql_identifier_interpolation_review.vi.v1`, `review.auto.sql_identifier_interpolation_review.en.v1`

### Auto-ingested Source (`source.auto.cpython_heapq_top_k_priority`)
- URL: `https://github.com/python/cpython/blob/852ec189784d6f11e6c2e29961d21b2ba4b59c68/Doc/library/heapq.rst`
- File: `Doc/library/heapq.rst` @ commit `852ec189784d6f11e6c2e29961d21b2ba4b59c68`
- License: `PSF-2.0` — `https://github.com/python/cpython/blob/852ec189784d6f11e6c2e29961d21b2ba4b59c68/LICENSE`
- Copyright Notice: Copyright (c) 2001-2026 Python Software Foundation; All Rights Reserved. Licensed under the PSF License Agreement Version 2.
- Approved Questions: `algo.auto.priority_queue_heap_tiebreaker.vi.v1`, `algo.auto.priority_queue_heap_tiebreaker.en.v1`

### Auto-ingested Source (`source.auto.cpython_asyncio_queue_backpressure`)
- URL: `https://github.com/python/cpython/blob/d1a5b54abaca2b443c7642ef3a7be8e1cd077ae3/Doc/library/asyncio-queue.rst`
- File: `Doc/library/asyncio-queue.rst` @ commit `d1a5b54abaca2b443c7642ef3a7be8e1cd077ae3`
- License: `PSF-2.0` — `https://github.com/python/cpython/blob/d1a5b54abaca2b443c7642ef3a7be8e1cd077ae3/LICENSE`
- Copyright Notice: Copyright (c) 2001-2026 Python Software Foundation; All Rights Reserved. Licensed under the PSF License Agreement Version 2.
- Approved Questions: `case.auto.asyncio_queue_backpressure_deadlock.vi.v1`, `case.auto.asyncio_queue_backpressure_deadlock.en.v1`
