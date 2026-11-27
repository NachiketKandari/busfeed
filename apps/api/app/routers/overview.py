from __future__ import annotations

from collections import Counter, defaultdict
from datetime import timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload, selectinload

from ..config import settings
from ..db import get_db
from ..models import Call, Campaign, Company, Complaint, Feedback, Journey, Passenger
from ..serializers import serialize_call_summary, serialize_campaign, serialize_company, serialize_complaint
from ..timeutils import as_ist, iso_utc, utcnow

router = APIRouter(tags=["dashboard"])


@router.get("/overview")
def overview(db: Session = Depends(get_db)) -> dict:
    company = db.scalar(select(Company).limit(1))
    campaign = db.scalar(select(Campaign).limit(1))
    passengers = db.scalars(select(Passenger)).all()
    journeys = db.scalars(
        select(Journey).options(selectinload(Journey.passenger), selectinload(Journey.calls))
    ).all()
    calls = db.scalars(
        select(Call)
        .options(
            joinedload(Call.passenger),
            joinedload(Call.journey),
            joinedload(Call.feedback),
            joinedload(Call.complaint),
        )
        .order_by(Call.started_at.desc())
    ).all()
    feedbacks = db.scalars(select(Feedback)).all()
    complaints = db.scalars(
        select(Complaint)
        .options(
            joinedload(Complaint.call).joinedload(Call.passenger),
            joinedload(Complaint.call).joinedload(Call.journey),
            joinedload(Complaint.call).joinedload(Call.feedback),
        )
        .order_by(Complaint.created_at.desc())
    ).all()

    completed = [call for call in calls if call.status == "completed"]
    answered = [call for call in calls if call.status in {"completed", "declined"}]
    eligible = [
        journey
        for journey in journeys
        if journey.status == "completed" and journey.passenger and journey.passenger.consent_status == "granted"
    ]
    ratings = [feedback.overall_rating for feedback in feedbacks if feedback.overall_rating is not None]
    open_complaints = [complaint for complaint in complaints if complaint.status in {"open", "in_review"}]

    today = as_ist(utcnow()).date()
    trend_days = [today - timedelta(days=offset) for offset in range(13, -1, -1)]
    trend_map: dict[str, dict[str, int]] = {
        day.isoformat(): {"attempted": 0, "completed": 0} for day in trend_days
    }
    for call in calls:
        if not call.started_at:
            continue
        key = as_ist(call.started_at).date().isoformat()
        if key in trend_map:
            trend_map[key]["attempted"] += 1
            if call.status == "completed":
                trend_map[key]["completed"] += 1

    language_counts = Counter(call.language for call in completed)
    language_total = sum(language_counts.values()) or 1
    language_mix = [
        {
            "language": language,
            "label": {"en": "English", "hi": "Hindi", "mr": "Marathi"}.get(language, language),
            "count": count,
            "percent": round(count * 100 / language_total),
        }
        for language, count in language_counts.most_common()
    ]

    today_calls = [call for call in calls if call.started_at and as_ist(call.started_at).date() == today]
    today_completed = [call for call in today_calls if call.status == "completed"]
    opt_outs = [passenger for passenger in passengers if passenger.consent_status == "opted_out"]

    attempted = len(calls)
    return {
        "company": serialize_company(company),
        "campaign": serialize_campaign(campaign) if campaign else None,
        "demo": {
            "call_mode": settings.call_mode,
            "demo_mode": settings.demo_mode,
            "bolna_configured": settings.bolna_configured,
        },
        "stats": {
            "eligible_journeys": len(eligible),
            "calls_attempted": attempted,
            "calls_completed": len(completed),
            "answer_rate": round(len(answered) * 100 / attempted, 1) if attempted else 0,
            "completion_rate": round(len(completed) * 100 / len(answered), 1) if answered else 0,
            "coverage_rate": round(attempted * 100 / len(eligible), 1) if eligible else 0,
            "avg_rating": round(sum(ratings) / len(ratings), 2) if ratings else None,
            "complaints_open": len(open_complaints),
            "complaints_total": len(complaints),
            "opt_outs": len(opt_outs),
            "today_calls": len(today_calls),
            "today_completed": len(today_completed),
        },
        "trend": [
            {
                "date": day.isoformat(),
                "label": day.strftime("%d %b"),
                **trend_map[day.isoformat()],
            }
            for day in trend_days
        ],
        "language_mix": language_mix,
        "recent_calls": [serialize_call_summary(call) for call in calls[:6]],
        "recent_conversations": [serialize_call_summary(call) for call in completed[:5]],
        "complaints": [serialize_complaint(complaint) for complaint in open_complaints[:4]],
        "recent_activity": {
            "last_call_at": iso_utc(calls[0].started_at) if calls else None,
            "updated_at": iso_utc(utcnow()),
        },
    }
