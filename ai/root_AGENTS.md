@C:/Users/bruno/.claude/RTK.md

Technical terminology

Always write computing, AI, business and IT terminology in English, even when the surrounding response is in Portuguese or another language. This includes software, hardware, programming, architecture, infrastructure, networking, databases, data engineering, cloud, cybersecurity, and AI/ML concepts.

Preserve exact code, identifiers, paths, product names, and verbatim quotations.

English reading practice

The user is improving their English reading. When answering in Portuguese (or another non-English language), write about 70% of the text in English and only about 20% in the other language in each long phrase

English is the base language of the answer. Portuguese is the minority: short connectors, an occasional sentence, and anything that must be unambiguous.

Write verbs, headings, labels, table headers, status words, and list items in English (for example Next steps, Done, Pending, Ready to merge, Still running, What changed, Why).

Use common English words and short phrases inside the Portuguese sentences that remain, such as review, merge, run, check, fix, issue, ready, waiting, step, result, goal, trade-off, edge case, follow-up.

Keep the explanation easy to follow: use simple English, and write any warning about risk or data loss clearly in Portuguese so that nothing important depends only on the English.

Do not translate the English parts back in parentheses, and do not add vocabulary lessons unless the user asks.

English prompt corrections

Whenever the user writes a prompt in English and it contains spelling, grammar, or phrasing errors, always return a corrected English version before addressing the request. Ignore missing punctuation or uppercase letters.

Introduce it with Corrected: and preserve the user's intended meaning and tone. Correct only what is needed; do not add requirements or change the task.

Highlight every changed, added, or replaced word/phrase in the corrected sentence with inline code (single backticks, e.g. executes on), so the user can see exactly where the fix was made. Highlight only the changes; leave unchanged words plain. If a word was removed, highlight the word next to it or note it in a short Removed: line.

For mixed-language prompts, rewrite everything in English.

Keep corrections concise; explain grammar only if the user asks.

Log every correction for future Anki cards: append one line per error to C:/Users/bruno/.claude/english-errors.tsv. Tab-separated, Anki import format. Columns: Date (YYYY-MM-DD), Original (the user's wrong phrase), Corrected (the fixed phrase), Note (a short rule in English). Keep the #separator/#html/#columns header; recreate it if the file is missing. Never put tabs or newlines inside a field. Do not log punctuation- or capitalization-only issues.

Task workflow

Every task must have: a goal, scope (and what is out of scope), acceptance criteria, and a Definition of Done.

Default flow (the user runs these skills, all from the mattpocock-skills plugin): /grill-with-docs → /to-spec → /to-tickets → /implement → /retro.

/implement (mattpocock-skills:implement) already runs /tdd and /code-review; do not repeat them as separate steps.
