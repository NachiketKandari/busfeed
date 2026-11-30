# Round 2 deck - sources and method

The deck is `BusFeed_Round2_Business_Deck.pdf`, generated from
`generate_round2_deck.py`. This page lists every external number used in it,
with the link and the date the source was read. It also separates our
assumptions from published facts.

All sources were read on **30 November 2026** unless stated otherwise.

---

## Market size

| Number used | Source | Link |
| --- | --- | --- |
| 140.15M passengers, Rs 13,216 Cr GTV, 6,073 operators, Rs 943 average seat, Apr-Sep 2025 | redBus India BusTrack report | https://blog.redbus.in/wp-content/uploads/2025/11/BusTrack-Report-April-to-September-2025.pdf |
| 223.85M intercity journeys, FY25 | redBus FY25 BusTrack, via ETTravelWorld | https://travel.economictimes.indiatimes.com/news/research-and-statistics/research/redbus-reports-record-223-million-intercity-journeys-in-fy25-revealing-travel-trends-and-innovations/121947964 |
| 65,000-70,000 intercity buses; 5,200 private operators; $5.7B FY24; 8% CAGR to FY27 | VIDEC, India Ground Transportation Report FY22-FY27 | https://videc.co/wp-content/uploads/2025/06/Report%E2%80%94VIDECs-India-Ground-Transportation-Report-FY22-FY27_LowRes.pdf |
| 2,008 branded hotels, 196,464 branded rooms; ~50% of future supply mid/upper-midscale | Hotelivate, 2025 Trends & Opportunities | https://www.hotelivate.com/wp-content/uploads/2025/10/TO-Oct2025.pdf |
| 204k chain-affiliated rooms; 27.7% midscale-economy | Horwath HTL India, prepared for Brigade Hotel Ventures, July 2025 | https://bhvl.in/wp-content/uploads/2025/07/14-indutsry-report.pdf |
| Uber 840k, Ola 460k, Rapido 320k cab trips/day (Motilal Oswal, Jan 2025) | Business Standard, 18 Apr 2025 | https://www.business-standard.com/companies/start-ups/blusmart-s-shock-exit-leaves-india-s-green-mobility-market-up-for-grabs-125041800827_1.html |
| 165.4M domestic passengers, FY25 | ICRA, Nov 2025 (Ministry of Civil Aviation data) | https://www.icra.in/Rating/DownloadResearchSpecialCommentReport?id=6626 |
| 167.46M domestic passengers, FY26 | DGCA data, via Mint, 30 Apr 2026 | https://www.livemint.com/industry/india-domestic-air-traffic-fy26-paasenger-growth-indigo-flight-air-india-passengers-11777519338041.html |

### How the market numbers were calculated

- **Bus TAM:** 223.85M journeys x 65% answer x Rs 10 = **Rs 1,455 Cr**.
- **Hotel TAM:** 196,464 rooms x 365 x 68% occupancy = 48.76M room-nights.
  48.76M x 65% x Rs 10 = **Rs 317 Cr**.
- **Cab TAM:** (840k + 460k + 320k) x 365 = 591M trips.
  591M x 65% x Rs 10 = **Rs 384 Cr**.
- **Flight TAM:** 165.4M x 65% x Rs 10 = **Rs 1,075 Cr**.
- **Total:** Rs 3,231 Cr.
- **Reachable at 50%:** half of each line, Rs 1,615 Cr. This is an
  assumption, not a forecast.

Bike taxis are deliberately excluded from the cab line: a Rs 50-100 ticket
cannot carry a Rs 10 call. Independent hotels are excluded from the hotel
line, so the hotel number is conservative.

---

## Feedback behaviour

| Number used | Source | Link |
| --- | --- | --- |
| 7.5% median CSAT survey response rate | Survicate, CSAT benchmarks 2025 | https://survicate.com/reports/csat-survey-benchmarks/ |
| 31.81% average customer-feedback response (SurveyMonkey customers) | SurveyMonkey benchmark guide, 2025 platform data | https://www.surveymonkey.com/learn/survey-best-practices/survey-response-rate-benchmarks/ |
| 30% voice survey response vs 5-10% SMS link, airline case | ClearTouch case study (vendor) | https://www.cleartouch.in/resources/airline-customer-communication-solutions-case-study/ |
| 45-65% AI voice survey response in India | Caller Digital (vendor) | https://caller.digital/blog/ai-voice-agent-nps-csat-feedback-calls-india-response-rates |
| 55-70% voice call answer rate in India | A-Tech India campaign page (vendor) | https://atechindia.in/voice-broadcasting.html |
| 60-70% voice answer rate, SMS 95-98% read rate | BulkSMS.ca (vendor) | https://bulksms.ca/blogs/voice-call-marketing-strategy |

The deck uses **65%** as the planning answer rate and **7.5%** as the
conservative survey benchmark. The 45-65% voice figure is labelled
vendor-reported on the problem slide; it is not treated as a measured fact.

---

## Provider costs

| Number used | Source | Link |
| --- | --- | --- |
| Rs 5.52/min PAYG (6 cents); Rs 4.15-4.60 at larger top-ups; Pilot Rs 3.83-4.25; enterprise from Rs 1.50 | Bolna pricing | https://www.bolna.ai/pricing |
| Per-call cost is split into LLM, network, platform, synthesizer, transcriber | Bolna call pricing docs | https://www.bolna.ai/docs/pricing/call-pricing |
| 10 concurrent outbound on paid, 25 on Pilot; $5/month Indian numbers via Plivo/Vobiz | Bolna pricing and docs | https://www.bolna.ai/pricing |
| STT Rs 0.49/min PAYG (Rs 0.38 Business); TTS Rs 2.00/1k chars v4 Flash, Rs 3.00 v3 | Sarvam API pricing | https://www.sarvam.ai/api-pricing |
| STT and TTS billing mechanics, plan limits | Sarvam docs | https://docs.sarvam.ai/api/getting-started/pricing |
| Nova-3 streaming $0.0048/min promo; list $0.0077/min; pre-recorded $0.0043/min | Deepgram pricing | https://deepgram.com/pricing |
| The Deepgram promo has no stated end date | Buildberg, 17 Nov 2026 | https://www.buildberg.co/blog/deepgram-pricing |
| DeepSeek V4 Flash: $0.30 input / $1.20 output per 1M at peak; half off-peak; cache hit $0.006 | DeepSeek API pricing | https://api-docs.deepseek.com/quick_start/pricing/ |

### Measured cost in our own calls

Three completed Bolna calls on 30 November 2026, all outbound to
`+918169562221`:

| Duration | Wallet debit | In rupees at Rs 92 |
| --- | --- | --- |
| 69 s | 6.977 cents | Rs 6.42 |
| 94 s | 5.0 cents | Rs 4.60 |
| 104 s | 5.0 cents | Rs 4.60 |

Average: **5.66 cents = Rs 5.21** per completed call. These are wallet
debits, not list rates. The live agent uses Sarvam STT and a Sarvam v4 voice;
the exact breakdown is in the Bolna execution payload.

---

## Regulation

| Rule used | Source | Link |
| --- | --- | --- |
| TCCCPR 2018 definitions of service, transactional and promotional voice calls; registered headers/number series | TRAI regulation, 12 Feb 2025 | https://www.trai.gov.in/sites/default/files/2025-02/Regulation_12022025.pdf |
| A2P calls must be declared to the originating access provider in advance and recorded on DLT; undeclared calls treated as unsolicited commercial communication | TCCCPR Third Amendment, 18 Sep 2026 | https://trai.gov.in/sites/default/files/2026-09/Regulation_18092026.pdf |
| 1601-series Phase II covers travel agencies, commercial airlines and ride-hailing aggregators with turnover >= Rs 500 Cr; hotels not listed in Phase II | PIB release, 27 Nov 2026 | https://www.pib.gov.in/PressReleseDetailm.aspx?PRID=2342597&lang=1&reg=1 |
| 140xx for promotional calls; 1600xx for BFSI/government service calls; 1601xx for other sectors | TRAI direction, 4 May 2024 | https://trai.gov.in/sites/default/files/2024-09/Direction_04052024.pdf |

The deck's claim is narrow and deliberate: the operator is the Sender of
record, BusFeed is a processor, the call is a service call under an existing
booking relationship, and the script contains no promotional content. This is
not legal advice; a DLT/telecom counsel review is a launch gate.

---

## What is our assumption, not a published fact

- 65% answer rate for planning.
- Rs 10 price per connected call.
- 50% reachability in the "SAM" column.
- 40 seats, 60% occupancy, 1.5 intercity trips per day, 30 days for the
  per-bus model.
- 68% hotel occupancy.
- Rs 5.21 average provider cost per completed call (measured on three calls,
  so it is directional).
- 450-bus beachhead (15 operators x 30 buses).

If any of these is challenged, the arithmetic is visible on the page so the
number can be replaced without rebuilding the argument.

---

## Product claims

- 125 API tests, typed web build and `docker compose up` are in the public
  repo: https://github.com/NachiketKandari/busfeed
- Live agent: Bolna agent `8fb61226-493a-43a2-851e-c00ab42990f2`, Sarvam
  `saaras:v4` STT, Sarvam `bulbul:v4-flash` voice at 1.2x, 5-minute
  `call_terminate`.
- The demo video uses real calls only. Seed numbers (`+9100000000xx`) are
  blocked before dialling by the Indian-mobile validation and the
  `dial_block_reason` gate.
