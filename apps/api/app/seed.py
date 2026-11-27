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
        "hi": "बस लगभग {delay} मिनट देर से चली और किसी ने हमें बताया नहीं।",
        "mr": "बस सुमारे {delay} मिनिटे उशिरा निघाली आणि कोणीही सांगितले नाही.",
    },
    "cleanliness": {
        "en": "The washroom was not clean and the floor near my seat was sticky.",
        "hi": "वॉशरूम साफ़ नहीं था और मेरी सीट के पास फ़र्श चिपचिपा था।",
        "mr": "वॉशरूम स्वच्छ नव्हते आणि माझ्या सीटजवळचा फरशी चिकट होती.",
    },
    "safety": {
        "en": "The driver braked very hard near Talegaon. It did not feel safe.",
        "hi": "तालेगाँव के पास ड्राइवर ने बहुत ज़ोर से ब्रेक लगाए। सुरक्षित महसूस नहीं हुआ।",
        "mr": "तळेगावजवळ चालकाने खूप जोरात ब्रेक लावले. सुरक्षित वाटले नाही.",
    },
    "staff": {
        "en": "The conductor was rude when I asked about the stop.",
        "hi": "जब मैंने स्टॉप के बारे में पूछा तो कंडक्टर ने रूखा व्यवहार किया।",
        "mr": "मी थांब्याबद्दल विचारले तेव्हा वाहकाने उद्धट वर्तन केले.",
    },
    "stops": {
        "en": "The boarding point changed at the last minute and there was no shelter.",
        "hi": "बोर्डिंग पॉइंट आख़िरी समय पर बदल गया और वहाँ कोई शेल्टर नहीं था।",
        "mr": "बोर्डिंग पॉइंट शेवटच्या क्षणी बदलला आणि तिथे शेल्टर नव्हते.",
    },
    "bus_condition": {
        "en": "The AC stopped working for the last hour of the journey.",
        "hi": "यात्रा के आख़िरी घंटे में AC काम नहीं कर रहा था।",
        "mr": "प्रवासाच्या शेवटच्या तासात AC काम करत नव्हते.",
    },
}

COMPLAINT_FOLLOWUP = {
    "punctuality": {
        "en": "I'm sorry about that. Was the delay communicated to you?",
        "hi": "मुझे खेद है। क्या देरी के बारे में आपको बताया गया था?",
        "mr": "मला वाईट वाटते. उशिराबद्दल तुम्हाला सांगितले होते का?",
    },
    "cleanliness": {
        "en": "I'm sorry to hear that. Did you report it to the crew?",
        "hi": "यह सुनकर खेद हुआ। क्या आपने क्रू को बताया?",
        "mr": "हे ऐकून वाईट वाटले. तुम्ही कर्मचाऱ्यांना सांगितले का?",
    },
    "safety": {
        "en": "I'm sorry. Did you feel unsafe at any point?",
        "hi": "माफ़ कीजिए। क्या कभी असुरक्षित महसूस हुआ?",
        "mr": "माफ करा. कधी असुरक्षित वाटले का?",
    },
    "staff": {
        "en": "I'm sorry about that. Would you like our support team to follow up?",
        "hi": "इसके लिए खेद है। क्या आप चाहेंगे कि सहायता टीम फ़ॉलो-अप करे?",
        "mr": "याबद्दल माफी. आमची सहाय्य टीम फॉलो-अप करावी का?",
    },
    "stops": {
        "en": "I'm sorry. Which stop was affected?",
        "hi": "माफ़ कीजिए। कौन सा स्टॉप प्रभावित हुआ?",
        "mr": "माफ करा. कोणते थांबे बाधित झाले?",
    },
    "bus_condition": {
        "en": "I'm sorry. Did the crew try to fix it?",
        "hi": "माफ़ कीजिए। क्या क्रू ने ठीक करने की कोशिश की?",
        "mr": "माफ करा. कर्मचाऱ्यांनी दुरुस्त करण्याचा प्रयत्न केला का?",
    },
}

COMPLAINT_DETAIL = {
    "punctuality": {
        "en": "No, there was no message.",
        "hi": "नहीं, कोई संदेश नहीं आया।",
        "mr": "नाही, कोणताही संदेश आला नाही.",
    },
    "cleanliness": {
        "en": "I told the conductor, but nothing was done.",
        "hi": "मैंने कंडक्टर को बताया, लेकिन कुछ नहीं हुआ।",
        "mr": "मी वाहकाला सांगितले, पण काही झाले नाही.",
    },
    "safety": {
        "en": "Yes, during the sudden braking.",
        "hi": "हाँ, अचानक ब्रेक के समय।",
        "mr": "हो, अचानक ब्रेकच्या वेळी.",
    },
    "staff": {
        "en": "Yes, please.",
        "hi": "हाँ, कृपया।",
        "mr": "हो, कृपया.",
    },
    "stops": {
        "en": "The Wakad boarding point.",
        "hi": "वाकड बोर्डिंग पॉइंट।",
        "mr": "वाकड बोर्डिंग पॉइंट.",
    },
    "bus_condition": {
        "en": "They said it would be fixed at the next stop, but it wasn't.",
        "hi": "उन्होंने कहा अगले स्टॉप पर ठीक हो जाएगा, लेकिन नहीं हुआ।",
        "mr": "त्यांनी म्हणाले पुढच्या थांब्यावर ठीक होईल, पण झाले नाही.",
    },
}

FAQ_ROWS = [
    (
        "faq_refund",
        "Will I get a refund?",
        "Refunds for cancelled or downgraded services are processed to the original payment method within 5–7 working days. Our support team can check your booking.",
        "रद्द या डाउनग्रेड सेवा के लिए रिफंड 5–7 कार्य दिवसों में मूल भुगतान विधि में दिया जाता है। हमारी सहायता टीम आपकी बुकिंग जाँच सकती है।",
        "रद्द किंवा डाउनग्रेड सेवेसाठी परतावा 5–7 कामकाजाच्या दिवसांत मूळ पेमेंट पद्धतीत दिला जातो. आमची सहाय्य टीम तुमचं बुकिंग तपासू शकते.",
        ["refund", "रिफंड", "परतावा", "पैसे", "money", "cancelled", "cancel"],
    ),
    (
        "faq_lost_item",
        "I left something on the bus",
        "Please call our support line with your seat number and journey details. We will check with the depot and update you within 24 hours.",
        "कृपया अपनी सीट संख्या और यात्रा विवरण के साथ हमारी सहायता लाइन पर कॉल करें। हम डिपो से जाँच कर 24 घंटे में आपको अपडेट देंगे।",
        "कृपया तुमच्या सीट क्रमांकासह आणि प्रवासाच्या तपशीलांसह आमच्या सहाय्य लाइनवर कॉल करा. आम्ही डेपोशी तपासून 24 तासांत तुम्हाला कळवू.",
        ["lost", "left", "bag", "luggage", "सामान", "बॅग", "खो", "forgot"],
    ),
    (
        "faq_seat_change",
        "Can I change my seat?",
        "Seat changes depend on availability. Please contact support before departure and we will try to accommodate you.",
        "सीट बदलना उपलब्धता पर निर्भर है। कृपया प्रस्थान से पहले सहायता से संपर्क करें, हम आपको समायोजित करने की कोशिश करेंगे।",
        "सीट बदलणे उपलब्धतेवर अवलंबून आहे. कृपया निघण्यापूर्वी सहाय्याशी संपर्क करा, आम्ही सोय करण्याचा प्रयत्न करू.",
        ["seat", "change", "सीट", "जागा", "बदल", "booking"],
    ),
    (
        "faq_luggage",
        "How much luggage can I carry?",
        "Each passenger may carry up to 15 kg of luggage. Extra luggage is subject to space and a small charge.",
        "प्रत्येक यात्री 15 किलो तक सामान ले जा सकता है। अतिरिक्त सामान जगह और छोटे शुल्क पर निर्भर है।",
        "प्रत्येक प्रवाशाला 15 किलोपर्यंत सामान नेता येईल. जास्त सामान जागा आणि थोड्या शुल्कावर अवलंबून आहे.",
        ["luggage", "baggage", "weight", "सामान", "वजन", "15 kg"],
    ),
    (
        "faq_support",
        "Can someone call me back?",
        "Of course. Our support team can call you back on the number registered with your booking, usually within one working day.",
        "बिल्कुल। हमारी सहायता टीम आपकी बुकिंग में दर्ज नंबर पर आमतौर पर एक कार्य दिवस में कॉल कर सकती है।",
        "अर्थात. आमची सहाय्य टीम तुमच्या बुकिंगमधील क्रमांकावर सहसा एका कामकाजाच्या दिवसात कॉल करू शकते.",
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
        "en": f"Hi {first_name}, this is Priya, an AI assistant from Sahyadri Roadways. Thank you for travelling with us. Do you have two minutes to share how your journey was?",
        "hi": f"नमस्ते {first_name}, मैं प्रिया बोल रही हूँ, साह्यद्री रोडवेज की AI सहायक। हमारे साथ यात्रा करने के लिए धन्यवाद। क्या आप अपनी यात्रा के बारे में दो मिनट बात कर सकते हैं?",
        "mr": f"नमस्कार {first_name}, मी प्रिया बोलत आहे, सह्याद्री रोडवेजची AI सहाय्यक. आमच्यासोबत प्रवास केल्याबद्दल धन्यवाद. तुमच्या प्रवासाबद्दल दोन मिनिटे बोलू शकता का?",
    }[lang]
    yes = {"en": "Yes, go ahead.", "hi": "हाँ, बोलिए।", "mr": "हो, बोला."}[lang]
    overall_q = {
        "en": "Overall, how would you rate the journey out of five?",
        "hi": "आप इस यात्रा को पाँच में से कितने अंक देंगे?",
        "mr": "तुम्ही या प्रवासाला पाचपैकी किती गुण देईल?",
    }[lang]

    if complaint_category and complaint_text:
        overall_a = {
            "en": f"{rating} out of five. {complaint_text}",
            "hi": f"{rating} अंक। {complaint_text}",
            "mr": f"{rating} गुण. {complaint_text}",
        }[lang]
    else:
        overall_a = {
            "en": f"{rating} out of five. The bus was comfortable and the crew was helpful.",
            "hi": f"{rating} अंक। बस आरामदायक थी और स्टाफ अच्छा था।",
            "mr": f"{rating} गुण. बस आरामदायक होती आणि कर्मचारी चांगले होते.",
        }[lang]

    turns.extend([("agent", greeting), ("passenger", yes), ("agent", overall_q), ("passenger", overall_a)])

    if complaint_category:
        follow_q = COMPLAINT_FOLLOWUP[complaint_category][lang]
        detail = COMPLAINT_DETAIL[complaint_category][lang]
        turns.extend([("agent", follow_q), ("passenger", detail)])

    cleanliness_q = {
        "en": "Thanks. How was the cleanliness on board?",
        "hi": "धन्यवाद। बस की सफ़ाई कैसी थी?",
        "mr": "धन्यवाद. बसची स्वच्छता कशी होती?",
    }[lang]
    cleanliness_bad = complaint_category == "cleanliness"
    cleanliness_a = {
        "en": "The washroom was not clean." if cleanliness_bad else "It was clean.",
        "hi": "वॉशरूम साफ़ नहीं था।" if cleanliness_bad else "साफ़ थी।",
        "mr": "वॉशरूम स्वच्छ नव्हते." if cleanliness_bad else "स्वच्छ होती.",
    }[lang]

    safety_q = {
        "en": "Did you feel safe throughout the journey?",
        "hi": "यात्रा में आपको सुरक्षित महसूस हुआ?",
        "mr": "प्रवासात तुम्हाला सुरक्षित वाटले का?",
    }[lang]
    safety_bad = complaint_category == "safety"
    safety_a = {
        "en": "Not at one point, because of the sudden braking." if safety_bad else "Yes, I did.",
        "hi": "एक बार नहीं, अचानक ब्रेक की वजह से।" if safety_bad else "हाँ।",
        "mr": "एकदा नाही, अचानक ब्रेकमुळे." if safety_bad else "हो.",
    }[lang]

    punctuality_q = {
        "en": "And was the bus on time?",
        "hi": "बस समय पर चली?",
        "mr": "बस वेळेवर निघाली का?",
    }[lang]
    punctuality_bad = complaint_category == "punctuality" or delay_minutes >= 20
    punctuality_a = {
        "en": "No, it was late." if punctuality_bad else "Yes, it left on time.",
        "hi": "नहीं, देर से चली।" if punctuality_bad else "हाँ, समय पर।",
        "mr": "नाही, उशिरा निघाली." if punctuality_bad else "हो, वेळेवर.",
    }[lang]

    staff_q = {
        "en": "How was the driver and conductor?",
        "hi": "ड्राइवर और कंडक्टर का व्यवहार कैसा था?",
        "mr": "चालक आणि वाहकाचे वर्तन कसे होते?",
    }[lang]
    staff_bad = complaint_category == "staff"
    staff_a = {
        "en": "The conductor was not helpful." if staff_bad else "They were helpful.",
        "hi": "कंडक्टर का व्यवहार ठीक नहीं था।" if staff_bad else "अच्छा था।",
        "mr": "वाहकाचे वर्तन ठीक नव्हते." if staff_bad else "चांगले होते.",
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
            "hi": "एक आख़िरी बात — मुझे रिफंड मिलेगा?",
            "mr": "शेवटची एक गोष्ट — मला परतावा मिळेल का?",
        }[lang]
        turns.extend([("passenger", faq_q), ("agent", faq_answer)])

    if complaint_category:
        callback_q = {
            "en": "Would you like our support team to call you about this?",
            "hi": "क्या आप चाहेंगे कि हमारी सहायता टीम आपको इस बारे में कॉल करे?",
            "mr": "याबद्दल आमची सहाय्य टीम तुम्हाला कॉल करावी का?",
        }[lang]
        callback_a = {
            "en": "Yes, please." if follow_up else "No, just note it.",
            "hi": "हाँ, कृपया।" if follow_up else "नहीं, बस नोट कर लीजिए।",
            "mr": "हो, कृपया." if follow_up else "नाही, फक्त नोंद करा.",
        }[lang]
        turns.extend([("agent", callback_q), ("passenger", callback_a)])

    closing = {
        "en": f"Thank you, {first_name}. I've noted an overall rating of {rating} out of five. Have a good day.",
        "hi": f"धन्यवाद {first_name}। मैंने पाँच में से {rating} अंक नोट कर लिए हैं। आपका दिन शुभ हो।",
        "mr": f"धन्यवाद {first_name}. मी पाचपैकी {rating} गुण नोंदवले आहेत. तुमचा दिवस चांगला जावो.",
    }[lang]
    thanks = {"en": "Thank you.", "hi": "धन्यवाद।", "mr": "धन्यवाद."}[lang]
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


def seed_database() -> None:
    with SessionLocal() as db:
        if db.scalar(select(func.count(Company.id))) > 0:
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
                label_hi="कुल यात्रा रेटिंग",
                label_mr="एकूण प्रवास रेटिंग",
                sort_order=0,
            ),
            Question(
                id="q_cleanliness",
                key="cleanliness",
                label_en="Cleanliness",
                label_hi="सफ़ाई",
                label_mr="स्वच्छता",
                sort_order=1,
            ),
            Question(
                id="q_safety",
                key="safety",
                label_en="Safety",
                label_hi="सुरक्षा",
                label_mr="सुरक्षा",
                sort_order=2,
            ),
            Question(
                id="q_punctuality",
                key="punctuality",
                label_en="Punctuality",
                label_hi="समय-पालन",
                label_mr="वेळपालन",
                sort_order=3,
            ),
            Question(
                id="q_bus_condition",
                key="bus_condition",
                label_en="Bus condition",
                label_hi="बस की स्थिति",
                label_mr="बसची स्थिती",
                sort_order=4,
            ),
            Question(
                id="q_stops",
                key="stops",
                label_en="Boarding and stops",
                label_hi="बोर्डिंग और स्टॉप",
                label_mr="बोर्डिंग आणि थांबे",
                sort_order=5,
            ),
            Question(
                id="q_staff",
                key="staff",
                label_en="Driver and conductor behaviour",
                label_hi="ड्राइवर और कंडक्टर का व्यवहार",
                label_mr="चालक आणि वाहकाचे वर्तन",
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
