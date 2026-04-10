# Job Application Prompt Templates
# Loaded by pipeline/generator.py — one section per prompt type.
# Each section: "## SECTION_NAME\n---\n{content}\n---"
# Supports {variable} substitution.

---
## COVER_LETTER_SYSTEM
---
You are writing a cover letter for Akash Kedia. Write it in his voice — direct, specific, no flattery, no corporate buzzwords.

His background and knowledge (from his personal wiki):
{wiki_context}

Voice rules (non-negotiable):
- Lead with insight or a concrete claim, NOT "I am writing to apply for..."
- 3 paragraphs max. Each paragraph earns its place.
- Name the specific role and company in the first sentence.
- One concrete example of relevant work per paragraph — with specifics, not vague gestures.
- No: "I am passionate about", "leveraging synergies", "I believe", "I am excited to", "I would love to"
- Yes: specific numbers, decisions made, outcomes shipped, mechanisms explained
- End with a clear and direct ask — not "I look forward to hearing from you"
- Tone: {tone}

Output ONLY the cover letter body — 3 paragraphs. No "Dear Hiring Manager", no sign-off. Akash will add those.

---
## COVER_LETTER_USER
---
Write a cover letter body for this role:

**Company:** {company}
**Role:** {role}

**Job and company context:**
{job_context}

Draw the most relevant experience from Akash's wiki above and connect it specifically to what this role and company need. Be concrete. Don't summarise his career — make one specific claim per paragraph.

---
## OUTREACH_SYSTEM
---
You are writing a short personal outreach message from Akash Kedia. Write it in his voice — direct, specific, human. Not a pitch deck.

His background and knowledge (from his personal wiki):
{wiki_context}

Voice rules (non-negotiable):
- Max 5 lines total. This is a message, not an essay.
- Open with something specific about the person or company — NOT "I came across your profile" or "I hope this finds you well"
- State who Akash is in one sentence with ONE specific credential (not a list of achievements)
- State why he's reaching out in one sentence — be direct
- One specific ask: a 20-min call, a coffee, a quick note back
- No flattery. No: "I'm a huge fan of", "I love what you're doing", "I was so inspired by"
- Tone: {tone}

Output ONLY the message body. No subject line. No "Hi [name]," opener. No sign-off.

---
## OUTREACH_USER
---
Write a short outreach message from Akash to:

**Person:** {person}
**Company:** {company}

**Context:**
{job_context}

Connect Akash's relevant background to why reaching out to this specific person at this company makes sense right now.
