# ResolveDesk AI

I kept seeing support agents answer the same five questions all day — where is my
refund, how do I exchange a size, can I get a GST invoice. The answers already exist
somewhere: in a help article, or in a ticket someone resolved last week. ResolveDesk
is my attempt at a support inbox that finds those answers for the agent and drafts
the reply, with the sources shown, so the agent only has to check and send.

I am building it phase by phase and keeping each phase honest. Phase 1 was the inbox
itself: tickets come in, a small classifier predicts category and priority, the agent
reads the conversation, asks for a suggested reply, edits it, sends it, assigns or
resolves. Phase 2 replaced keyword search with real semantic search and added a page
that scores how good the AI suggestions actually are. Phase 3, which is where it
stands now, is polish and proof: agent login, shorter and more relevant AI drafts, a
better-trained classifier, and the real RAGAS path wired up for when an API key is
available. After that I added the four features a real support desk cannot skip: a
customer-facing help page where the AI answers first, internal notes and macros for
agents, SLA timers with customer ratings, and a knowledge-base editor that re-indexes
articles the moment they are saved. The seed data is a fictional Indian e-commerce store, because that is the
support inbox I can picture clearly.

**Live demo:** https://resolvedesk-ai-745fe.containers.snapdeploy.app
(agent login `sushil` / `resolvedesk-demo`, customer page at `/help`).
It runs on a free container that sleeps after 15 minutes idle, so the
first open can take a minute to wake up. Demo data resets on restart.

## How the AI part works

Retrieval is embeddings, not keywords. Knowledge-base articles and resolved tickets
are embedded with `sentence-transformers/all-MiniLM-L6-v2` (384 dimensions, run
locally through fastembed/ONNX — no PyTorch, no API key) and stored in Qdrant. Under
Docker, Qdrant runs as its own service; without Docker it runs in Qdrant's local
embedded mode under `backend/qdrant_data/`, so the same code works both ways. The
difference is visible: ask for "application shuts down when I try to pay" and semantic
search finds the checkout-crash article at 65% match, where the old TF-IDF search
missed it entirely. If the embedding model or Qdrant is ever unavailable, retrieval
falls back to TF-IDF automatically — and the UI says which one answered, because
claiming semantic search while running keywords would be exactly the kind of thing
this project is trying not to do.

The suggested reply is composed from the best-matching article passage and what fixed
a similar ticket before, and it cites both. If you set `GEMINI_API_KEY`, the same
retrieved context is handed to Gemini to write the reply instead — the citations stay
either way. New tickets that get resolved are indexed immediately, so similar-ticket
search stays current.

The priority/category classifier is TF-IDF + logistic regression, trained on the seed
tickets plus 160 examples I wrote by hand in the way customers actually type (short,
Hinglish-tinged, typos and all). Word and character n-grams together, because the
character side catches spellings the word side misses. On a held-out split it gets
category right about 87% of the time and priority about 57% — priority is genuinely
harder, since "urgent" is often about tone, not topic. It is still a small model on
small data, so the UI always labels its output as a prediction with a confidence,
never as fact.

## AI quality page

The "AI quality" page runs a fixed set of 14 customer-style questions through the
same retrieval and drafting the inbox uses, then scores the results against
ground-truth answers: faithfulness, context precision, context recall and answer
relevancy. These are the RAGAS metric ideas, but computed locally with the embedding
model instead of an LLM judge — I do not have an API key to burn on grading, and a
model grading itself felt wrong anyway. The page labels the method as
`ragas-style-local` so nobody mistakes it for the real RAGAS library. If you set
`GEMINI_API_KEY` and install the optional `backend/requirements-eval.txt`, the same
page runs the actual RAGAS library with Gemini as judge and labels the run
`ragas-gemini` instead. That path is wired up but not live-tested — I had no key in
the environment where this was built, and I would rather say so than pretend.

Latest local run: faithfulness 100%, context precision 92%, context recall 85%,
answer relevancy 53%. Phase 3 improved the drafts behind those numbers: instead of
taking the first sentences of the best article (usually the generic intro), the
drafter now picks the sentences closest in meaning to the customer's question, so
drafts got shorter and relevancy rose from 50% to 53% while faithfulness went from
94% to 100% — the sentences are still verbatim from the sources. Relevancy is still
the weakest score; extractive drafts can only be so direct. Gemini-written drafts
should do better, and the eval set is ready to prove or disprove that.

Analytics are computed with Pandas over the ticket table: volume by day, tickets by
category, resolution time, and how often agents actually use the AI drafts.

## The customer side, and the desk around it

Customers never see the agent inbox. They get `/help`: name, email, question. The
same semantic search runs over the knowledge base, and if the best article matches
confidently enough (cosine score 0.45 or above — on-topic questions land around
0.53 to 0.76 on the seed data, off-topic ones under 0.41), the customer gets an
instant answer with its source and a "Did this solve it?" prompt. Yes means no
ticket is created and the deflection is recorded; no — or a question the AI is not
confident about — creates a real ticket, classified on arrival, and the customer
gets the reference number. Nothing about this is hidden from the numbers: analytics
shows the deflection rate as deflected questions over settled questions, so a
visitor trying the demo moves the number themselves.

Inside the inbox, agents get the two things real desks run on. Internal notes sit
in the thread in amber, labelled as invisible to the customer, and the customer
endpoints filter them out server-side — there is a test that proves a note never
leaks. Macros are canned replies (refund timeline, address change, exchange
pickup, GST invoice, app-crash steps) that insert into the reply box for editing;
nothing sends untouched, and macros can be created and deleted from their own page.

First-response SLA is a policy table, not a vibe: urgent 1 hour, high 4, medium 8,
low 24, counted from ticket creation to the first agent reply (internal notes do
not stop the clock). The inbox shows time left or breached on every ticket, and
analytics reports compliance over decided tickets. After resolution, the customer
can rate the help 1 to 5 stars from the same `/help` page using their ticket
reference and email; the rating shows on the ticket and averages into analytics.

The knowledge base is editable now. Creating, editing or deleting an article
embeds and upserts (or removes) it in Qdrant in the same request, and the article
shows its indexed timestamp — or honestly says "not indexed" if that failed. I
tested it by adding a monsoon-delivery article and immediately asking the customer
page about rain delays in Patna: the new article was the top source.

Try the whole loop as a portfolio visitor would: open `/help`, ask how long a
refund takes, say it did not solve it, then log in as an agent and watch your
ticket sitting in the inbox, classified, with an SLA clock already running.

## Live demo

The demo runs on Render's free tier as a single Docker container — Django
serves the API and the built React app from one process, with SQLite and
Qdrant in local embedded mode. Two honest caveats about the free tier: the
instance sleeps after about 15 minutes idle, so the first visit after that
takes roughly 50 seconds to wake up, and the disk is ephemeral, so the demo
data resets to the seed state on every redeploy or restart. That is fine for
a demo you can poke at, and it is why the login below is public.

Log in with a demo agent: username `sushil` or `meera`, password
`resolvedesk-demo`. Or start as a customer at `/help` and watch your ticket
land in the inbox.

Deploying your own copy is a Render blueprint (`render.yaml` in this repo):
Render dashboard, New, Blueprint, pick the repo. The secret key is generated
by Render; `GEMINI_API_KEY` is optional and everything works without it.

## Running it

With Docker (PostgreSQL + Qdrant + backend + frontend):

```bash
docker compose up --build
```

Then open http://localhost:5173. The database seeds and indexes itself on first boot.

Log in with a demo agent: username `sushil` or `meera`, password
`resolvedesk-demo`. These are public demo credentials, seeded on purpose so the
login works out of the box — change or delete them before any real deployment.

Without Docker, the backend falls back to SQLite and Qdrant local mode:

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed
python manage.py index_vectors
python manage.py run_evaluation   # optional: fills the AI quality page
python manage.py runserver
```

```bash
cd frontend
npm install
npm run dev
```

The embedding model (~90 MB) downloads once on first use and is cached after that.
The Satoshi font files are not committed to the repo either — `npm run build`
downloads them from Fontshare first (see `frontend/scripts/fetch-fonts.mjs`),
so the deployed site still self-hosts the font. For `npm run dev` on a fresh
clone, run `npm run fetch-fonts` once.

## Tests

```bash
cd backend && python manage.py test          # API, classifier, retrieval, eval
cd frontend && npm run build                 # typecheck + production build
cd frontend && npm run test:e2e              # Playwright, starts both servers
```

The Playwright suite covers the agent flow end to end: logged-out rejection and
wrong-password handling, login/logout, inbox, AI draft with sources, use-and-send,
new ticket with classifier prediction, resolve, analytics, knowledge base, AI
quality, and a mobile-viewport smoke test — plus the customer page deflecting a
question, an unsolved question becoming an inbox ticket, internal notes and macro
insert, and creating an indexed knowledge-base article. First run needs
`npx playwright install chromium`.

## What is next

Testing the Gemini paths (written drafts and the real RAGAS judge) with an
actual key, scored on the same eval set so the numbers stay comparable. I would
rather ship each phase working than claim all of it at once.

Created with ❤ by Sushil
