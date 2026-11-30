---
description: A 3-minute tour of coop-crew in plain English. The agents, what happens while you sleep, the morning page, what approving means, the safety guard, prepare mode and /stop.
disable-model-invocation: true
---

Show the student the tour below, exactly as written, from "# The coop-crew tour" to the end. Do not shorten, reword,
summarize or add to it, run no tools, and write nothing before or after it.

# The coop-crew tour

**The idea.** coop-crew is a team of AI helpers that does the repetitive parts of a co-op search: finding roles,
checking them against your rules, researching the company, and preparing a one-page resume and the form answers for
each one. It runs inside Claude Code on your own Claude plan. You make every decision. **Nothing is submitted or sent
until you approve that exact item.**

## The crew

Your Claude Code session is the conductor: it hands each helper (an "agent") one job, in order.

- **onboarder** runs `/setup`: it reads your CV, asks what a CV cannot tell it (dates, work authorization, rules) and
  writes your private profile.
- **inbox** reads your email without changing anything (Apple Mail, or emails you save as files): replies, deadlines,
  interview invites, and your NUworks job alerts.
- **scout-web** finds new co-op and internship postings on company job boards (Greenhouse, Lever, Ashby and others) and
  in startup portfolios. Never LinkedIn, never job aggregators.
- **screener** checks each role against your dates, cycle, city, work authorization, pay floor and rules. It keeps it,
  drops it with the reason, or asks you one exact question.
- **researcher** writes 3 to 6 facts about the company from the posting and the company's own site.
- **tailor** builds a one-page resume for the role from your confirmed facts only, plus the answers the form asks for.
- **editor** removes filler and clichés from every text, without adding anything.
- **gatekeeper** checks that each application is complete and puts it on your morning page.
- **outreach** drafts a short email when a strong company has no application form, and one follow-up later.
- **applicant** fills the application form, and submits it only after you approve it.
- **tracker** keeps the record of everything and writes your morning page.
- **scout-nuworks** is an optional NUworks reader. It is off, and stays off unless you turn it on yourself.

## While you sleep

If you turn on the daily schedule at the end of `/setup`, the crew starts at 06:30 on its own; otherwise you type
`/run`. One run goes in order: inbox, scouts, screener, researcher, tailor, editor, gatekeeper, outreach drafts, the
applicant (it fills forms), the sender, tracker. The applicant submits, and the sender sends, only what you approved.

## The morning page

`/today` opens **TODAY.html**. At the top: questions only you can answer, such as "this role says on-site 5 days, your
rule says 3: keep it?". Below: one review pack per application, with the company facts, the resume, the answers, any
soft flags you should know about, and a field log that shows every form field and where its value came from. Each pack
has an id. Plan on about 20 minutes with coffee.

## What approving means

Approving is you typing `/approve` and the id, for example `/approve quillstack-data-13ace8`. That one item, and
nothing else, goes ahead: the applicant re-checks that form and submits it, or an approved email waits for a sensible
weekday morning hour and goes out. A ready pack, a passed check, or you saying "looks good" is not approval. `/skip`
and an id closes an item without submitting it.

## Prepare mode and the safety guard

- **Prepare mode is the default.** Forms are filled and emails are saved as drafts. Sending email automatically is a
  setting you change yourself, and works with Apple Mail only.
- **A safety guard checks every action an agent tries**, in code, not on trust. It blocks submitting or sending any
  other way, approving on your behalf, editing the record directly, and loading LinkedIn or NUworks pages.
- **No invented facts.** Every number and name in a resume, answer or email must be in your confirmed facts or in the
  posting, or the build fails. Your work-authorization sentence is used word for word.
- **Your data stays on your laptop.** Your profile, resumes and records live in the coop-crew folder and are never
  committed or put into a web search. The agents read them through your own Claude plan.

## How /stop works

`/stop` turns on the kill switch: every agent stops at its next step, and every action that could submit, send or
change something is blocked. Only you turn it off, with `/crew-resume`. Creating a file named `STOP` in the folder
does the same.

## Try it

- `/demo --offline`: a run on a made-up student, in a few seconds (rules in code stand in for the agents). `/demo`
  does it with the real agents, in about 5 minutes.
- `/setup`: make it yours, in about 10 minutes from your CV.
- `/crew-doctor`: a health check, any time something seems wrong.
