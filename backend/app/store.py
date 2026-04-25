from __future__ import annotations

from datetime import datetime, timedelta

from .models import InteractionCreate, InteractionRecord, InteractionUpdate


class InteractionStore:
    def __init__(self) -> None:
        now = datetime.utcnow()
        self._items: dict[str, InteractionRecord] = {}
        seed_data = [
            InteractionRecord(
                hcp_name="Dr. Maya Patel",
                organization="Sunrise Cardiology Center",
                specialty="Cardiology",
                channel="in_person",
                interaction_date=now - timedelta(days=2),
                summary="Discussed recent prescribing trends and interest in patient adherence support materials.",
                products_discussed=["CardioX", "PulseTrack"],
                sentiment="positive",
                follow_up_required=True,
                follow_up_date=now + timedelta(days=5),
                next_step="Share adherence brochure and arrange nurse educator visit.",
            ),
            InteractionRecord(
                hcp_name="Dr. Jonathan Reed",
                organization="Westside Family Practice",
                specialty="Primary Care",
                channel="call",
                interaction_date=now - timedelta(days=4),
                summary="Reviewed formulary access questions and reimbursement support workflow.",
                products_discussed=["GlucoFree"],
                sentiment="follow_up",
                follow_up_required=True,
                follow_up_date=now + timedelta(days=3),
                next_step="Email reimbursement guide and reconnect after payer review.",
            ),
        ]
        for item in seed_data:
            self._items[item.id] = item

    def list(self) -> list[InteractionRecord]:
        return sorted(self._items.values(), key=lambda item: item.interaction_date, reverse=True)

    def get(self, interaction_id: str) -> InteractionRecord | None:
        return self._items.get(interaction_id)

    def create(self, payload: InteractionCreate) -> InteractionRecord:
        record = InteractionRecord(**payload.model_dump())
        self._items[record.id] = record
        return record

    def update(self, interaction_id: str, payload: InteractionUpdate) -> InteractionRecord | None:
        current = self._items.get(interaction_id)
        if not current:
            return None

        update_data = payload.model_dump(exclude_unset=True)
        updated = current.model_copy(
            update={
                **update_data,
                "updated_at": datetime.utcnow(),
            }
        )
        self._items[interaction_id] = updated
        return updated

