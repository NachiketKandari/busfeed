from __future__ import annotations

import random
from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .db import SessionLocal
from .models import (
    AgentEvent,
    Call,
    CallTurn,
    Campaign,
    Company,
    Complaint,
    Faq,
    Feedback,
    Journey,
    Passenger,
    Question,
)
from .timeutils import utcnow

IST_OFFSET = timedelta(hours=5, minutes=30)
DEMO_JOURNEY_ID = "jny_2060"

PASSENGER_SEED = [
    ("Aarav Deshpande", "hi"),
    ("Isha Kulkarni", "mr"),
    ("Rohan Mehta", "en"),
    ("Ananya Iyer", "en"),
    ("Kabir Shaikh", "hi"),
    ("Meera Joshi", "mr"),
    ("Aditya Patil", "mr"),
    ("Sara Khan", "hi"),
    ("Vivaan Rao", "en"),
    ("Nisha Pawar", "mr"),
    ("Arjun Nair", "en"),
    ("Diya Jadhav", "mr"),
    ("Rehan Ansari", "hi"),
    ("Tanvi Deshmukh", "mr"),
    ("Omkar Sawant", "mr"),
    ("Anika Sharma", "hi"),
    ("Farhan Qureshi", "hi"),
    ("Riya Gaikwad", "mr"),
    ("Pooja Shinde", "mr"),
    ("Yash Chavan", "mr"),
    ("Zoya Sheikh", "hi"),
    ("Karan Malhotra", "en"),
    ("Sneha Kamble", "mr"),
    ("Devendra More", "mr"),
    ("Aisha Siddiqui", "hi"),
    ("Nikhil Joshi", "en"),
    ("Pallavi Rane", "mr"),
    ("Sameer Naik", "en"),
    ("Ira Bhosale", "mr"),
    ("Manav Kapoor", "en"),
    ("Rutuja Salvi", "mr"),
    ("Imran Mulla", "hi"),
    ("Shreya Gokhale", "mr"),
    ("Varun Hegde", "en"),
    ("Kavya Patil", "mr"),
    ("Neel Bhatt", "en"),
]

ROUTES = [
    ("Pune", "Mumbai", "Pune → Mumbai"),
    ("Mumbai", "Pune", "Mumbai → Pune"),
    ("Mumbai", "Nashik", "Mumbai → Nashik"),
    ("Nashik", "Mumbai", "Nashik → Mumbai"),
    ("Pune", "Kolhapur", "Pune → Kolhapur"),
    ("Kolhapur", "Pune", "Kolhapur → Pune"),
    ("Thane", "Ahmednagar", "Thane → Ahmednagar"),
    ("Ahmednagar", "Thane", "Ahmednagar → Thane"),
]

SERVICES = ["Shivneri Express", "Deccan Voyager", "Konkan Rider", "Sahyadri Sleeper"]

COMPLAINT_TEXTS = {
    "punctuality": {
        "en": "The bus left about {delay} minutes late and nobody informed us.",
        "hi": "बस लगभग {delay} minutes late थी, और किसी ने हमें update नहीं दिया।",
        "mr": "Bus सुमारे {delay} minutes late निघाली, आणि कोणीही update दिला नाही.",
    },
    "cleanliness": {
        "en": "The washroom was not clean and the floor near my seat was sticky.",
        "hi": "Washroom clean नहीं था, और मेरी seat के पास floor sticky था।",
        "mr": "Washroom clean नव्हतं, आणि माझ्या seat जवळचा floor sticky होता.",
    },
    "safety": {
        "en": "The driver braked very hard near Talegaon. It did not feel safe.",
        "hi": "Talegaon के पास driver ने sudden brake लगाया। Safe feel नहीं हुआ।",
        "mr": "Talegaon जवळ driver ने sudden brake लावला. Safe वाटलं नाही.",
    },
    "staff": {
        "en": "The conductor was rude when I asked about the stop.",
        "hi": "Stop के बारे में पूछा तो conductor ने rude behaviour किया।",
        "mr": "Stop बद्दल विचारलं तर conductor ने rude behaviour केलं.",
    },
    "stops": {
        "en": "The boarding point changed at the last minute and there was no shelter.",
        "hi": "Boarding point last minute पर change हो गया, और वहाँ कोई shelter नहीं था।",
        "mr": "Boarding point last minute ला change झाला, आणि तिथे shelter नव्हतं.",
    },
    "bus_condition": {
        "en": "The AC stopped working for the last hour of the journey.",
        "hi": "Journey के last hour में AC काम नहीं कर रहा था।",
        "mr": "Journey च्या last hour मध्ये AC काम करत नव्हतं.",
    },
}

COMPLAINT_FOLLOWUP = {
    "punctuality": {
        "en": "I'm sorry about that. Was the delay communicated to you?",
        "hi": "Oh, sorry. Delay के बारे में आपको update मिला था?",
        "mr": "Oh, sorry. Delay बद्दल तुम्हाला update मिळाला होता का?",
    },
    "cleanliness": {
        "en": "I'm sorry to hear that. Did you report it to the crew?",
        "hi": "Oh, sorry. Crew को बताया था?",
        "mr": "Oh, sorry. Crew ला सांगितलं होतं का?",
    },
    "safety": {
        "en": "I'm sorry. Did you feel unsafe at any point?",
        "hi": "Sorry about that. कहीं unsafe feel हुआ?",
        "mr": "Sorry. कुठे unsafe वाटलं का?",
    },
    "staff": {
        "en": "I'm sorry about that. Would you like our support team to follow up?",
        "hi": "Sorry. Support team follow-up करे?",
        "mr": "Sorry. Support team follow-up करेल का?",
    },
    "stops": {
        "en": "I'm sorry. Which stop was affected?",
        "hi": "Sorry. कौन सा stop affected हुआ?",
        "mr": "Sorry. कोणतं stop affected झालं?",
    },
    "bus_condition": {
        "en": "I'm sorry. Did the crew try to fix it?",
        "hi": "Sorry. Crew ने fix करने की try की?",
        "mr": "Sorry. Crew ने fix करायची try केली का?",
    },
}

COMPLAINT_DETAIL = {
    "punctuality": {
        "en": "No, there was no message.",
        "hi": "नहीं, कोई message नहीं आया।",
        "mr": "नाही, काही message आला नाही.",
    },
    "cleanliness": {
        "en": "I told the conductor, but nothing was done.",
        "hi": "Conductor को बताया, but कुछ हुआ नहीं।",
        "mr": "Conductor ला सांगितलं, पण काही झालं नाही.",
    },
    "safety": {
        "en": "Yes, during the sudden braking.",
        "hi": "हाँ, sudden brake के time।",
        "mr": "हो, sudden brake च्या वेळी.",
    },
    "staff": {
        "en": "Yes, please.",
        "hi": "हाँ, please।",
        "mr": "हो, please.",
    },
    "stops": {
        "en": "The Wakad boarding point.",
        "hi": "Wakad boarding point।",
        "mr": "Wakad boarding point.",
    },
    "bus_condition": {
        "en": "They said it would be fixed at the next stop, but it wasn't.",
        "hi": "उन्होंने कहा next stop पर fix हो जाएगा, but नहीं हुआ।",
        "mr": "त्यांनी म्हणाले next stop ला fix होईल, पण झालं नाही.",
    },
}

FAQ_ROWS = [
    (
        "faq_refund",
        "Will I get a refund?",
        "Refunds for cancelled or downgraded services are processed to the original payment method within 5–7 working days. Our support team can check your booking.",
        "Cancel या downgrade सेवा के लिए refund 5–7 working days में original payment method पर आ जाता है। Support team आपकी booking check कर सकती है।",
        "Cancel किंवा downgrade सेवेसाठी refund 5–7 working days मध्ये original payment method वर येतो. Support team तुमचं booking check करू शकते.",
        ["refund", "रिफंड", "परतावा", "पैसे", "money", "cancelled", "cancel"],
    ),
    (
        "faq_lost_item",
        "I left something on the bus",
        "Please call our support line with your seat number and journey details. We will check with the depot and update you within 24 hours.",
        "Seat number और journey details के साथ support line पर call करें। हम depot से check करके 24 hours में update देंगे।",
        "Seat number आणि journey details घेऊन support line वर call करा. आम्ही depot कडून check करून 24 hours मध्ये update देऊ.",
        ["lost", "left", "bag", "luggage", "सामान", "बॅग", "खो", "forgot"],
    ),
    (
        "faq_seat_change",
        "Can I change my seat?",
        "Seat changes depend on availability. Please contact support before departure and we will try to accommodate you.",
        "Seat change availability पर depend करता है। Departure से पहले support से contact करें, हम try करेंगे।",
        "Seat change availability वर depend करतं. Departure च्या आधी support ला contact करा, आम्ही try करू.",
        ["seat", "change", "सीट", "जागा", "बदल", "booking"],
    ),
    (
        "faq_luggage",
        "How much luggage can I carry?",
        "Each passenger may carry up to 15 kg of luggage. Extra luggage is subject to space and a small charge.",
        "हर passenger 15 kg तक luggage ले सकता है। Extra luggage space और small charge पर depend करता है।",
        "प्रत्येक passenger 15 kg पर्यंत luggage घेऊ शकतो. Extra luggage space आणि थोड्या charge वर depend करतं.",
        ["luggage", "baggage", "weight", "सामान", "वजन", "15 kg"],
    ),
    (
        "faq_support",
        "Can someone call me back?",
        "Of course. Our support team can call you back on the number registered with your booking, usually within one working day.",
        "Of course. हमारी support team booking में registered number पर, usually एक working day में call कर सकती है।",
        "Of course. आमची support team booking मधील registered number वर, usually एका working day मध्ये call करू शकते.",
        ["call back", "callback", "support", "help", "मदत", "सहायता", "कॉल"],
    ),
]


def _utc_naive(value: datetime) -> datetime:
    return value.replace(tzinfo=None)


def _build_transcript(
    *,
    language: str,
    first_name: str,
    route: str,
    rating: int,
    complaint_category: str | None,
    complaint_text: str | None,
    follow_up: bool,
    delay_minutes: int,
    faq_answer: str | None = None,
) -> list[tuple[str, str]]:
    lang = language if language in {"en", "hi", "mr"} else "en"
    turns: list[tuple[str, str]] = []

    greeting = {
        "en": f"Hi {first_name}, this is Priya, an AI assistant from Sahyadri Roadways. Thanks for travelling with us today. Do you have two minutes to share how your journey was?",
        "hi": f"Hi {first_name}, मैं Priya बोल रही हूँ, Sahyadri Roadways से. आज की journey कैसी रही? 2 minutes बात कर सकते हैं?",
        "mr": f"Hi {first_name}, मी Priya बोलतेय, Sahyadri Roadways कडून. आजची journey कशी होती? 2 minutes बोलू शकता का?",
    }[lang]
    yes = {"en": "Yes, go ahead.", "hi": "हाँ, बोलिए।", "mr": "हो, बोला."}[lang]
    overall_q = {
        "en": "Overall, how would you rate the journey out of five?",
        "hi": "Overall, journey 5 में से कितनी रहेगी?",
        "mr": "Overall, journey 5 पैकी किती marks?",
    }[lang]

    if complaint_category and complaint_text:
        overall_a = {
            "en": f"{rating} out of five. {complaint_text}",
            "hi": f"{rating}/5. {complaint_text}",
            "mr": f"{rating}/5. {complaint_text}",
        }[lang]
    else:
        overall_a = {
            "en": f"{rating} out of five. The bus was comfortable and the crew was helpful.",
            "hi": f"{rating}/5. Bus comfortable थी और staff helpful था।",
            "mr": f"{rating}/5. Bus comfortable होती आणि staff helpful होता.",
        }[lang]

    turns.extend([("agent", greeting), ("passenger", yes), ("agent", overall_q), ("passenger", overall_a)])

    if complaint_category:
        follow_q = COMPLAINT_FOLLOWUP[complaint_category][lang]
        detail = COMPLAINT_DETAIL[complaint_category][lang]
        turns.extend([("agent", follow_q), ("passenger", detail)])

    cleanliness_q = {
        "en": "Thanks. How was the cleanliness on board?",
        "hi": "Thanks. Bus की cleanliness कैसी थी?",
        "mr": "Thanks. Bus ची cleanliness कशी होती?",
    }[lang]
    cleanliness_bad = complaint_category == "cleanliness"
    cleanliness_a = {
        "en": "The washroom was not clean." if cleanliness_bad else "It was clean.",
        "hi": "Washroom clean नहीं था।" if cleanliness_bad else "Clean थी।",
        "mr": "Washroom clean नव्हतं." if cleanliness_bad else "Clean होती.",
    }[lang]

    safety_q = {
        "en": "Did you feel safe during the journey?",
        "hi": "आपको journey में safe feel हुआ?",
        "mr": "तुम्हाला journey मध्ये safe वाटलं?",
    }[lang]
    safety_bad = complaint_category == "safety"
    safety_a = {
        "en": "Not at one point, because of the sudden braking." if safety_bad else "Yes, I did.",
        "hi": "एक बार नहीं, sudden brake की वजह से।" if safety_bad else "हाँ, safe था।",
        "mr": "एकदा नाही, sudden brake मुळे." if safety_bad else "हो, safe होतं.",
    }[lang]

    punctuality_q = {
        "en": "And was the bus on time?",
        "hi": "Bus time पर चली?",
        "mr": "Bus time वर निघाली?",
    }[lang]
    punctuality_bad = complaint_category == "punctuality" or delay_minutes >= 20
    punctuality_a = {
        "en": "No, it was late." if punctuality_bad else "Yes, it left on time.",
        "hi": f"नहीं, {delay_minutes or 25} minutes late चली।" if punctuality_bad else "हाँ, time पर।",
        "mr": f"नाही, {delay_minutes or 25} minutes late निघाली." if punctuality_bad else "हो, time वर.",
    }[lang]

    staff_q = {
        "en": "How were the driver and conductor?",
        "hi": "Driver और conductor का behaviour कैसा था?",
        "mr": "Driver आणि conductor चं behaviour कसं होतं?",
    }[lang]
    staff_bad = complaint_category == "staff"
    staff_a = {
        "en": "The conductor was not helpful." if staff_bad else "They were helpful.",
        "hi": "Conductor का behaviour ठीक नहीं था।" if staff_bad else "दोनों helpful थे।",
        "mr": "Conductor चं behaviour ठीक नव्हतं." if staff_bad else "दोघे helpful होते.",
    }[lang]

    turns.extend(
        [
            ("agent", cleanliness_q),
            ("passenger", cleanliness_a),
            ("agent", safety_q),
            ("passenger", safety_a),
            ("agent", punctuality_q),
            ("passenger", punctuality_a),
            ("agent", staff_q),
            ("passenger", staff_a),
        ]
    )

    if faq_answer:
        faq_q = {
            "en": "One last thing — will I get a refund?",
            "hi": "एक last thing — refund मिलेगा?",
            "mr": "शेवटची एक गोष्ट — refund मिळेल का?",
        }[lang]
        turns.extend([("passenger", faq_q), ("agent", faq_answer)])

    if complaint_category:
        callback_q = {
            "en": "Would you like our support team to call you about this?",
            "hi": "Support team आपको इस बारे में call करे?",
            "mr": "Support team तुम्हाला याबद्दल call करेल का?",
        }[lang]
        callback_a = {
            "en": "Yes, please." if follow_up else "No, just note it.",
            "hi": "हाँ, please।" if follow_up else "नहीं, just note कर लीजिए।",
            "mr": "हो, please." if follow_up else "नाही, just note करा.",
        }[lang]
        turns.extend([("agent", callback_q), ("passenger", callback_a)])

    closing = {
        "en": f"Thanks {first_name}. Overall {rating}/5 noted. Have a good day.",
        "hi": f"Thanks {first_name}. Overall {rating}/5 note कर लिया. Have a good day!",
        "mr": f"Thanks {first_name}. Overall {rating}/5 नोंद केलं. Have a good day!",
    }[lang]
    thanks = {"en": "Thanks.", "hi": "Thanks.", "mr": "Thanks."}[lang]
    turns.extend([("agent", closing), ("passenger", thanks)])
    return turns


def _summary(rating: int, complaint_category: str | None, follow_up: bool, faq_asked: bool) -> str:
    if complaint_category:
        labels = {
            "punctuality": "punctuality",
            "cleanliness": "cleanliness",
            "safety": "safety",
            "staff": "staff behaviour",
            "stops": "boarding/stops",
            "bus_condition": "bus condition",
        }
        return (
            f"Overall {rating}/5. Passenger raised a {labels[complaint_category]} issue. "
            f"Callback {'requested' if follow_up else 'not requested'}. "
            f"{'FAQ answer was provided during the call.' if faq_asked else ''}"
        ).strip()
    return (
        f"Overall {rating}/5. Passenger was positive about the journey and the crew. "
        f"{'FAQ answer was provided during the call.' if faq_asked else 'No complaint raised.'}"
    )


def _refresh_demo_copy(db: Session) -> None:
    """Keep demo copy current without wiping live call history."""
    for faq_id, question, answer_en, answer_hi, answer_mr, keywords in FAQ_ROWS:
        faq = db.get(Faq, faq_id)
        if not faq:
            continue
        faq.question = question
        faq.answer_en = answer_en
        faq.answer_hi = answer_hi
        faq.answer_mr = answer_mr
        faq.keywords = keywords

    question_labels = {
        "overall": ("Overall journey rating", "Overall journey rating"),
        "cleanliness": ("Bus cleanliness", "Bus cleanliness"),
        "safety": ("Safety", "Safety"),
        "punctuality": ("Time पर चलना", "Time वर निघणं"),
        "bus_condition": ("Bus condition", "Bus condition"),
        "stops": ("Boarding और stops", "Boarding आणि stops"),
        "staff": ("Driver/conductor behaviour", "Driver/conductor behaviour"),
    }
    for question in db.scalars(select(Question)).all():
        labels = question_labels.get(question.key)
        if labels:
            question.label_hi, question.label_mr = labels

    seeded_calls = db.scalars(
        select(Call).where(
            Call.provider_call_id.like("mock_call_%"),
            Call.status == "completed",
        )
    ).all()
    for call in seeded_calls:
        if not call.feedback or not call.journey or not call.passenger:
            continue
        language = call.language if call.language in {"en", "hi", "mr"} else "en"
        category = call.complaint.category if call.complaint else None
        complaint_text = (
            COMPLAINT_TEXTS[category][language].format(delay=call.journey.delay_minutes or 25)
            if category
            else None
        )
        faq_used = any(event.tool == "lookup_faq" for event in call.events)
        faq_answer = None
        if faq_used:
            faq_row = next(row for row in FAQ_ROWS if row[0] == "faq_refund")
            faq_answer = {"en": faq_row[2], "hi": faq_row[3], "mr": faq_row[4]}[language]
        turns = _build_transcript(
            language=language,
            first_name=call.passenger.name.split()[0],
            route=call.journey.route,
            rating=call.feedback.overall_rating or 4,
            complaint_category=category,
            complaint_text=complaint_text,
            follow_up=bool(call.complaint and call.complaint.follow_up_requested),
            delay_minutes=call.journey.delay_minutes,
            faq_answer=faq_answer,
        )
        call.turns.clear()
        db.flush()
        for turn_index, (speaker, text) in enumerate(turns):
            db.add(
                CallTurn(
                    id=f"turn_{call.id}_{turn_index + 1:02d}",
                    call_id=call.id,
                    sequence=turn_index,
                    speaker=speaker,
                    text=text,
                    language=language,
                    at_ms=turn_index * 6100,
                )
            )
        if call.complaint and complaint_text:
            call.complaint.description = complaint_text
        if complaint_text:
            call.feedback.suggestion = complaint_text
    db.commit()


def seed_database() -> None:
    with SessionLocal() as db:
        if db.scalar(select(func.count(Company.id))) > 0:
            _refresh_demo_copy(db)
            return
        rng = random.Random(42)
        now = utcnow().replace(tzinfo=None)

        company = Company(
            id="cmp_sahyadri",
            name="Sahyadri Roadways",
            short_name="Sahyadri",
            support_phone="+91 22 0000 0000",
            timezone="Asia/Kolkata",
            brand_color="#0f3d2e",
        )
        campaign = Campaign(
            id="cmpg_post_journey",
            name="Post-journey feedback",
            status="active",
            call_window_start="10:00",
            call_window_end="19:00",
            max_attempts=2,
            retry_delay_minutes=45,
            daily_cap=120,
            languages=["en", "hi", "mr"],
        )
        questions = [
            Question(
                id="q_overall",
                key="overall",
                label_en="Overall journey rating",
                label_hi="Overall journey rating",
                label_mr="Overall journey rating",
                sort_order=0,
            ),
            Question(
                id="q_cleanliness",
                key="cleanliness",
                label_en="Cleanliness",
                label_hi="Bus cleanliness",
                label_mr="Bus cleanliness",
                sort_order=1,
            ),
            Question(
                id="q_safety",
                key="safety",
                label_en="Safety",
                label_hi="Safety",
                label_mr="Safety",
                sort_order=2,
            ),
            Question(
                id="q_punctuality",
                key="punctuality",
                label_en="Punctuality",
                label_hi="Time पर चलना",
                label_mr="Time वर निघणं",
                sort_order=3,
            ),
            Question(
                id="q_bus_condition",
                key="bus_condition",
                label_en="Bus condition",
                label_hi="Bus condition",
                label_mr="Bus condition",
                sort_order=4,
            ),
            Question(
                id="q_stops",
                key="stops",
                label_en="Boarding and stops",
                label_hi="Boarding और stops",
                label_mr="Boarding आणि stops",
                sort_order=5,
            ),
            Question(
                id="q_staff",
                key="staff",
                label_en="Driver and conductor behaviour",
                label_hi="Driver/conductor behaviour",
                label_mr="Driver/conductor behaviour",
                sort_order=6,
            ),
        ]
        faqs = [
            Faq(
                id=row[0],
                question=row[1],
                answer_en=row[2],
                answer_hi=row[3],
                answer_mr=row[4],
                keywords=row[5],
            )
            for row in FAQ_ROWS
        ]

        passengers: list[Passenger] = []
        for index, (name, language) in enumerate(PASSENGER_SEED):
            consent = "granted" if index < 33 else ("pending" if index == 33 else "opted_out")
            passengers.append(
                Passenger(
                    id=f"psg_{index + 1:03d}",
                    name=name,
                    phone_e164=f"+91990000{index + 1:04d}",
                    is_demo_number=True,
                    preferred_language=language,
                    consent_status=consent,
                    opted_out_at=now - timedelta(days=4) if consent == "opted_out" else None,
                )
            )

        db.add_all([company, campaign, *questions, *faqs, *passengers])
        db.flush()

        journeys: list[Journey] = []
        for index in range(60):
            passenger = passengers[0] if index == 59 else passengers[index % len(passengers)]
            route = ("Pune", "Mumbai", "Pune → Mumbai") if index == 59 else ROUTES[index % len(ROUTES)]
            is_demo = index == 59
            days_ago = 0 if is_demo else index % 14
            scheduled = now - timedelta(days=days_ago, hours=(index % 7) + 2, minutes=(index * 11) % 60)
            delay = 25 if is_demo else [0, 0, 0, 0, 0, 15, 25, 40, 70][index % 9]
            actual = scheduled + timedelta(minutes=delay)
            completed = actual + timedelta(hours=4, minutes=(index * 7) % 90)
            if completed > now:
                completed = now - timedelta(hours=1, minutes=index % 50)
                actual = completed - timedelta(hours=4)
                scheduled = actual - timedelta(minutes=delay)
            journeys.append(
                Journey(
                    id=f"jny_{2001 + index}",
                    passenger_id=passenger.id,
                    route=route[2],
                    origin=route[0],
                    destination=route[1],
                    service_name="Deccan Voyager" if index == 59 else SERVICES[index % len(SERVICES)],
                    bus_number=f"MH-{12 + index % 9:02d}-{chr(65 + index % 26)}{chr(65 + (index * 3) % 26)}-{1000 + index}",
                    seat=f"{index % 12 + 1}{chr(65 + index % 4)}",
                    scheduled_departure=_utc_naive(scheduled),
                    actual_departure=_utc_naive(actual),
                    completed_at=_utc_naive(completed),
                    delay_minutes=delay,
                    status="completed",
                )
            )

        db.add_all(journeys)
        db.flush()

        eligible = [
            journey
            for journey in journeys
            if journey.passenger_id != "psg_034"
            and journey.passenger_id != "psg_035"
            and journey.passenger_id != "psg_036"
            and journey.id != DEMO_JOURNEY_ID
        ]
        selected = rng.sample(eligible, 42)
        statuses = ["completed"] * 22 + ["no_answer"] * 11 + ["declined"] * 5 + ["failed"] * 4
        rng.shuffle(statuses)
        complaint_categories = ["punctuality", "cleanliness", "safety", "staff", "stops", "bus_condition"]
        complaint_statuses = ["open", "open", "open", "in_review", "in_review", "resolved"]
        complaint_index = 0
        faq_used = False

        for index, (journey, status) in enumerate(zip(selected, statuses)):
            passenger = next(p for p in passengers if p.id == journey.passenger_id)
            call_id = f"call_{4001 + index}"
            start = journey.completed_at + timedelta(minutes=25 + (index * 17) % 90)
            if start > now:
                start = now - timedelta(minutes=30 + index % 20)
            duration = 0
            if status == "completed":
                duration = rng.randint(96, 174)
            elif status == "declined":
                duration = rng.randint(12, 28)
            end = start + timedelta(seconds=duration)
            language = passenger.preferred_language if rng.random() < 0.55 else rng.choice(["en", "hi", "mr"])
            call = Call(
                id=call_id,
                journey_id=journey.id,
                passenger_id=passenger.id,
                campaign_id=campaign.id,
                mode="mock",
                provider="mock",
                provider_call_id=f"mock_{call_id}",
                status=status,
                language=language,
                recipient_phone=passenger.phone_e164,
                is_test=False,
                attempt_number=1 if index < 38 else 2,
                started_at=start,
                ended_at=end,
                duration_seconds=duration,
                cost_currency="INR",
                created_at=start,
            )
            db.add(call)
            db.flush()

            if status == "completed":
                category = complaint_categories[complaint_index] if complaint_index < 6 else None
                if category:
                    rating = [2, 3, 4, 2, 3, 4][complaint_index]
                    follow_up = complaint_index != 3
                    complaint_index += 1
                else:
                    rating = rng.choices([5, 4, 3], weights=[58, 34, 8])[0]
                    follow_up = False
                delay = journey.delay_minutes
                complaint_text = (
                    COMPLAINT_TEXTS[category][language].format(delay=delay or 25) if category else None
                )
                faq_answer = None
                if not faq_used:
                    faq_used = True
                    faq_row = next(row for row in FAQ_ROWS if row[0] == "faq_refund")
                    faq_answer = {"en": faq_row[2], "hi": faq_row[3], "mr": faq_row[4]}[language]
                turns = _build_transcript(
                    language=language,
                    first_name=passenger.name.split()[0],
                    route=journey.route,
                    rating=rating,
                    complaint_category=category,
                    complaint_text=complaint_text,
                    follow_up=follow_up,
                    delay_minutes=delay,
                    faq_answer=faq_answer,
                )
                for turn_index, (speaker, text) in enumerate(turns):
                    db.add(
                        CallTurn(
                            id=f"turn_{call_id}_{turn_index + 1:02d}",
                            call_id=call_id,
                            sequence=turn_index,
                            speaker=speaker,
                            text=text,
                            language=language,
                            at_ms=turn_index * 6100,
                        )
                    )

                ratings = {
                    "overall": rating,
                    "cleanliness": 5 if category != "cleanliness" else 2,
                    "safety": 5 if category != "safety" else 1,
                    "punctuality": 5 if category != "punctuality" and delay < 20 else 2,
                    "bus_condition": 5 if category != "bus_condition" else 1,
                    "stops": 5 if category != "stops" else 2,
                    "staff": 5 if category != "staff" else 2,
                }
                if not category:
                    ratings = {key: rng.choice([4, 5]) for key in ratings}
                    ratings["overall"] = rating
                db.add(
                    Feedback(
                        id=f"fb_{call_id}",
                        call_id=call_id,
                        overall_rating=ratings["overall"],
                        cleanliness_rating=ratings["cleanliness"],
                        safety_rating=ratings["safety"],
                        punctuality_rating=ratings["punctuality"],
                        bus_condition_rating=ratings["bus_condition"],
                        stops_rating=ratings["stops"],
                        staff_rating=ratings["staff"],
                        would_recommend=rating >= 4,
                        suggestion=complaint_text,
                    )
                )
                if category:
                    db.add(
                        Complaint(
                            id=f"compl_{call_id}",
                            call_id=call_id,
                            category=category,
                            severity="high" if category in {"safety", "staff"} else "medium",
                            description=complaint_text or "",
                            follow_up_requested=follow_up,
                            status=complaint_statuses[complaint_index - 1],
                        )
                    )
                call.summary = _summary(rating, category, follow_up, bool(faq_answer))
                call.sentiment = "positive" if rating >= 4 else ("neutral" if rating == 3 else "negative")
                call.provider_data = {"seed": True, "category": category}
                db.add(
                    AgentEvent(
                        call_id=call_id,
                        tool="get_journey_context",
                        request={"journey_id": journey.id},
                        response={
                            "route": journey.route,
                            "passenger_name": passenger.name,
                            "delay_minutes": journey.delay_minutes,
                        },
                        latency_ms=42,
                    )
                )
                if faq_answer:
                    db.add(
                        AgentEvent(
                            call_id=call_id,
                            tool="lookup_faq",
                            request={"query": "refund"},
                            response={"answer": faq_answer[:160]},
                            latency_ms=67,
                        )
                    )
                db.add(
                    AgentEvent(
                        call_id=call_id,
                        tool="record_feedback",
                        request={"call_id": call_id},
                        response={"saved": True, "overall_rating": rating},
                        latency_ms=51,
                    )
                )
                if category:
                    db.add(
                        AgentEvent(
                            call_id=call_id,
                            tool="flag_complaint",
                            request={"call_id": call_id, "category": category},
                            response={"saved": True, "follow_up_requested": follow_up},
                            latency_ms=58,
                        )
                    )
            else:
                call.summary = {
                    "no_answer": "No answer after the second attempt.",
                    "declined": "Passenger declined the feedback call.",
                    "failed": "Call failed before connecting.",
                }[status]

        db.commit()
