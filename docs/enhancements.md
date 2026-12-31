# Care Loop: ranked enhancements

Researched 31 December 2026. This is a proposal. The table below says what has been built since.

## What has been built

Updated 31 December 2026. The sections below are the original proposal and describe the code before these changes.

| Section | State |
| --- | --- |
| 1.1 to 1.4 Call-loop breaks | Built, with tests |
| 1 Preferred language to the chart | Built, with tests |
| 1 `consents` table | Not built. Consent still comes from the newest call answer. |
| 1.5 Rule engine | Built. Runs after each reading, dose, and call. One item per problem, on the Care team page. |
| 2.1 Hindi and Kannada speech | Not built. It needs changes to the live Bolna agent. |
| 2.2 Red flags | Partly. The person's own words are checked, and low-glucose, diastolic, and very-high-pressure rules exist as drafts. A clinician must review the numbers and phrases. No transfer to a person and no alert outside the app. |
| 2.3 Scheduling | Built: consent, calling hours, retries, and hand-off to the care team. Off by default. It names the family contact and does not contact them. It has not placed a real call. |
| 2.4 Evidence | Built on the chart side. The agent must send the quotes and do the read-back. |
| 2.5 Simulated calls | Partly. Scripted transcripts and CI are in the repo. No model-to-model or audio simulation. |
| 3.1 Cuff photo or Bluetooth | Not built |
| 3.2 Glucose metrics | Built |
| 3.3 FHIR export | Export built, not checked with a FHIR validator. ABDM is not started. |
| 3.4, 3.5 Structured medicines, personal timing | Not built |

## Summary

The product's idea, labelling how each fact is known, is sound and fits the evidence. The gaps are in the plumbing around it. Several safety-relevant parts exist but are not connected, and fixing those is cheaper and more valuable than adding a new model.

Recommended order:

1. Fix four breaks in the call loop (section 1).
2. Make Hindi and Kannada calls work (2.1).
3. Add deterministic red flags with human handoff (2.2).
4. Add a consent-gated scheduler with retries and family fallback (2.3).
5. Show the evidence behind each reported fact (2.4), and test calls by simulation (2.5).
6. Then devices, FHIR and medication data (section 3).

## How this was researched

- **Code:** I read it, and ran five checks against a copy of the test database. These are marked "Tested".
- **Papers:** mostly read as abstracts through PubMed, Europe PMC and arXiv. I read selected passages of three papers. arXiv papers are preprints and are marked as such.
- **Repositories:** licence and last push checked through GitHub and Hugging Face on 31 December 2026. I did not install or run any of them.
- **Regulation:** partly from secondary sources, marked below. This is not legal advice.

---

## 1. Fix first: breaks in the current loop

**Status:** fixed. The table describes the behaviour before the fix.

| # | What happened | How I know |
| --- | --- | --- |
| 1.1 | **A "Yes" to consent is not recognised.** The call extraction field is `consented` with the value `Yes`. The code looks for a top-level `consent_recorded` that is `True`. | Tested with the nested and flat forms of the documented field. Both gave "consent seen: False". |
| 1.2 | **Follow-up calls do not check consent.** Only onboarding looks at it. The demo text says calls are allowed only after consent. | Tested. Medication and weekly call contexts were built for a patient with no consent on record. |
| 1.3 | **A follow-up request is dropped.** The extraction field is `follow_up`. The code reads `follow_up_required`. | Tested. `follow_up: Yes` created no task. `follow_up_required: Yes` did. |
| 1.4 | **"Crushing chest pain and cannot breathe" is saved as medium priority**, like any other concern. `_add_event` fixes every event at `medium`. | Tested. |
| 1.5 | **The rule engine is not connected.** Nothing in the API, the backend tests or the web app imports `intelligence/`. [README.md](../README.md) and [architecture.md](../architecture.md) describe it as part of the product. | Code search. |

The test payloads follow [call-extractions.md](call-extractions.md). I did not have a captured production webhook, so confirm the real shape before fixing 1.1 and 1.3.

The preferred language given during onboarding is not written back to the patient either, so a person who answers "Hindi" stays on `en`. Tested.

**Still to do**

- Write the preferred language to the chart in [results.py](../backend/app/calls/results.py).
- Consent is currently derived from the newest call answer. Add a `consents` table: purpose, status, language, wording version, source call and withdrawal time. This also serves 2.3 and the data-protection work.
- Add a contract test that feeds every disposition in the document through the webhook.

**Effort:** 1 to 2 developer-days. **Measure:** every documented disposition has a test showing where it lands.

### 1.5 Connect the rule engine

A small adapter was enough in my test: 3 doses, 15 readings, a consultation and a care plan mapped with nothing skipped. The engine returned 11 findings for the seeded patient.

- Add `backend/app/services/intelligence_service.py` to build a `PatientRecord`, call `evaluate`, and save events using `dedupe_key`, so repeated runs do not duplicate tasks. This needs a key column on `care_events`.
- Run it after each reading, call result and dose report.
- Group the output before showing it. Nine of the 11 findings were separate low-priority "missing reading" items, which would be noise on a family screen.

**Effort:** 3 to 4 developer-days.

**Evidence, including against:** decision support alone may change little. The mWellcare trial in India (40 clusters, 3,324 completers) found no added benefit over enhanced usual care for blood pressure or HbA1c ([doi:10.1161/circulationaha.118.038192](https://doi.org/10.1161/circulationaha.118.038192)). The value has to come from a person acting on the finding. Measure time to action, not number of alerts.

---

## 2. Highest-value enhancements

### 2.1 Speech recognition that works in Hindi and Kannada

**Gap.** Prompts promise English, Hindi and Kannada, but the agent's transcriber is Deepgram nova-3 set to `en` with no multilingual setup ([bolna-languages.md](bolna-languages.md)).

**Evidence.** Voice of India tested 14 systems on unscripted phone calls (536 hours, 36,691 speakers; [arXiv:2604.19151](https://arxiv.org/abs/2604.19151), preprint). Word error rate, lower is better:

| System | Hindi | Kannada |
| --- | --- | --- |
| Sarvam Audio | 5.0% | 16.3% |
| Sarvam Saarika 2.5 | 6.2% | 16.4% |
| Amazon Transcribe | 6.8% | 18.6% |
| ElevenLabs Scribe v2 | 7.7% | 19.2% |
| Deepgram nova-3 | 13.0% | 53.7% |

Those Deepgram figures are for the correct language setting, so `en` should do worse. Clinical speech is harder still: in Indian psychiatric interviews the best system reached 18.5% in Hindi and 35.0% in Kannada, with patients recognised less well than doctors ([arXiv:2606.26901](https://arxiv.org/abs/2606.26901), preprint).

The language setting is a safety matter. On a noisy line, 7% of Hinglish emergency descriptions stayed recognisable with an Indian English setting, against 71% with automatic language detection ([arXiv:2612.16375](https://arxiv.org/abs/2612.16375), preprint).

**Implement**

- Use Bolna's documented `multilingual_config`, with Sarvam `saaras:v4` for `hi` and `kn`. It takes up to 50 keywords, so send the patient's own medicine names ([Sarvam on Bolna](https://bolna.ai/docs/sarvam-transcriber), [config reference](https://bolna.ai/docs/customizations/multilingual-config-reference)).
- The Bolna tools used earlier could not set this. Use the dashboard or the agent API. Confirm that the graph agent accepts it before relying on it.
- Until tested, say "English" in the interface, or mark the other languages as in testing.

**Open source:** [AI4Bharat IndicConformer](https://huggingface.co/ai4bharat/indic-conformer-600m-multilingual) (MIT) for offline re-transcription and [Indic Parler-TTS](https://huggingface.co/ai4bharat/indic-parler-tts) (Apache-2.0) for test audio. Both need access approval on Hugging Face.

**Effort:** 1 to 2 days to configure, 3 to 5 to test properly. **Measure:** accuracy on medicine names, numbers and yes/no, by language. Overall word error rate hides these.

### 2.2 Deterministic red flags and human handoff

**Gap.** Besides 1.4, the four catalog rules cover high fasting glucose, a draft glucose rule, high systolic pressure and repeated missed doses. Tested with all rules enabled:

- Glucose of 48 mg/dL: no rule fired.
- Blood pressure of 150/125: no rule fired.
- Blood pressure of 205/125: treated the same as 160.

**Evidence**

- ADA classes glucose below 70 mg/dL as level 1 and below 54 mg/dL as level 2 hypoglycaemia ([ADA Compendia 2026](https://diabetesjournals.org/compendia/article/2026/1/7/172319/Chapter-2-Hypoglycemia-Classification-and)). It says people aged 75 and over are at the highest risk in type 2 diabetes ([Standards of Care 2026](https://pmc.ncbi.nlm.nih.gov/articles/PMC12690178)).
- Triage chatbots recognised emergencies, then backed down when the person played symptoms down ([arXiv:2610.30412](https://arxiv.org/abs/2610.30412), preprint). A red flag must therefore latch: later reassurance cannot clear it.
- Fixed rules that bypass the model reached 96.0% safety compliance over 680 scenarios ([arXiv:2607.05055](https://arxiv.org/abs/2607.05055), preprint). Its code has no licence, so use the idea and not the code.
- Keyword lists alone are weak. One caught 47% of what human annotators found in check-in calls ([doi:10.2196/109721](https://doi.org/10.2196/109721)). Combine a rule list with a model that can only raise priority, never lower it.

**Implement**

- Add `intelligence/red_flags.py` with symptom phrases in three languages and scripts, plus low-glucose, diastolic and very-high-pressure rules in the catalog. **A clinician must set the thresholds and wording.** Ship them with `approved: false`, as the draft rule already does.
- Add an `urgent` priority. It is needed in the `intelligence/models.py` choices, the database constraint and `_add_event`.
- During a call, the agent says one approved sentence (call 108 or local emergency services), offers a transfer, and ends the routine questions.
- Alert a named person and require acknowledgement, with escalation if nobody responds.

**Effort:** 4 to 6 days plus clinical review. **Risk:** alert fatigue, and people treating this as an emergency service. Keep the current disclaimer. **Measure:** missed red flags in simulation (target zero), false alarms per 100 calls and time to acknowledgement.

### 2.3 Consent-gated scheduling, retries and family fallback

**Gap.** Calls go out only when someone triggers them. There is no scheduler, retry or voicemail logic. Call limits live in memory for each process, so a restart or a second worker resets them.

**Evidence**

- A Cochrane review of automated telephone systems found they can improve adherence and some outcomes, with certainty varying by condition ([doi:10.1002/14651858.cd009921.pub2](https://doi.org/10.1002/14651858.cd009921.pub2)). A meta-analysis of interactive voice calls found a small effect on medication adherence, OR 1.53 (95% CI 1.21 to 1.93) ([doi:10.1136/bmjopen-2017-018974](https://doi.org/10.1136/bmjopen-2017-018974)).
- **Family feedback has direct support.** In a small Bolivian trial (n=72, diabetes or hypertension), weekly automated calls were completed 62.0% of the time when a family member received feedback, against 44.9% without ([doi:10.1089/tmj.2015.0099](https://doi.org/10.1089/tmj.2015.0099)). In a US trial of calls plus caregiver and clinician feedback after discharge, controls had a 65% greater 90-day hospitalisation risk ([doi:10.1177/1062860620943673](https://doi.org/10.1177/1062860620943673)). A related report found no significant 30-day readmission benefit ([doi:10.1016/j.jcjq.2019.10.009](https://doi.org/10.1016/j.jcjq.2019.10.009)).
- An AI-call trial in atrial fibrillation offered an online survey after three failed attempts. Its quality-of-life result was not significant, with 103 of 385 planned participants ([doi:10.2196/64326](https://doi.org/10.2196/64326)).

**Implement**

- Tables `call_schedules` and `call_attempts`. Add preferred hours in IST, a daily cap, and stops for withdrawn consent, wrong number and "do not call".
- Suggested ladder, to test: retry later the same day, then the next day at another time, then message the family contact if that permission exists. "Not reached" stays Unconfirmed and never becomes "missed".
- Extend [family_service.py](../backend/app/services/family_service.py), which already handles permission and unanswered states.

**Open source:** [Procrastinate](https://github.com/procrastinate-org/procrastinate) (MIT) is the best fit. It uses the existing Postgres and has retries, locks and periodic jobs, so no Redis is needed. It needs Postgres, and local development uses SQLite. [pg_cron](https://github.com/citusdata/pg_cron) (PostgreSQL licence) is lighter but has no job retries. [Apprise](https://github.com/caronc/apprise) (BSD-2) can send family notifications.

**Effort:** 5 to 8 days. **Measure:** calls completed per scheduled call, attempts per completion and opt-outs.

### 2.4 Read back and show the evidence

This strengthens the product's most distinctive idea.

**Gap.** A reported fact shows its label but not the words behind it. The backend does not use the call transcript, so nobody can check a "Reported" item. Each call result can also store only one medicine's status.

**Evidence**

- LLMs kept the original uncertainty wording less than half the time in many clinical-text tests ([arXiv:2606.18471](https://arxiv.org/abs/2606.18471), preprint). That is how "I think I took it" becomes "taken".
- A small proof of concept required an exact quote for each judgement and otherwise left it incomplete. This exposed correct-looking answers with no valid evidence ([arXiv:2609.12156](https://arxiv.org/abs/2609.12156), preprint).
- Brief replies are not proof that all is well. In 233,159 check-in calls to older adults, short answers could reflect call design rather than wellbeing ([doi:10.2196/109721](https://doi.org/10.2196/109721)).

**Implement**

- In the call, read back numbers and dose reports: "You said 142, one-four-two. Is that right?"
- Add `call_evidence`: call, field, exact quote, turn, language and whether it was read back.
- Verify in code that the quote exists in the transcript. If not, save the fact as Unconfirmed.
- Show the quote on tap in the web app, with an "AI heard this" note and a correction button.
- Return a list of medicines per call.

**Open source:** [LangExtract](https://github.com/google/langextract) (Apache-2.0) maps extracted fields to source positions. For a few fields, a short exact-match check may be enough.

**Privacy:** transcripts are sensitive. Store only the quoted span by default, set a retention period, and consider [Presidio](https://github.com/data-privacy-stack/presidio) (MIT) for redaction. Test it on Indian names and languages first.

**Effort:** 5 to 7 days. **Measure:** share of reported facts with a verified quote, and the correction rate.

### 2.5 Simulated-call testing

**Gap.** The backend has 243 passing tests but none of them holds a conversation, and the repository has no CI workflow.

**Evidence**

- CareCall-Bench simulates a Bengaluru hospital line in matched English and Hinglish. The strongest open model passed 88% of single tries but only 64% of tasks on all four tries, so one good demo proves little ([arXiv:2612.16375](https://arxiv.org/abs/2612.16375), preprint).
- When callers interrupted an FAQ answer competitively, all four tested models lost required content in 30 of 30 runs ([arXiv:2608.29241](https://arxiv.org/abs/2608.29241), preprint).

**Implement.** Start with about 40 scripted calls across three languages: clear answers, "I think so", interruption, wrong person, a family member answering, a request for dose advice, hidden red flags, symptoms played down, refusal of consent and prompt injection. Check the database result with code. Use a model as judge only for tone. Run each four times.

| Tool | Licence | Use |
| --- | --- | --- |
| [CareCall-Bench](https://github.com/surgy-health/carecall-bench) | MIT | Closest match: privacy traps, red flags, Hinglish. New and unproven; no Kannada |
| [promptfoo](https://github.com/promptfoo/promptfoo) | MIT | Easiest start; includes red-team tests |
| [ServiceNow EVA](https://github.com/ServiceNow/eva) | MIT | Full audio bot-to-bot tests, later |
| [Eka medical speech set](https://huggingface.co/datasets/ekacare/eka-medical-asr-evaluation-dataset) | MIT | Indian accents and drug names |
| [PatientAgentBench](https://github.com/amazon-science/PatientAgentBench) | CC-BY-NC-4.0 | **Non-commercial.** Read it; do not build it in |

**Effort:** 4 to 6 days for the first set. Simulated patients do not replace a supervised pilot with real older adults.

---

## 3. Next: data and integration

### 3.1 Blood pressure from the cuff

**Gap.** Readings arrive by CSV or manual entry.

**Evidence.** Self-monitoring lowered systolic pressure by 3.2 mmHg on average at 12 months. Alone it did little (-1.0, 95% CI -3.3 to 1.2); with intensive support it reached -6.1 ([doi:10.1371/journal.pmed.1002389](https://doi.org/10.1371/journal.pmed.1002389)). The cuff matters less than the follow-up, so do this after section 2.

**Implement.** Begin with a photo of the cuff display that the person confirms, reusing the document confirm step. Then add Bluetooth. Show 7-day averages instead of reacting to single readings.

**Open source.** [omblepy](https://github.com/userx14/omblepy) reads many Omron cuffs but **has no licence, so its code cannot be reused** without the author's permission. The [Open Wearables](https://github.com/the-momentum/open-wearables) platform (MIT) is worth a look for phone health data. Avoid cuffless devices: Hypertension Canada says only validated cuffs support management ([doi:10.1093/ajh/hpae154](https://doi.org/10.1093/ajh/hpae154)).

**Effort:** 3 to 4 days for photos, 2 to 3 weeks for Bluetooth, which needs a phone app or bridge.

### 3.2 Glucose metrics

Compute time in range, time below range and coverage from the existing Nightscout data. The formulas are short; [iglu](https://github.com/irinagain/iglu) is GPL-2.0, so use it only to check results offline. For Libre users, [nightscout-librelink-up](https://github.com/timoschlueter/nightscout-librelink-up) (MIT) can run separately and feed Nightscout. Nightscout itself is AGPL-3.0: keep talking to it over its API and do not copy its code. **Effort:** 2 to 3 days.

### 3.3 FHIR export, then ABDM

**Why.** Clinics can receive the record without a custom integration, and the evidence labels travel with it.

**Implement.** Add `GET /patients/<id>/fhir`, mapping readings to `Observation`, medicines to `MedicationRequest`, dose reports to `MedicationStatement` with the person as `informationSource`, and labels to `Provenance`. Keep Unconfirmed items out of final observations.

**Open source.** [fhir.resources](https://github.com/nazrulworld/fhir.resources) (BSD) fits the Python backend. [Medplum](https://github.com/medplum/medplum) (Apache-2.0) is a full platform, more than is needed now. For ABDM, study [Care](https://github.com/ohcnetwork/care) (MIT) and its [ABDM plug-in](https://github.com/ohcnetwork/care-abdm) (I found no licence listed, so check first). The [NHA wrapper](https://github.com/NHA-ABDM/ABDM-wrapper) (Apache-2.0) was last pushed in February 2025.

**Effort:** 4 to 5 days for export. ABDM needs registration and certification, so start it only with a clinic partner.

### 3.4 Structured medicines

Medicine names are free text. Store brand, ingredient, strength and form, with the original text beside them, and have a person confirm each match. The [Indian Medicine Dataset](https://github.com/junioralive/Indian-Medicine-Dataset) (MIT) can suggest matches and supply speech keywords. Its source and accuracy are unverified, so never use it for doses or interactions. **Effort:** 3 to 4 days.

### 3.5 Personalised timing and wording

REINFORCE (n=60) raised measured adherence by 13.6 percentage points with adaptive text messages ([doi:10.1038/s41746-024-01028-5](https://doi.org/10.1038/s41746-024-01028-5)). It is one small trial of texts, not calls. Begin by honouring preferred times and learning from answered calls. Consider adaptive methods only after several hundred calls.

---

## 4. India: rules that affect the design

| Topic | Position | Design effect |
| --- | --- | --- |
| **Automated calls** | A September 2026 TRAI amendment reportedly counts artificial-voice calls as A2P calls that must be declared to the operator ([secondary source](https://kallix.in/blog/ai-calling-rules-india)) | Confirm with the telecom provider who files the declaration |
| **1601 numbers** | Open to hospitals with turnover of Rs 500 crore or more ([TRAI, 27 Nov 2026](https://trai.gov.in/sites/default/files/2026-11/PR_No164of2026.pdf)) | A small operator probably does not qualify; a hospital partner might |
| **Personal data** | Main DPDP duties are reported to start on 13 May 2027 ([secondary source](https://chambers.com/articles/does-the-dpdp-act-require-separate-notices-for-different-categories-of-data-principals)) | Purpose-specific consent, easy withdrawal, retention and breach process |
| **Medical device software** | CDSCO issued final guidance in July 2026. Intended use drives classification ([summary](https://www.emergobyul.com/news/india-cdsco-finalizes-guidance-medical-device-software)) | Red-flag rules may bring the product into scope. Get advice before a clinical launch |

Tell people at the start of every call that they are speaking to an AI and whether the call is recorded.

---

## 5. What not to build

- **Medicine or insulin dosing.** A voice AI trial improved insulin titration ([doi:10.1001/jamanetworkopen.2023.40232](https://doi.org/10.1001/jamanetworkopen.2023.40232)), but it had 32 patients and managed prescribed insulin in a clinical trial. It does not support dose advice here.
- **Dementia or mood detection from voice.** Studies show associations in selected groups. A false label would harm trust.
- **Forecasts shown as facts.** Keep TimesFM and GlucoFM behind a research flag. [Chronos](https://github.com/amazon-science/chronos-forecasting) (Apache-2.0) is an alternative, but another forecaster does not solve a user problem today.
- **Replacing Bolna now.** [Pipecat](https://github.com/pipecat-ai/pipecat) (BSD-2) and [LiveKit Agents](https://github.com/livekit/agents) (Apache-2.0) are strong and active. Moving means owning telephony, latency and reliability. Reconsider if Bolna cannot meet 2.1 or 2.2. Its [core](https://github.com/bolna-ai/bolna) is also MIT.
- **An LLM that decides priority alone.** It may raise priority. It must not lower or clear it.

## 6. Suggested sequence

Developer time for one person, excluding clinical and legal review. These are estimates.

| Phase | Work | Time | Ready when |
| --- | --- | --- | --- |
| **A. Make it true** | 1.1 to 1.5, basic CI | 1 to 1.5 weeks | Every documented call answer lands in the chart; no follow-up call without consent |
| **B. Make it safe** | 2.1, 2.2, 2.5 | 2.5 to 4 weeks | No missed red flags in simulation; name and number accuracy reported by language |
| **C. Make it run** | 2.3, 2.4 | 2 to 3 weeks | Calls run unattended; reported facts have a verified quote |
| **D. Connect it** | 3.1 photo, 3.2, 3.3 export, 3.4 | 2.5 to 3.5 weeks | A clinician can import the record |

After phase C, run a supervised pilot with 20 to 30 families for 4 to 6 weeks. Track calls completed, facts corrected, time to human action and opt-outs. That is enough to test feasibility, not health benefit. The evidence for AI calls improving hard outcomes is still thin, so the product should not claim it.
