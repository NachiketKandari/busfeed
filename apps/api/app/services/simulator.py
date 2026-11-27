from __future__ import annotations

import re
import uuid
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import AgentEvent, Call, CallTurn, Complaint, Feedback, Journey, Passenger
from ..timeutils import utcnow
from .faq import find_faq

RATING_ORDER = ["overall", "cleanliness", "safety", "punctuality", "bus_condition", "stops", "staff"]

COPY = {
    "en": {
        "greeting": "Hi {name}, this is Priya, an AI assistant from Sahyadri Roadways. Thank you for travelling with us on the {route} service. Do you have two minutes to share how your journey was?",
        "consent_yes": "Thank you. Overall, how would you rate the journey out of five?",
        "consent_no": "No problem at all. Thank you for your time.",
        "questions": {
            "overall": "Overall, how would you rate the journey out of five?",
            "cleanliness": "How was the cleanliness on board?",
            "safety": "Did you feel safe throughout the journey?",
            "punctuality": "Was the bus on time?",
            "bus_condition": "How was the condition of the bus?",
            "stops": "How was the boarding experience and the stops?",
            "staff": "How was the driver and conductor?",
        },
        "ack": "Thank you.",
        "complaint_intro": "I'm sorry to hear that. Could you tell me what happened?",
        "callback_q": "Would you like our support team to call you about this?",
        "extra_q": "Is there anything else you'd like me to note, or any question about the company?",
        "anything_else": "Anything else?",
        "faq_fallback": "I don't have that detail with me, but I can ask our support team to follow up.",
        "retry": "Sorry, I didn't catch a number. Was it one, two, three, four or five?",
        "skip": "No problem, we'll skip that one.",
        "confirmed": "Thank you, {name}. I have your overall rating as {overall} out of five{complaint_clause}. Does that sound right?",
        "no_rating": "Thank you, {name}. I don't have an overall rating, but I have your notes{complaint_clause}. Does that sound right?",
        "complaint_clause": ", and I've noted your {category} complaint",
        "correction": "Of course. What should I change?",
        "closing": "Thank you for your time. Have a good day.",
        "opt_out": "I understand. I've removed you from our feedback calls. Thank you.",
        "ended": "Thank you. I've saved what you shared.",
        "summary": "I've saved your feedback.",
        "category_labels": {
            "punctuality": "punctuality",
            "cleanliness": "cleanliness",
            "safety": "safety",
            "staff": "staff behaviour",
            "stops": "boarding and stop",
            "bus_condition": "bus condition",
        },
    },
    "hi": {
        "greeting": "नमस्ते {name}, मैं प्रिया बोल रही हूँ, साह्यद्री रोडवेज की AI सहायक। {route} सेवा में हमारे साथ यात्रा करने के लिए धन्यवाद। क्या आप अपनी यात्रा के बारे में दो मिनट बात कर सकते हैं?",
        "consent_yes": "धन्यवाद। आप इस यात्रा को पाँच में से कितने अंक देंगे?",
        "consent_no": "कोई बात नहीं। आपके समय के लिए धन्यवाद।",
        "questions": {
            "overall": "आप इस यात्रा को पाँच में से कितने अंक देंगे?",
            "cleanliness": "बस की सफ़ाई कैसी थी?",
            "safety": "यात्रा में आपको सुरक्षित महसूस हुआ?",
            "punctuality": "बस समय पर चली?",
            "bus_condition": "बस की स्थिति कैसी थी?",
            "stops": "बोर्डिंग और स्टॉप का अनुभव कैसा था?",
            "staff": "ड्राइवर और कंडक्टर का व्यवहार कैसा था?",
        },
        "ack": "धन्यवाद।",
        "complaint_intro": "मुझे खेद है। क्या आप बता सकते हैं क्या हुआ?",
        "callback_q": "क्या आप चाहेंगे कि हमारी सहायता टीम आपको इस बारे में कॉल करे?",
        "extra_q": "क्या आप कुछ और नोट कराना चाहेंगे, या कंपनी के बारे में कोई सवाल पूछना चाहेंगे?",
        "anything_else": "कुछ और?",
        "faq_fallback": "यह जानकारी मेरे पास नहीं है, लेकिन मैं हमारी सहायता टीम से फ़ॉलो-अप के लिए कह सकती हूँ।",
        "retry": "माफ़ कीजिए, अंक समझ नहीं आए। एक, दो, तीन, चार या पाँच?",
        "skip": "कोई बात नहीं, हम इसे छोड़ देते हैं।",
        "confirmed": "धन्यवाद {name}। आपकी कुल रेटिंग पाँच में से {overall} है{complaint_clause}। क्या यह सही है?",
        "no_rating": "धन्यवाद {name}। कुल रेटिंग दर्ज नहीं हुई, लेकिन आपकी बातें नोट कर ली हैं{complaint_clause}। क्या यह सही है?",
        "complaint_clause": ", और आपकी {category} शिकायत नोट कर ली है",
        "correction": "बिल्कुल। मुझे क्या बदलना चाहिए?",
        "closing": "आपके समय के लिए धन्यवाद। आपका दिन शुभ हो।",
        "opt_out": "मैं समझती हूँ। मैंने आपको हमारे फ़ीडबैक कॉल से हटा दिया है। धन्यवाद।",
        "ended": "धन्यवाद। मैंने आपकी बातें सहेज ली हैं।",
        "summary": "मैंने आपका फ़ीडबैक सहेज लिया है।",
        "category_labels": {
            "punctuality": "देरी",
            "cleanliness": "सफ़ाई",
            "safety": "सुरक्षा",
            "staff": "स्टाफ व्यवहार",
            "stops": "बोर्डिंग और स्टॉप",
            "bus_condition": "बस की स्थिति",
        },
    },
    "mr": {
        "greeting": "नमस्कार {name}, मी प्रिया बोलत आहे, सह्याद्री रोडवेजची AI सहाय्यक. {route} सेवेत आमच्यासोबत प्रवास केल्याबद्दल धन्यवाद. तुमच्या प्रवासाबद्दल दोन मिनिटे बोलू शकता का?",
        "consent_yes": "धन्यवाद. तुम्ही या प्रवासाला पाचपैकी किती गुण देईल?",
        "consent_no": "काही हरकत नाही. तुमच्या वेळाबद्दल धन्यवाद.",
        "questions": {
            "overall": "तुम्ही या प्रवासाला पाचपैकी किती गुण देईल?",
            "cleanliness": "बसची स्वच्छता कशी होती?",
            "safety": "प्रवासात तुम्हाला सुरक्षित वाटले का?",
            "punctuality": "बस वेळेवर निघाली का?",
            "bus_condition": "बसची स्थिती कशी होती?",
            "stops": "बोर्डिंग आणि थांब्यांचा अनुभव कसा होता?",
            "staff": "चालक आणि वाहकाचे वर्तन कसे होते?",
        },
        "ack": "धन्यवाद.",
        "complaint_intro": "मला वाईट वाटते. काय झाले ते सांगू शकता का?",
        "callback_q": "याबद्दल आमची सहाय्य टीम तुम्हाला कॉल करावी का?",
        "extra_q": "आणखी काही नोंदवायचे आहे का, किंवा कंपनीबद्दल काही प्रश्न विचारायचा आहे का?",
        "anything_else": "आणखी काही?",
        "faq_fallback": "ही माहिती माझ्याकडे नाही, पण मी आमच्या सहाय्य टीमला फॉलो-अपसाठी सांगू शकते.",
        "retry": "माफ करा, गुण समजले नाहीत. एक, दोन, तीन, चार की पाच?",
        "skip": "काही हरकत नाही, हे वगळू.",
        "confirmed": "धन्यवाद {name}. तुमची एकूण रेटिंग पाचपैकी {overall} आहे{complaint_clause}. बरोबर आहे का?",
        "no_rating": "धन्यवाद {name}. एकूण रेटिंग नोंदवली नाही, पण तुमच्या नोंदी घेतल्या आहेत{complaint_clause}. बरोबर आहे का?",
        "complaint_clause": ", आणि तुमची {category} तक्रार नोंदवली आहे",
        "correction": "अर्थात. मी काय बदलू?",
        "closing": "तुमच्या वेळाबद्दल धन्यवाद. तुमचा दिवस चांगला जावो.",
        "opt_out": "मला समजले. मी तुम्हाला आमच्या फीडबॅक कॉलमधून काढून टाकले आहे. धन्यवाद.",
        "ended": "धन्यवाद. मी तुमच्या नोंदी जतन केल्या आहेत.",
        "summary": "मी तुमचा फीडबॅक जतन केला आहे.",
        "category_labels": {
            "punctuality": "उशीर",
            "cleanliness": "स्वच्छता",
            "safety": "सुरक्षा",
            "staff": "कर्मचारी वर्तन",
            "stops": "बोर्डिंग आणि थांबे",
            "bus_condition": "बसची स्थिती",
        },
    },
}

QUICK_REPLIES = {
    "en": {
        "consent": ["Yes, go ahead", "No, not now"],
        "rating": ["5", "4", "3", "2", "1", "Skip"],
        "complaint_intro": ["The bus was late", "Cleanliness was poor", "I felt unsafe", "Staff behaviour"],
        "callback": ["Yes, please call me", "No, just note it"],
        "extra": ["That's all", "Refund policy", "Lost item"],
        "confirm": ["Yes, that's correct", "No, change something"],
        "correction": ["Change overall rating to 5", "That's fine"],
        "done": [],
    },
    "hi": {
        "consent": ["हाँ, बोलिए", "नहीं, अभी नहीं"],
        "rating": ["5", "4", "3", "2", "1", "छोड़ें"],
        "complaint_intro": ["बस देर से चली", "सफ़ाई ठीक नहीं थी", "सुरक्षित महसूस नहीं हुआ", "स्टाफ का व्यवहार"],
        "callback": ["हाँ, कॉल कीजिए", "नहीं, नोट कर लीजिए"],
        "extra": ["बस इतना ही", "रिफंड नीति", "खोया सामान"],
        "confirm": ["हाँ, सही है", "नहीं, कुछ बदलना है"],
        "correction": ["कुल रेटिंग 5 कर दीजिए", "ठीक है"],
        "done": [],
    },
    "mr": {
        "consent": ["हो, बोला", "नाही, आत्ता नाही"],
        "rating": ["5", "4", "3", "2", "1", "वगळा"],
        "complaint_intro": ["बस उशिरा निघाली", "स्वच्छता ठीक नव्हती", "सुरक्षित वाटले नाही", "कर्मचारी वर्तन"],
        "callback": ["हो, कॉल करा", "नाही, नोंद करा"],
        "extra": ["इतकेच", "परतावा धोरण", "हरवलेले सामान"],
        "confirm": ["हो, बरोबर आहे", "नाही, काही बदलायचे आहे"],
        "correction": ["एकूण रेटिंग 5 करा", "ठीक आहे"],
        "done": [],
    },
}

SESSIONS: dict[str, dict] = {}

CATEGORY_KEYWORDS = {
    "punctuality": ["late", "delay", "delayed", "time", "देर", "उशीर", "समय", "वेळ"],
    "cleanliness": ["clean", "dirty", "washroom", "toilet", "सफ़ाई", "स्वच्छ", "गंदा", "गंदे"],
    "safety": ["unsafe", "brake", "safety", "सुरक्षा", "सुरक्षित", "ब्रेक", "भीती"],
    "staff": ["conductor", "driver", "staff", "behaviour", "behavior", "कंडक्टर", "ड्राइवर", "वाहक", "चालक", "वर्तन"],
    "stops": ["stop", "boarding", "shelter", "स्टॉप", "थांबा", "बोर्डिंग"],
    "bus_condition": ["ac", "seat", "broken", "condition", "एसी", "सीट", "स्थिति", "स्थिती"],
}

YES_WORDS = {"yes", "yeah", "yep", "sure", "ok", "okay", "haan", "ha", "हाँ", "हां", "हो", "होय", "बरं"}
NO_WORDS = {"no", "nope", "nah", "not", "nahi", "नहीं", "नाही", "नको", "अभी नहीं", "आत्ता नाही"}
SKIP_WORDS = {"skip", "pass", "छोड़ें", "छोड़", "वगळा", "वगळ", "don't know", "pata nahi", "माहीत नाही"}
OPT_OUT_WORDS = {
    "stop calling",
    "don't call",
    "do not call",
    "remove me",
    "opt out",
    "unsubscribe",
    "बंद करो",
    "मत करो",
    "कॉल न करें",
    "हटा दो",
    "कॉल करू नका",
    "काढून टाका",
}
NOTHING_EXACT = {
    "no",
    "nothing",
    "that's all",
    "thats all",
    "no thanks",
    "no thank you",
    "nahi",
    "नहीं",
    "नाही",
    "कुछ नहीं",
    "काही नाही",
    "बस इतना ही",
    "इतकेच",
}

RATING_WORDS = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "ek": 1,
    "do": 2,
    "teen": 3,
    "char": 4,
    "paanch": 5,
    "एक": 1,
    "दो": 2,
    "तीन": 3,
    "चार": 4,
    "पाँच": 5,
    "पांच": 5,
    "दोन": 2,
    "पाच": 5,
}


class SimulatorError(Exception):
    pass


def reset_sessions() -> None:
    SESSIONS.clear()


def _first_name(name: str) -> str:
    return name.split()[0] if name.split() else name


def _add_turn(db: Session, session: dict, speaker: str, text: str) -> dict:
    sequence = session["turn_seq"]
    session["turn_seq"] += 1
    db.add(
        CallTurn(
            id=f"turn_{session['call_id']}_{sequence + 1:02d}",
            call_id=session["call_id"],
            sequence=sequence,
            speaker=speaker,
            text=text,
            language=session["language"],
            at_ms=int((utcnow() - session["started_at"]).total_seconds() * 1000),
        )
    )
    return {"speaker": speaker, "text": text, "language": session["language"]}


def _add_event(
    db: Session,
    session: dict,
    tool: str,
    request: dict,
    response: dict,
    latency_ms: int,
) -> None:
    db.add(
        AgentEvent(
            call_id=session["call_id"],
            tool=tool,
            request=request,
            response=response,
            latency_ms=latency_ms,
        )
    )


def _tool_list(db: Session, call_id: str) -> list[dict]:
    events = db.scalars(
        select(AgentEvent).where(AgentEvent.call_id == call_id).order_by(AgentEvent.id)
    ).all()
    return [
        {
            "tool": event.tool,
            "label": event.tool.replace("_", " ").title(),
            "latency_ms": event.latency_ms,
            "at": event.created_at.isoformat() + "Z",
        }
        for event in events
    ]


def _parse_rating(text: str) -> int | None:
    match = re.search(r"(?<!\d)([1-5])(?!\d)", text)
    if match:
        return int(match.group(1))
    lowered = text.lower()
    for word, value in RATING_WORDS.items():
        if re.search(rf"(?<!\w){re.escape(word)}(?!\w)", lowered):
            return value
    return None


def _has_word(text: str, word: str) -> bool:
    return bool(re.search(rf"(?<!\w){re.escape(word.lower())}(?!\w)", text.lower()))


def _is_yes(text: str) -> bool:
    return any(_has_word(text, word) for word in YES_WORDS)


def _is_no(text: str) -> bool:
    return any(_has_word(text, word) for word in NO_WORDS)


def _is_skip(text: str) -> bool:
    return any(_has_word(text, word) for word in SKIP_WORDS)


def _is_opt_out(text: str) -> bool:
    lowered = text.lower()
    return any(word in lowered for word in OPT_OUT_WORDS)


def _is_nothing(text: str) -> bool:
    lowered = text.lower().strip().rstrip(".!?।")
    if lowered in NOTHING_EXACT:
        return True
    tokens = lowered.split()
    return len(tokens) <= 4 and any(word in {"nothing", "that's all", "thats all"} for word in tokens)


def _detect_category(text: str) -> str | None:
    for category, keywords in CATEGORY_KEYWORDS.items():
        if any(_has_word(text, keyword) or (len(keyword.split()) > 1 and keyword in text.lower()) for keyword in keywords):
            return category
    return None


def _question_text(session: dict, state: str) -> str:
    copy = COPY[session["language"]]
    if state in copy["questions"]:
        return copy["questions"][state]
    if state == "consent":
        return copy["greeting"].format(
            name=_first_name(session["passenger_name"]),
            route=session["route"],
        )
    if state == "complaint_followup":
        return copy["complaint_intro"]
    if state == "callback":
        return copy["callback_q"]
    if state == "extra":
        return copy["extra_q"]
    if state == "confirm":
        return _confirm_text(session)
    if state == "correction":
        return copy["correction"]
    return copy["closing"]


def _confirm_text(session: dict) -> str:
    copy = COPY[session["language"]]
    complaint = session.get("complaint")
    clause = ""
    if complaint:
        clause = copy["complaint_clause"].format(
            category=copy["category_labels"].get(complaint["category"], complaint["category"])
        )
    overall = session["ratings"].get("overall")
    if overall:
        return copy["confirmed"].format(
            name=_first_name(session["passenger_name"]),
            overall=overall,
            complaint_clause=clause,
        )
    return copy["no_rating"].format(
        name=_first_name(session["passenger_name"]),
        complaint_clause=clause,
    )


def _quick_replies(session: dict) -> list[str]:
    state = session["state"]
    lang = session["language"]
    if state in RATING_ORDER:
        return QUICK_REPLIES[lang]["rating"]
    if state == "consent":
        return QUICK_REPLIES[lang]["consent"]
    if state == "complaint_followup":
        return QUICK_REPLIES[lang]["complaint_intro"]
    if state == "callback":
        return QUICK_REPLIES[lang]["callback"]
    if state == "extra":
        return QUICK_REPLIES[lang]["extra"]
    if state == "confirm":
        return QUICK_REPLIES[lang]["confirm"]
    if state == "correction":
        return QUICK_REPLIES[lang]["correction"]
    return QUICK_REPLIES[lang]["done"]


def _next_rating_state(state: str) -> str | None:
    try:
        index = RATING_ORDER.index(state)
    except ValueError:
        return None
    return RATING_ORDER[index + 1] if index + 1 < len(RATING_ORDER) else None


def _lowest_category(session: dict) -> str | None:
    scored = [
        (session["ratings"].get(key), key)
        for key in RATING_ORDER[1:]
        if session["ratings"].get(key) is not None
    ]
    if not scored:
        return None
    value, key = min(scored, key=lambda item: item[0])
    return key if value <= 3 else None


def _after_ratings(db: Session, session: dict) -> list[dict]:
    copy = COPY[session["language"]]
    low = _lowest_category(session)
    if low or session.get("notes"):
        session["complaint"] = {
            "category": low or _detect_category(" ".join(session["notes"])) or "staff",
            "description": " ".join(session["notes"]).strip() or f"Low {low} rating.",
            "follow_up_requested": False,
        }
        session["state"] = "complaint_followup"
        return [_add_turn(db, session, "agent", copy["complaint_intro"])]
    session["state"] = "extra"
    return [_add_turn(db, session, "agent", copy["extra_q"])]


def _go_next_rating(db: Session, session: dict, current: str) -> list[dict]:
    next_state = _next_rating_state(current)
    if next_state:
        session["state"] = next_state
        return [
            _add_turn(
                db,
                session,
                "agent",
                f"{COPY[session['language']]['ack']} {COPY[session['language']]['questions'][next_state]}",
            )
        ]
    return _after_ratings(db, session)


def _finalize(db: Session, session: dict, ended_early: bool = False) -> dict:
    call = db.get(Call, session["call_id"])
    if not call:
        raise SimulatorError("Call record not found.")
    if session.get("finished"):
        return {
            "done": True,
            "summary": call.summary,
            "messages": [],
            "call_id": call.id,
        }

    copy = COPY[session["language"]]
    ratings = session["ratings"]
    overall = ratings.get("overall")
    complaint = session.get("complaint")
    now = utcnow()
    call.status = "completed"
    call.ended_at = now
    real_duration = int((now - (call.started_at or now)).total_seconds())
    # A demo conversation is often driven by quick replies in seconds.
    # Keep the saved record representative of a real two-minute call.
    synthetic_duration = min(150, 45 + session["turn_seq"] * 5)
    call.duration_seconds = max(real_duration, synthetic_duration)
    call.summary = _admin_summary(session, ended_early)
    call.sentiment = "positive" if overall and overall >= 4 else ("neutral" if overall == 3 or overall is None else "negative")

    existing = db.scalar(select(Feedback).where(Feedback.call_id == call.id))
    if not existing:
        db.add(
            Feedback(
                id=f"fb_{call.id}",
                call_id=call.id,
                overall_rating=overall,
                cleanliness_rating=ratings.get("cleanliness"),
                safety_rating=ratings.get("safety"),
                punctuality_rating=ratings.get("punctuality"),
                bus_condition_rating=ratings.get("bus_condition"),
                stops_rating=ratings.get("stops"),
                staff_rating=ratings.get("staff"),
                would_recommend=(overall >= 4) if overall else None,
                suggestion=complaint["description"] if complaint else " ".join(session.get("notes", [])) or None,
            )
        )
    if complaint and not db.scalar(select(Complaint).where(Complaint.call_id == call.id)):
        db.add(
            Complaint(
                id=f"compl_{call.id}",
                call_id=call.id,
                category=complaint["category"],
                severity="high" if complaint["category"] in {"safety", "staff"} else "medium",
                description=complaint["description"],
                follow_up_requested=complaint.get("follow_up_requested", False),
                status="open",
            )
        )
        _add_event(
            db,
            session,
            "flag_complaint",
            {"category": complaint["category"], "follow_up_requested": complaint.get("follow_up_requested", False)},
            {"saved": True},
            58,
        )
    if not db.scalar(select(AgentEvent).where(AgentEvent.call_id == call.id, AgentEvent.tool == "record_feedback")):
        _add_event(
            db,
            session,
            "record_feedback",
            {"call_id": call.id},
            {"saved": True, "overall_rating": overall},
            51,
        )
    closing = copy["ended"] if ended_early else copy["closing"]
    message = _add_turn(db, session, "agent", closing)
    session["finished"] = True
    session["state"] = "done"
    db.commit()
    return {
        "done": True,
        "call_id": call.id,
        "summary": call.summary,
        "duration_seconds": call.duration_seconds,
        "messages": [message],
    }


def _admin_summary(session: dict, ended_early: bool) -> str:
    ratings = session["ratings"]
    overall = ratings.get("overall")
    parts = [f"Overall {overall}/5." if overall else "Overall rating not provided."]
    low = _lowest_category(session)
    if low:
        parts.append(f"Lowest category: {low.replace('_', ' ')} ({ratings[low]}/5).")
    complaint = session.get("complaint")
    if complaint:
        parts.append(
            f"Complaint: {complaint['category'].replace('_', ' ')} — {complaint['description']} "
            f"Callback {'requested' if complaint.get('follow_up_requested') else 'not requested'}."
        )
    else:
        parts.append("No complaint raised.")
    if session.get("faq_asked"):
        parts.append("FAQ answer was provided during the call.")
    if ended_early:
        parts.append("Passenger ended the call early.")
    return " ".join(parts)


def _mark_opt_out(db: Session, session: dict) -> dict:
    call = db.get(Call, session["call_id"])
    passenger = db.get(Passenger, session["passenger_id"])
    now = utcnow()
    if passenger:
        passenger.consent_status = "opted_out"
        passenger.opted_out_at = now
    if call:
        call.status = "declined"
        call.ended_at = now
        call.duration_seconds = int((now - (call.started_at or now)).total_seconds())
        call.summary = "Passenger asked not to be called again. Opt-out recorded."
        call.sentiment = "negative"
    message = _add_turn(db, session, "agent", COPY[session["language"]]["opt_out"])
    session["finished"] = True
    session["state"] = "done"
    db.commit()
    return {"done": True, "call_id": session["call_id"], "summary": call.summary if call else None, "messages": [message]}


def start_session(db: Session, journey_id: str, language: str | None = None) -> dict:
    journey = db.get(Journey, journey_id)
    if not journey:
        raise SimulatorError("Journey not found.")
    passenger = db.get(Passenger, journey.passenger_id)
    if not passenger:
        raise SimulatorError("Passenger not found.")
    if passenger.consent_status != "granted":
        raise SimulatorError("Passenger has not consented to feedback calls.")
    if journey.status != "completed":
        raise SimulatorError("Journey must be completed before calling.")

    language = language if language in COPY else passenger.preferred_language
    if language not in COPY:
        language = "en"

    call = Call(
        id=f"call_sim_{uuid.uuid4().hex[:10]}",
        journey_id=journey.id,
        passenger_id=passenger.id,
        campaign_id="cmpg_post_journey",
        mode="mock",
        provider="mock",
        provider_call_id=f"sim_{uuid.uuid4().hex[:12]}",
        status="in_progress",
        language=language,
        recipient_phone=passenger.phone_e164,
        is_test=True,
        started_at=utcnow(),
    )
    db.add(call)
    db.flush()
    session = {
        "call_id": call.id,
        "journey_id": journey.id,
        "passenger_id": passenger.id,
        "passenger_name": passenger.name,
        "language": language,
        "state": "consent",
        "ratings": {},
        "notes": [],
        "complaint": None,
        "faq_asked": False,
        "retries": 0,
        "turn_seq": 0,
        "started_at": call.started_at,
        "finished": False,
        "route": journey.route,
    }
    SESSIONS[call.id] = session
    _add_event(
        db,
        session,
        "get_journey_context",
        {"journey_id": journey.id},
        {
            "route": journey.route,
            "passenger_name": passenger.name,
            "delay_minutes": journey.delay_minutes,
            "seat": journey.seat,
        },
        42,
    )
    greeting = _add_turn(
        db,
        session,
        "agent",
        COPY[language]["greeting"].format(name=_first_name(passenger.name), route=journey.route),
    )
    db.commit()
    return {
        "call_id": call.id,
        "state": session["state"],
        "language": language,
        "messages": [greeting],
        "quick_replies": _quick_replies(session),
        "tools": _tool_list(db, call.id),
        "progress": _progress(session),
        "done": False,
        "summary": None,
        "journey": {
            "id": journey.id,
            "route": journey.route,
            "passenger_name": passenger.name,
            "delay_minutes": journey.delay_minutes,
        },
    }


def _progress(session: dict) -> dict:
    answered = sum(1 for key in RATING_ORDER if session["ratings"].get(key) is not None)
    return {"answered": answered, "total": len(RATING_ORDER)}


def reply(db: Session, call_id: str, text: str, language: str | None = None) -> dict:
    session = SESSIONS.get(call_id)
    if not session:
        raise SimulatorError("Simulation session not found. Start a new call.")
    if session.get("finished"):
        raise SimulatorError("This call has already ended.")
    text = text.strip()
    if not text:
        raise SimulatorError("Please say something before sending.")

    if language in COPY and language != session["language"]:
        session["language"] = language

    _add_turn(db, session, "passenger", text)
    if _is_opt_out(text):
        result = _mark_opt_out(db, session)
        result.update(
            {
                "state": session["state"],
                "language": session["language"],
                "quick_replies": [],
                "tools": _tool_list(db, call_id),
                "progress": _progress(session),
            }
        )
        return result

    state = session["state"]
    messages: list[dict] = []

    if state == "consent":
        if _is_no(text):
            call = db.get(Call, call_id)
            now = utcnow()
            if call:
                call.status = "declined"
                call.ended_at = now
                call.duration_seconds = int((now - (call.started_at or now)).total_seconds())
                call.summary = "Passenger declined the feedback call."
                call.sentiment = "neutral"
            message = _add_turn(db, session, "agent", COPY[session["language"]]["consent_no"])
            session["state"] = "done"
            session["finished"] = True
            db.commit()
            return {
                "call_id": call_id,
                "state": "done",
                "language": session["language"],
                "messages": [message],
                "quick_replies": [],
                "tools": _tool_list(db, call_id),
                "progress": _progress(session),
                "done": True,
                "summary": call.summary if call else None,
            }
        session["state"] = "overall"
        messages.append(_add_turn(db, session, "agent", COPY[session["language"]]["consent_yes"]))
        db.commit()
        return _response(db, session, call_id, messages)

    if state in RATING_ORDER:
        rating = _parse_rating(text)
        if rating is None:
            session["retries"] = session.get("retries", 0) + 1
            if session["retries"] <= 1:
                messages.append(_add_turn(db, session, "agent", COPY[session["language"]]["retry"]))
                db.commit()
                return _response(db, session, call_id, messages)
            messages.append(_add_turn(db, session, "agent", COPY[session["language"]]["skip"]))
            session["retries"] = 0
            messages.extend(_go_next_rating(db, session, state))
            db.commit()
            return _response(db, session, call_id, messages)
        session["ratings"][state] = rating
        session["retries"] = 0
        if rating <= 3:
            session["notes"].append(text)
        messages.extend(_go_next_rating(db, session, state))
        db.commit()
        return _response(db, session, call_id, messages)

    if state == "complaint_followup":
        if _is_skip(text) or _is_nothing(text):
            session["complaint"] = None
        else:
            category = _detect_category(text) or _lowest_category(session) or "staff"
            session["complaint"] = {
                "category": category,
                "description": text,
                "follow_up_requested": False,
            }
            messages.append(
                _add_turn(
                    db,
                    session,
                    "agent",
                    COPY[session["language"]]["ack"] + " " + COPY[session["language"]]["callback_q"],
                )
            )
            session["state"] = "callback"
            db.commit()
            return _response(db, session, call_id, messages)
        session["state"] = "extra"
        messages.append(_add_turn(db, session, "agent", COPY[session["language"]]["extra_q"]))
        db.commit()
        return _response(db, session, call_id, messages)

    if state == "callback":
        if session.get("complaint"):
            session["complaint"]["follow_up_requested"] = _is_yes(text)
        session["state"] = "extra"
        messages.append(_add_turn(db, session, "agent", COPY[session["language"]]["extra_q"]))
        db.commit()
        return _response(db, session, call_id, messages)

    if state == "extra":
        if _is_nothing(text):
            session["state"] = "confirm"
            messages.append(_add_turn(db, session, "agent", _confirm_text(session)))
            db.commit()
            return _response(db, session, call_id, messages)
        faq = find_faq(db, text, session["language"])
        if faq:
            session["faq_asked"] = True
            _add_event(
                db,
                session,
                "lookup_faq",
                {"query": text},
                {"faq_id": faq["id"], "score": faq["score"]},
                67,
            )
            messages.append(
                _add_turn(
                    db,
                    session,
                    "agent",
                    f"{faq['answer']} {COPY[session['language']]['anything_else']}",
                )
            )
            db.commit()
            return _response(db, session, call_id, messages)
        category = _detect_category(text)
        if category:
            session["complaint"] = {
                "category": category,
                "description": text,
                "follow_up_requested": False,
            }
            messages.append(_add_turn(db, session, "agent", COPY[session["language"]]["callback_q"]))
            session["state"] = "callback"
            db.commit()
            return _response(db, session, call_id, messages)
        session["notes"].append(text)
        session["state"] = "confirm"
        messages.append(_add_turn(db, session, "agent", _confirm_text(session)))
        db.commit()
        return _response(db, session, call_id, messages)

    if state == "confirm":
        if _is_no(text):
            session["state"] = "correction"
            messages.append(_add_turn(db, session, "agent", COPY[session["language"]]["correction"]))
            db.commit()
            return _response(db, session, call_id, messages)
        messages.append(_add_turn(db, session, "agent", COPY[session["language"]]["summary"]))
        result = _finalize(db, session)
        result["messages"] = messages + result["messages"]
        result.update(
            {
                "state": "done",
                "language": session["language"],
                "quick_replies": [],
                "tools": _tool_list(db, call_id),
                "progress": _progress(session),
            }
        )
        return result

    if state == "correction":
        rating = _parse_rating(text)
        if rating:
            session["ratings"]["overall"] = rating
        else:
            session["notes"].append(text)
        session["state"] = "confirm"
        messages.append(_add_turn(db, session, "agent", _confirm_text(session)))
        db.commit()
        return _response(db, session, call_id, messages)

    raise SimulatorError("The call is in an unknown state.")


def _response(db: Session, session: dict, call_id: str, messages: list[dict]) -> dict:
    return {
        "call_id": call_id,
        "state": session["state"],
        "language": session["language"],
        "messages": messages,
        "quick_replies": _quick_replies(session),
        "tools": _tool_list(db, call_id),
        "progress": _progress(session),
        "done": session.get("finished", False),
        "summary": None,
    }


def end_session(db: Session, call_id: str) -> dict:
    session = SESSIONS.get(call_id)
    if not session:
        raise SimulatorError("Simulation session not found.")
    if session.get("finished"):
        return {"done": True, "call_id": call_id, "messages": []}
    _add_turn(db, session, "passenger", "I need to end the call.")
    if any(value is not None for value in session["ratings"].values()) or session.get("complaint"):
        result = _finalize(db, session, ended_early=True)
        result.update(
            {
                "state": "done",
                "language": session["language"],
                "quick_replies": [],
                "tools": _tool_list(db, call_id),
                "progress": _progress(session),
            }
        )
        return result
    call = db.get(Call, call_id)
    now = utcnow()
    if call:
        call.status = "declined"
        call.ended_at = now
        call.duration_seconds = int((now - (call.started_at or now)).total_seconds())
        call.summary = "Passenger ended the call before sharing feedback."
    message = _add_turn(db, session, "agent", COPY[session["language"]]["consent_no"])
    session["finished"] = True
    session["state"] = "done"
    db.commit()
    return {
        "done": True,
        "call_id": call_id,
        "state": "done",
        "language": session["language"],
        "messages": [message],
        "quick_replies": [],
        "tools": _tool_list(db, call_id),
        "progress": _progress(session),
        "summary": call.summary if call else None,
        "duration_seconds": call.duration_seconds if call else None,
    }
