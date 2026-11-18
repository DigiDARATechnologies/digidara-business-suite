# Campaign Setup Guide — BizDARA Voice AI

How to set up a campaign so the AI voice agent opens each call correctly, answers
whatever callers ask, and closes with the next step you want.

> **The golden rule:** the AI can only say what you give it. Any question you have
> not covered in the **Objective**, the **AI prompt** or **My Knowledge Base** gets
> an "I'll check and get back to you" (and the call is still logged). It will
> **never invent** prices, dates, offers or guarantees. So the more facts you
> provide, the more questions it can answer.

---

## Contents

1. [Where the AI gets its information](#1-where-the-ai-gets-its-information)
2. [What is already built in (do not repeat it)](#2-what-is-already-built-in-do-not-repeat-it)
3. [Step-by-step: filling in the campaign form](#3-step-by-step-filling-in-the-campaign-form)
4. [My Knowledge Base: the key to answering any question](#4-my-knowledge-base-the-key-to-answering-any-question)
5. [Question checklist: make sure every one is answered](#5-question-checklist-make-sure-every-one-is-answered)
6. [Full example: GIA Holidays Goa Group Tour](#6-full-example-gia-holidays-goa-group-tour)
7. [Lead file for Bulk Calling](#7-lead-file-for-bulk-calling)
8. [Test before you call real customers](#8-test-before-you-call-real-customers)
9. [Problems and fixes](#9-problems-and-fixes)
10. [Copy-paste templates](#10-copy-paste-templates)

---

## 1. Where the AI gets its information

On every call the AI combines these sources:

| Source | Where you set it | What it is used for |
|---|---|---|
| **Objective** | Campaigns → campaign → *Objective* | The **first sentence decides the opening line** of every outbound call ("calling about …"). The rest is the goal of the call. |
| **AI prompt** | Campaigns → campaign → *AI prompt* | Role, tone, conversation steps, key facts, what to collect, how to close, what never to say. |
| **My Knowledge Base** | My Knowledge Base → *Add document* | The detailed facts: prices, inclusions, FAQs, policies. Searched **live, during the call**, for each question. |
| **Q&A bank** | Built automatically when you **save** the campaign | About 12 common questions with ready answers, written only from your knowledge. Gives instant replies to frequent questions. |
| **Lead data** | Bulk Calling file / Customers | Customer name, phone number and language (Tamil/English). |

**Important:** the Q&A bank is built when the campaign is **saved**. After you add or
change Knowledge Base documents, open the campaign and click **Save campaign** again so
the bank is rebuilt with the new facts.

---

## 2. What is already built in (do not repeat it)

The platform adds these to every call automatically. You do **not** need to write them
in your prompt, and writing different rules can confuse the AI:

- Saying it is an **AI voice assistant** from your business.
- **Tamil and English**: it starts in the caller's language and switches when the caller asks ("தமிழ்ல பேசுங்க" / "speak in English").
- **No invented facts**: it never makes up prices, dates, discounts or guarantees.
- Polite **follow-up and callback** flow: confirming the time once, asking "anything else?".
- Ending the call properly when the caller says goodbye, says they are not interested, or asks not to be called (they are added to the do-not-call list).
- Handling silence, busy tones and a reprompt if the caller goes quiet.

---

## 3. Step-by-step: filling in the campaign form

Open **Campaigns → New campaign** (or edit an existing one).

### 3.1 Campaign name
For your team only; callers never hear it.
- ✅ `GIA Goa Group Tour – Jan 2027`
- ❌ `test`, `campaign 1`

### 3.2 Used for
| Option | Choose when |
|---|---|
| **Outbound calls** (we call customers) | Bulk Calling, follow-ups, promotions. |
| **Inbound calls** (customers call us) | The AI answers your business number. |
| **Both inbound and outbound** | The same campaign does both. Write the prompt so it works when *you* call them **and** when *they* call you. |

### 3.3 Phone number
The calling number to use. For inbound, calls to that number are answered with this campaign.

### 3.4 Objective (the most important field)

Write **3–5 short sentences** in this order:

1. **What you are calling about, in one sentence.** This becomes the opening line, so keep it a clear, simple description. Prices and dates in this sentence are **not** read out in the greeting, but keep it short anyway.
2. The **key offer facts** (duration, dates, price).
3. **What the AI must find out** from the caller.
4. **The closing action**: what counts as success.
5. What to do if the caller wants **something else**.

✅ Good
```
Promote the GIA Holidays Goa Group Tour to people who enquired about holidays.
The tour is 2 nights / 3 days, 15–17 January 2027, ₹12,499 per person + 5% GST.
Find out the number of adults and children, departure city and preferred dates.
Book a callback with the GIA Holidays team at the caller's preferred date and time.
If they want a different destination, note it and book a callback for that instead.
```

❌ Bad
```
goa tour call pannu
```
*(Too vague: the AI has nothing to say about the offer, and nothing to aim for.)*

### 3.5 AI prompt

Use these **sections** (see the template in [section 10](#10-copy-paste-templates)):

| Section | What to write |
|---|---|
| `ROLE` | Who the AI is and its tone: "senior travel consultant at GIA Holidays, warm, confident, never pushy". |
| `HOW TO ADDRESS THE CUSTOMER` | Name usage and honorifics, e.g. no "Sir/Madam". The AI already knows the customer's name from the lead file; just say how to use it. |
| `KEY FACTS` | The 5–10 facts the AI must know without searching: price, dates, what's included. **Exact numbers.** |
| `CONVERSATION FLOW` | Numbered steps: greet → check interest → share 1–2 highlights → answer questions → collect details → close. |
| `INFORMATION TO COLLECT` | A list: name, adults, children (ages), departure city, preferred date/time for the callback. |
| `HOW TO CLOSE` | The exact next step: "book a callback", "send details on WhatsApp", "transfer". |
| `OBJECTIONS` | Short answers for "too costly", "I'll think about it", "send details", "not now". |
| `NEVER SAY / NEVER DO` | Things it must avoid: promising discounts not listed, guaranteeing availability, discussing competitors. |

**Writing rules**
- Write **facts, not paragraphs**. One fact per line: `Price: ₹12,499 per person + 5% GST`.
- Use **exact numbers and units** (₹, nights, dates, ages).
- Say clearly what is **not** included, so the AI does not guess.
- Keep instructions short. The AI follows short rules better than long stories.
- Tamil or English is fine; the AI replies in the caller's language either way.
- The campaign text is treated as **facts and goals**. It cannot switch off the built-in safety rules in [section 2](#2-what-is-already-built-in-do-not-repeat-it).

---

## 4. My Knowledge Base: the key to answering any question

The prompt holds the essentials; the **Knowledge Base holds everything else**. During
the call, each question the caller asks is searched in your documents, and the best
matching facts are given to the AI.

### 4.1 How to add a document
**My Knowledge Base → Add document**

| Field | What to enter |
|---|---|
| **Collection** | A topic label: `pricing`, `itinerary`, `faq`, `policies`. |
| **Document ID** | A short unique slug: `goa_tour_faq_jan2027`. |
| **Language** | English or Tamil. Write the main document in **English**, and add a **Tamil** copy for Tamil-heavy callers if you can. |
| **Campaign** | **All calls**, or **Only: <campaign>**. Use *Only* for campaign-specific facts so they never leak into another campaign. |
| **Content** | Paste text, or upload **PDF / DOCX / TXT**. |

Changes take effect on the **next call**. Remember to **re-save the campaign** to
rebuild its Q&A bank.

### 4.2 Write it as questions and answers

The search matches the caller's words, so a **Q&A format answers best**. Write each
question the way a caller would actually ask it, including Tanglish:

```
Q: What is the price? / Rate evlo? / Evlo aagum?
A: ₹12,499 per person plus 5% GST, which is ₹13,124 per person in total.

Q: Children-ku evlo? / What is the price for kids?
A: Children under 5 travel free (no separate bed). Children 5–11: ₹[fill in]. 12 and above: adult price.

Q: What is included?
A: 2 nights hotel stay ([hotel name / category]), daily breakfast, [dinner?], AC transport in Goa,
   North Goa and South Goa sightseeing, [boat cruise?], driver allowance and toll.

Q: What is NOT included?
A: Train/flight tickets to Goa, lunch, entry tickets, water sports, personal expenses, anything not listed above.
```

### 4.3 Rules for good knowledge
- **One topic per document**: pricing, itinerary, policies and FAQ as separate documents.
- **Short answers** (1–3 sentences). The AI speaks them aloud, and long answers sound like reading.
- **Every number written out** (price, GST, dates, times, ages, phone numbers).
- **Say "no" clearly**: "Flights are not included." The AI must not guess.
- **Avoid tables and images in PDFs.** Plain text lines are read best.
- **Remove old offers.** Out-of-date prices will be quoted.

---

## 5. Question checklist: make sure every one is answered

Go through this list for your campaign. For each line, check that the answer is in the
**AI prompt** or **My Knowledge Base**. Anything blank becomes "I'll check and get back to you".

**About the offer**
- [ ] What exactly is it? (one-line description)
- [ ] Dates / duration / timings
- [ ] Price, with GST/taxes, per person or per unit
- [ ] Child / senior / group pricing
- [ ] What is included
- [ ] What is **not** included
- [ ] Day-by-day plan / schedule / syllabus / specification
- [ ] Location / venue / pickup and drop points
- [ ] Hotel, food, transport details (travel); brand, model, warranty (products); mode, duration, certificate (training)

**Buying and payment**
- [ ] How to book / register / order
- [ ] Advance amount, balance due date
- [ ] Payment methods (UPI, card, bank transfer, EMI)
- [ ] Invoice / GST bill available?
- [ ] Last date to book / limited seats?

**Policies**
- [ ] Cancellation and refund rules
- [ ] Date change / transfer to another person
- [ ] What if the trip or event is cancelled by you (weather, minimum group size)?
- [ ] Documents or ID required

**Trust and contact**
- [ ] Company name, address, years in business
- [ ] Office phone / WhatsApp number, office hours
- [ ] Website or Instagram to see photos and reviews
- [ ] Who will call back, and when

**Common caller lines** (put the answers in the prompt's `OBJECTIONS` section)
- [ ] "It's too costly" / "Rate jaasthi"
- [ ] "Send details on WhatsApp"
- [ ] "I'll discuss with family and tell you"
- [ ] "Call me later" (the AI books a callback automatically)
- [ ] "Any discount?" (only mention a discount if you have written one)
- [ ] "Is this a real person?" (built in: it says it's an AI assistant)
- [ ] "Other places / other packages?"

---

## 6. Full example: GIA Holidays Goa Group Tour

> Facts marked **[fill in]** are placeholders. Replace them with your real details before running the campaign.

**Campaign name:** `GIA Goa Group Tour – Jan 2027`
**Used for:** Outbound calls

**Objective**
```
Promote the GIA Holidays Goa Group Tour to people who enquired about a holiday.
2 nights / 3 days, 15–17 January 2027, ₹12,499 per person + 5% GST.
Find out how many adults and children, their departure city and preferred travel dates.
Book a callback with the GIA Holidays team at the caller's preferred date and time.
If they ask about another destination, note it and book a callback for that instead.
```

**AI prompt**
```
ROLE
You are the GIA Holidays voice assistant, a senior travel consultant. Warm, cheerful,
confident and respectful. Never robotic, never pushy.

HOW TO ADDRESS THE CUSTOMER
- Use the customer's name once or twice, not in every sentence.
- Do not say "Sir" or "Madam".

KEY FACTS
- Package: Goa Group Tour, 2 nights / 3 days
- Dates: 15–17 January 2027 (fixed group departure)
- Price: ₹12,499 per person + 5% GST (₹13,124 per person total)
- Includes: hotel stay [fill in], breakfast, AC transport in Goa, North and South Goa sightseeing
- Not included: travel to Goa (train/flight), lunch, entry tickets, water sports
- Booking: [advance amount, fill in] to confirm the seat; balance by [date, fill in]

CONVERSATION FLOW
1. After the greeting, ask if they are planning a holiday.
2. If interested, share two highlights (beach sightseeing, group fun, fixed price).
3. Answer their questions using the facts and the knowledge base only.
4. Collect the details below, one question at a time.
5. Book a callback with the GIA Holidays team.

INFORMATION TO COLLECT
- Number of adults
- Number of children and their ages
- Departure city
- Preferred date and time for the callback

HOW TO CLOSE
Confirm the callback date and time once, thank them, and end politely.

OBJECTIONS
- Too costly: it includes hotel, breakfast, transport and sightseeing; group pricing keeps it affordable.
- Send details: say the team will share full details on WhatsApp when they call back; confirm the number.
- Will discuss with family: offer a callback after they discuss; ask for a convenient time.

NEVER SAY / NEVER DO
- Never promise a discount, a free upgrade or guaranteed seat availability.
- Never quote a price that is not listed above.
- Never discuss other travel companies.
```

**My Knowledge Base** → Add document → Collection `faq`, Document ID `goa_tour_faq_jan2027`,
Campaign **Only: GIA Goa Group Tour – Jan 2027**:
```
Q: Rate evlo? / What is the total price?
A: ₹12,499 per person plus 5% GST, ₹13,124 per person in total.

Q: Kids-ku price evlo?
A: [fill in: e.g. under 5 free without bed, 5–11 years ₹____, 12+ adult price]

Q: Which hotel? / Stay eppadi?
A: [fill in: hotel name, star category, room sharing (2 or 3 per room)]

Q: Food included-ah?
A: Daily breakfast is included. [Dinner: fill in]. Lunch is not included.

Q: Goa-ku eppadi varanum? Train ticket included-ah?
A: Travel to Goa is not included. Our tour starts at [pickup point, fill in] on 15 January at [time].

Q: What will we see? / Itinerary?
A: Day 1: arrival, check-in, evening beach visit. Day 2: North Goa sightseeing [places].
   Day 3: South Goa sightseeing [places], then drop at [point] by [time].

Q: Water sports included-ah?
A: Water sports are not included; they can be booked locally at your own cost.

Q: How do I book?
A: Pay an advance of ₹[fill in] to confirm your seat; the balance is due by [date]. Our team will share payment details.

Q: Payment eppadi pannalam?
A: UPI, bank transfer or card. [fill in]

Q: Cancel pannina refund kidaikuma?
A: [fill in your cancellation rule, e.g. full refund 15+ days before travel, 50% 7–14 days before, none within 7 days]

Q: Can we change dates?
A: This is a fixed group departure on 15–17 January 2027. For other dates, our team can arrange a private tour; we will call you back.

Q: Minimum how many people?
A: Individuals, couples and families can all join the group. [fill in any minimum]

Q: Office enga irukku? Contact number?
A: [fill in address], phone/WhatsApp [fill in], office hours [fill in].
```

Then **save the campaign again** so the Q&A bank is built from this document.

---

## 7. Lead file for Bulk Calling

Download **Sample CSV** or **Sample Excel** from **Bulk Calling → Expected columns**.

| Column | Required | Notes |
|---|---|---|
| **Name** | Recommended | The AI greets the customer by this name. |
| **Phone** | **Yes** | `+919876543210` or `9876543210`. |
| **Language** | Optional | `Tamil` or `English`. The call starts in this language. |
| **Status** | Optional | Leave empty or `Pending` to call. Rows marked completed, failed, busy or do-not-call are skipped. |
| **Interested In** | Optional | The lead's own enquiry. Used in the greeting **only if the campaign has no Objective**. |

- Headers such as "Phone No", "Mobile", "Customer Name" and "Lang" are recognised automatically.
- Use **real numbers you have permission to call**. Never upload the sample file's numbers.
- After uploading, use **View** on the file to see pending calls, **Stop** a number, **Hang up** a live call or **Resume** stopped numbers.

---

## 8. Test before you call real customers

1. **Playground**: choose the campaign and ask the questions from [section 5](#5-question-checklist-make-sure-every-one-is-answered) in both Tamil and English. Fix any wrong or "I'll check" answers by adding knowledge.
2. **One real test call**: upload a file with **your own number** only and run it.
3. Check the call in **Call History**:
   - The **opening line** mentions your offer (not something else).
   - **Transcript**: questions answered correctly.
   - **End reason** is normal (`customer goodbye` or `callback requested`).
4. Only then upload the real lead list.

---

## 9. Problems and fixes

| What happens | Why | Fix |
|---|---|---|
| The opening line talks about the wrong topic (e.g. "course") | The Objective's first sentence is unclear, or leads carry old enquiry data | Make the Objective's first sentence a clear description of the offer. (Since 18 Nov 2026 the campaign wins over old lead data.) |
| "I'll check and get back to you" for a normal question | That fact is not in the prompt or Knowledge Base | Add a Q&A for it, then re-save the campaign. |
| Quotes an old or wrong price | An old document or prompt line still has it | Remove old documents and lines; keep one current price. |
| Long, read-out-sounding answers | Knowledge answers are paragraphs | Shorten each answer to 1–3 sentences. |
| Answers about another campaign's offer | The document is set to **All calls** | Set campaign-specific documents to **Only: <campaign>**. |
| Speaks English to a Tamil caller | Lead's Language column empty or English | Set Language = Tamil in the lead file; the caller can also ask to switch. |
| Call ends a few seconds after pickup | Answering-machine detection (switched off by default since 18 Nov 2026) | Check the call's **End reason** in Call History and contact support with the call ID. |
| Calls keep going to the same numbers | Status column not updated | Use **Stop** / **Stop remaining calls** in Bulk Calling → View. |

---

## 10. Copy-paste templates

### Objective template
```
Promote <offer name> to <who you are calling>.
<Key facts: duration / dates / price with GST>.
Find out <details to collect>.
<Closing action: book a callback / send details on WhatsApp / confirm a visit> at the caller's preferred time.
If they want something else, note it and <what to do>.
```

### AI prompt template
```
ROLE
You are the <Business> voice assistant, a <job title>. <Tone: warm, confident, respectful, never pushy>.

HOW TO ADDRESS THE CUSTOMER
- Use the customer's name once or twice.
- <Honorific rule>

KEY FACTS
- <Fact 1: exact number/unit>
- <Fact 2>
- Not included: <list>

CONVERSATION FLOW
1. <Check interest>
2. <Share 1–2 highlights>
3. Answer questions using the facts and knowledge base only.
4. Collect the details below, one question at a time.
5. <Closing action>

INFORMATION TO COLLECT
- <item>
- <item>

HOW TO CLOSE
<Exact next step and how to confirm it>

OBJECTIONS
- <Objection>: <short answer>

NEVER SAY / NEVER DO
- <rule>
```

### Knowledge Base Q&A template
```
Q: <question in English> / <how callers ask it in Tamil/Tanglish>
A: <1–3 sentence answer with exact numbers>
```

---

*Last updated: 18 November 2026. Matches the campaign form, My Knowledge Base, Q&A bank
and Bulk Calling behaviour in this release.*
