# TrailDesk · Five-minute demo day pitch

Use the four slides and a live browser tab. Start the app before presenting. Reload the home page to bring back the wet tent example. The timings include clicking and short pauses. The italic lines are stage directions.

## 0:00–0:40 · Slide 1 · The support decision

Imagine you work at an outdoor store. A customer has just returned from a rainy weekend. Their tent leaked, it is still wet, and they are about to put it in a box. They ask, “Can I send it back today?”

You could look up the general return window and give them a perfectly accurate answer about thirty days. You would still miss the most important instruction. The customer has to dry the tent first.

I built TrailDesk to help a support agent find that instruction and check it before replying.

## 0:40–1:50 · Live demo · Trace the answer

*Switch to the browser. Point to the wet tent question and the highlighted passage.*

This fictional store has six short handbooks. I split them into twenty-four policy sections. Some questions look very similar. A broken tent pole, a leaking tent and a tent that is still wet all involve different decisions.

Here is the answer. The first line says not to ship a wet tent. The next line tells the customer what to do instead. The original passage also asks for photos if it leaked. That detail matters in this case, so I would include it in my reply.

*Select the second match, then click [1] to return to the original.*

I can compare another policy without losing the link to my first answer. I can also upload a new PDF, Word document or text file and search just that file. Everything runs on this computer.

## 1:50–2:55 · Slide 2 and live demo · A model gets it wrong

*Choose Boot exchange. Show the outdoor restriction. Return to slide 2.*

Here is the most useful mistake I found. I asked whether I could swap hiking boots after wearing them outside. The language model produced a one-word draft. “Yes.” The store policy says the opposite.

That changed how I designed the product. MiniLM represents each question and passage as a vector. FAISS finds the closest passages. A small language model called FLAN-T5 reads the strongest matches and drafts a summary.

The draft helps rank sentences. The agent sees the selected sentences straight from the handbook, with the source beside them. In this case we get both the indoor allowance and the outdoor restriction. The agent can explain the difference before the customer pays to mail the boots.

## 2:55–4:05 · Slide 3 · The harder test

On twenty-four basic questions, search found the right section every time. But on a harder set, four answers missed the detail the agent needed. For example, the tool found the invoice policy and left out the sentence about sending another copy by email.

I improved ranking and sentence selection. All four examples now pass. Since I had seen those questions, I froze the code and tested both versions on forty-eight fresh questions about the same handbooks.

Both versions found the right section forty-five times. The required detail appeared in thirty-nine answers before and forty-two after.

What happens when the handbook is silent? On twelve new questions, the tool declined three, flagged seven, and showed two unrelated extracts without a warning. That is why an agent still checks the source. These are synthetic tests.

## 4:05–5:00 · Slide 4 · The business decision

I would start with a small trial on anonymized tickets. Give two groups of agents the same cases. One group uses the current handbook. The other uses TrailDesk. Ask a supervisor to grade each decision without knowing which tool the agent used.

I would measure how long it takes to reach a verified answer and how often an agent applies the wrong rule. A fast search only creates business value if the complete decision is faster and at least as accurate.

For the customer holding that wet tent, the outcome is simple. Dry it first, take photos of the leak, and send the right information the first time. That is the decision I want the pilot to test.

*Pause for questions.*
