# Legacy v1.2 price-import design

This document has been retired by `MEMS_MASTER_SPECIFICATION_v2.0.md`. The supplier offers, recurring schedules, Celery Beat workflow and import lifecycle below the former design are not part of the v2.0 MVP and must not be used as the current implementation plan.

The current price feature proposal is [`PRICE_AI.md`](PRICE_AI.md): a user-triggered update for one folder, producing reviewable proposals that require explicit approval. It does not search other stores, run on a schedule, or write prices directly from a model response.

The original v1.2 document remains in Git history if historical context is needed. This notice contains no authorization to restore legacy code or migrate/delete existing customer data.
