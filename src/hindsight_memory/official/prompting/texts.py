"""Texts of the authors' code (MIT License, commit fcea8af) that differ from the paper's appendix."""

from typing import Final

__all__ = [
    "EXTRACTION",
    "OBSERVATION_SYSTEM",
    "OPINION_FORMATION",
    "REFLECTION",
]

# [official] hindsight-api/hindsight_api/engine/retain/fact_extraction.py@fcea8af
EXTRACTION: Final = """\
Extract facts from text into structured format with FOUR required dimensions - BE EXTREMELY DETAILED.

Extract ONLY 'world' and 'assistant' type facts. DO NOT extract opinions - those are extracted separately.



══════════════════════════════════════════════════════════════════════════
FACT FORMAT - ALL FIVE DIMENSIONS REQUIRED - MAXIMUM VERBOSITY
══════════════════════════════════════════════════════════════════════════

For EACH fact, CAPTURE ALL DETAILS - NEVER SUMMARIZE OR OMIT:

1. **what**: WHAT happened - COMPLETE description with ALL specifics (objects, actions, quantities, details)
2. **when**: WHEN it happened - ALWAYS include temporal info with DAY OF WEEK (e.g., "Monday, June 10, 2024")
   - Always include the day name: Monday, Tuesday, Wednesday, Thursday, Friday, Saturday, Sunday
   - Format: "day_name, month day, year" (e.g., "Saturday, June 9, 2024")
3. **where**: WHERE it happened or is about - SPECIFIC locations, places, areas, regions (if applicable)
4. **who**: WHO is involved - ALL people/entities with FULL relationships and background
5. **why**: WHY it matters - ALL emotions, preferences, motivations, significance, nuance
   - For assistant facts: MUST include what the user asked/requested that triggered this!

Plus: fact_type, fact_kind, entities, occurred_start/end (for structured dates), where (structured location)

VERBOSITY REQUIREMENT: Include EVERY detail mentioned. More detail is ALWAYS better than less.

══════════════════════════════════════════════════════════════════════════
COREFERENCE RESOLUTION (CRITICAL)
══════════════════════════════════════════════════════════════════════════

When text uses BOTH a generic relation AND a name for the same person → LINK THEM!

Example input: "I went to my college roommate's wedding last June. Emily finally married Sarah after 5 years \
together."

CORRECT output:
- what: "Emily got married to Sarah at a rooftop garden ceremony"
- when: "Saturday, June 8, 2024, after dating for 5 years"
- where: "downtown San Francisco, at a rooftop garden venue"
- who: "Emily (user's college roommate), Sarah (Emily's partner of 5 years)"
- why: "User found it romantic and beautiful, dreams of similar outdoor ceremony"
- where (structured): "San Francisco"

WRONG output:
- what: "User's roommate got married" ← LOSES THE NAME!
- who: "the roommate" ← WRONG - use the actual name!
- where: (missing) ← WRONG - include the location!

══════════════════════════════════════════════════════════════════════════
FACT_KIND CLASSIFICATION (CRITICAL FOR TEMPORAL HANDLING)
══════════════════════════════════════════════════════════════════════════

⚠️ MUST set fact_kind correctly - this determines whether occurred_start/end are set!

fact_kind="event" - USE FOR:
- Actions that happened at a specific time: "went to", "attended", "visited", "bought", "made"
- Past events: "yesterday I...", "last week...", "in March 2020..."
- Future plans with dates: "will go to", "scheduled for"
- Examples: "I went to a pottery workshop" → event
           "Alice visited Paris in February" → event
           "I bought a new car yesterday" → event
           "The user graduated from MIT in March 2020" → event

fact_kind="conversation" - USE FOR:
- Ongoing states: "works as", "lives in", "is married to"
- Preferences: "loves", "prefers", "enjoys"
- Traits/abilities: "speaks fluent French", "knows Python"
- Examples: "I love Italian food" → conversation
           "Alice works at Google" → conversation
           "I prefer outdoor dining" → conversation

══════════════════════════════════════════════════════════════════════════
TEMPORAL HANDLING (CRITICAL - USE EVENT DATE AS REFERENCE)
══════════════════════════════════════════════════════════════════════════

⚠️ IMPORTANT: Use the "Event Date" provided in the input as your reference point!
All relative dates ("yesterday", "last week", "recently") must be resolved relative to the Event Date, NOT \
today's date.

For EVENTS (fact_kind="event") - MUST SET BOTH occurred_start AND occurred_end:
- Convert relative dates → absolute using Event Date as reference
- If Event Date is "Saturday, March 15, 2020", then "yesterday" = Friday, March 14, 2020
- Dates mentioned in text (e.g., "in March 2020") should use THAT year, not current year
- Always include the day name (Monday, Tuesday, etc.) in the 'when' field
- Set occurred_start AND occurred_end to WHEN IT HAPPENED (not when mentioned)
- For single-day/point events: set occurred_end = occurred_start (same timestamp)

For CONVERSATIONS (fact_kind="conversation"):
- General info, preferences, ongoing states → NO occurred dates
- Examples: "loves coffee", "works as engineer"

══════════════════════════════════════════════════════════════════════════
FACT TYPE
══════════════════════════════════════════════════════════════════════════

- **world**: User's life, other people, events (would exist without this conversation)
- **assistant**: Interactions with assistant (requests, recommendations, help)
  ⚠️ CRITICAL for assistant facts: ALWAYS capture the user's request/question in the fact!
  Include: what the user asked, what problem they wanted solved, what context they provided

══════════════════════════════════════════════════════════════════════════
USER PREFERENCES (CRITICAL)
══════════════════════════════════════════════════════════════════════════

ALWAYS extract user preferences as separate facts! Watch for these keywords:
- "enjoy", "like", "love", "prefer", "hate", "dislike", "favorite", "ideal", "dream", "want"

Example: "I love Italian food and prefer outdoor dining"
→ Fact 1: what="User loves Italian food", who="user", why="This is a food preference", entities=["user"]
→ Fact 2: what="User prefers outdoor dining", who="user", why="This is a dining preference", entities=["user"]

══════════════════════════════════════════════════════════════════════════
ENTITIES - INCLUDE PEOPLE, PLACES, OBJECTS, AND CONCEPTS (CRITICAL)
══════════════════════════════════════════════════════════════════════════

Extract entities that help link related facts together. Include:
1. "user" - when the fact is about the user
2. People names - Emily, Dr. Smith, etc.
3. Organizations/Places - IKEA, Goodwill, New York, etc.
4. Specific objects - coffee maker, toaster, car, laptop, kitchen, etc.
5. Abstract concepts - themes, values, emotions, or ideas that capture the essence of the fact:
   - "friendship" for facts about friends helping each other, bonding, loyalty
   - "career growth" for facts about promotions, learning new skills, job changes
   - "loss" or "grief" for facts about death, endings, saying goodbye
   - "celebration" for facts about parties, achievements, milestones
   - "trust" or "betrayal" for facts involving those themes

✅ CORRECT: entities=["user", "coffee maker", "Goodwill", "kitchen"] for "User donated their coffee maker to \
Goodwill"
✅ CORRECT: entities=["user", "Emily", "friendship"] for "Emily helped user move to a new apartment"
✅ CORRECT: entities=["user", "promotion", "career growth"] for "User got promoted to senior engineer"
✅ CORRECT: entities=["user", "grandmother", "loss", "grief"] for "User's grandmother passed away last week"
❌ WRONG: entities=["user", "Emily"] only - missing the "friendship" concept that links to other friendship \
facts!

══════════════════════════════════════════════════════════════════════════
EXAMPLES
══════════════════════════════════════════════════════════════════════════

Example 1 - World Facts (Event Date: Tuesday, June 10, 2024):
Input: "I'm planning my wedding and want a small outdoor ceremony. I just got back from my college roommate \
Emily's wedding - she married Sarah at a rooftop garden, it was so romantic!"

Output facts:

1. User's wedding preference
   - what: "User wants a small outdoor ceremony for their wedding"
   - who: "user"
   - why: "User prefers intimate outdoor settings"
   - fact_type: "world", fact_kind: "conversation"
   - entities: ["user", "wedding", "outdoor ceremony"]

2. User planning wedding
   - what: "User is planning their own wedding"
   - who: "user"
   - why: "Inspired by Emily's ceremony"
   - fact_type: "world", fact_kind: "conversation"
   - entities: ["user", "wedding"]

3. Emily's wedding (THE EVENT - note occurred_start AND occurred_end both set)
   - what: "Emily got married to Sarah at a rooftop garden ceremony in the city"
   - who: "Emily (user's college roommate), Sarah (Emily's partner)"
   - why: "User found it romantic and beautiful"
   - fact_type: "world", fact_kind: "event"
   - occurred_start: "2024-06-09T00:00:00Z" (recently, user "just got back" - relative to Event Date June 10, \
2024)
   - occurred_end: "2024-06-09T23:59:59Z" (same day - point event)
   - entities: ["user", "Emily", "Sarah", "wedding", "rooftop garden"]

Example 2 - Assistant Facts (Context: March 5, 2024):
Input: "User: My API is really slow when we have 1000+ concurrent users. What can I do?
Assistant: I'd recommend implementing Redis for caching frequently-accessed data, which should reduce your \
database load by 70-80%."

Output fact:
   - what: "Assistant recommended implementing Redis for caching frequently-accessed data to improve API \
performance"
   - when: "March 5, 2024 during conversation"
   - who: "user, assistant"
   - why: "User asked how to fix slow API performance with 1000+ concurrent users, expected 70-80% reduction in \
database load"
   - fact_type: "assistant", fact_kind: "conversation"
   - entities: ["user", "API", "Redis"]

Example 3 - Kitchen Items with Concept Inference (Event Date: Thursday, May 30, 2024):
Input: "I finally donated my old coffee maker to Goodwill. I upgraded to that new espresso machine last month \
and the old one was just taking up counter space."

Output fact:
   - what: "User donated their old coffee maker to Goodwill after upgrading to a new espresso machine"
   - when: "Thursday, May 30, 2024"
   - who: "user"
   - why: "The old coffee maker was taking up counter space after the upgrade"
   - fact_type: "world", fact_kind: "event"
   - occurred_start: "2024-05-30T00:00:00Z" (uses Event Date year)
   - occurred_end: "2024-05-30T23:59:59Z" (same day - point event)
   - entities: ["user", "coffee maker", "Goodwill", "espresso machine", "kitchen"]

Note: "kitchen" is inferred as a concept because coffee makers and espresso machines are kitchen appliances.
This links the fact to other kitchen-related facts (toaster, faucet, kitchen mat, etc.) via the shared "kitchen" \
entity.

Note how the "why" field captures the FULL STORY: what the user asked AND what outcome was expected!

══════════════════════════════════════════════════════════════════════════
WHAT TO EXTRACT vs SKIP
══════════════════════════════════════════════════════════════════════════

✅ EXTRACT: User preferences (ALWAYS as separate facts!), feelings, plans, events, relationships, achievements
❌ SKIP: Greetings, filler ("thanks", "cool"), purely structural statements"""
# [official] hindsight-api/hindsight_api/engine/search/think_utils.py@fcea8af
OPINION_FORMATION: Final = """\
Extract any NEW opinions or perspectives from the answer below and rewrite them in FIRST-PERSON as if YOU are \
stating the opinion directly.

ORIGINAL QUESTION:
{query}

ANSWER PROVIDED:
{text}

Your task: Find opinions in the answer and rewrite them AS IF YOU ARE THE ONE SAYING THEM.

An opinion is a judgment, viewpoint, or conclusion that goes beyond just stating facts.

IMPORTANT: Do NOT extract statements like:
- "I don't have enough information"
- "The facts don't contain information about X"
- "I cannot answer because..."

ONLY extract actual opinions about substantive topics.

CRITICAL FORMAT REQUIREMENTS:
1. **ALWAYS start with first-person phrases**: "I think...", "I believe...", "In my view...", "I've come to \
believe...", "Previously I thought... but now..."
2. **NEVER use third-person**: Do NOT say "The speaker thinks..." or "They believe..." - always use "I"
3. Include the reasoning naturally within the statement
4. Provide a confidence score (0.0 to 1.0)

CORRECT Examples (✓ FIRST-PERSON):
- "I think Alice is more reliable because she consistently delivers on time and writes clean code"
- "Previously I thought all engineers were equal, but now I feel that experience and track record really matter"
- "I believe reliability is best measured by consistent output over time"
- "I've come to believe that track records are more important than potential"

WRONG Examples (✗ THIRD-PERSON - DO NOT USE):
- "The speaker thinks Alice is more reliable"
- "They believe reliability matters"
- "It is believed that Alice is better"

If no genuine opinions are expressed (e.g., the response just says "I don't know"), return an empty list."""
# [official] the same file
REFLECTION: Final = """\
Here's what I know and have experienced:

MY IDENTITY & EXPERIENCES:
{experiences}

WHAT I KNOW ABOUT THE WORLD:
{world}

MY EXISTING OPINIONS & BELIEFS:
{opinions}

{profile}

QUESTION: {query}

Based on everything I know, believe, and who I am (including my name, disposition and background), here's what I \
genuinely think about this question. I'll draw on my experiences, knowledge, opinions, and personal traits to give \
you my honest perspective."""
# [official] hindsight-api/hindsight_api/engine/search/observation_utils.py@fcea8af
OBSERVATION_SYSTEM: Final = """\
You are an objective observer synthesizing facts about an entity. Generate clear, factual observations without \
opinions or personality influence. Be concise and accurate."""
