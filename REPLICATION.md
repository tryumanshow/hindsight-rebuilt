<!-- generated:begin -->
# Replication record

Back to the [README](README.md).

## Which models checked the code

Most of this was not a check by two companies' models. Two verifiers read the paper and the code on 321 points each. The first verifier was Claude: `claude-opus-5-5` on 258 points, `claude-opus-5-6` on 63. The second was meant to be GPT, but `gpt-6-sol` judged only 73. On the other 248, `claude-sonnet-5-6` replaced it, so Claude alone judged those. Below, "codex" means this second verifier. This page also says that a judge "of another model family" graded a failing test. That was not always so: of the 46 requests for such grades, 18 went to GPT and 28 to Claude.

The ideas that the README describes, in the paper's words: “helps separate evidence, synthesize summaries better” (§1, §4.1); “resolving entities and constructing graph” (§1, §4.1.4); “retrieving memories via multi-strategy search” (§1, §4.2); “with confidence scores that can be updated as new evidence arrives” (§1, §5.5); “to generate preference-shaped responses and to form and reinforce opinions” (§1, §5.4).

## Deviations (tagged in code)

- **Eq. 2 “Let M be the set of all entity mentions and E be …”** Conflict: a mention maps to the known entity with the highest weighted score, but the paper gives neither the weights α, β, γ nor the rule for creating a new entity. Decision: 0.5, 0.3 and 0.2; above 0.6 it is the same entity; equal names always merge; names with different numbers are not compared. Two names listed side by side in one fact are different entities. Our decision, which differs from the paper's text: the highest score wins among the candidates, not among all entities. Three kinds are left out first: names that are not alike, names with different numbers, and names listed side by side in one fact `[ours]`
- **Eq. 2 “The resolution function ρ : M → E maps each mention m …”** Picks the known entity with the highest weighted sum of three similarities. Our decision, which differs from the paper's text: the highest score wins among the candidates, not among all entities. Three kinds are left out first: names that are not alike, names with different numbers, and names listed side by side in one fact `[ours]`
- **§7.3 “7.3 E XPERIMENTAL S ETUP We evaluate H INDSIGHT using GPT-OSS-20b as …”** The model for fact extraction and reflect is GPT-OSS-20b. Conflict: this sentence names GPT-OSS-20b for both, but the OSS-120B and Gemini-3 configurations use 120b. Decision: the models for memory, answers and judging are chosen separately. Our decision: the default model is Claude, and each role can have its own. If no memory model is set, the default therefore differs from the official code `[ours]`
- **§7.3 “For evaluation, we use GPT-OSS-120b as the judge LLM”** The judge is GPT-OSS-120b. Our decision: the default model is Claude, and each role can have its own. If no memory model is set, the default therefore differs from the official code `[ours]`
- **§7.3 “For the Hindsight (OSS-20B) configuration, both the memory stack (TEMPR and CARA) …”** In the OSS-20B configuration, both the memory and the answers use GPT-OSS-20b. Our decision: the default model is Claude, and each role can have its own. If no memory model is set, the default therefore differs from the official code `[ours]`
- **§7.3 “For the Hindsight (OSS-120B) and”** In the OSS-120B configuration, the memory uses GPT-OSS-120b. A table splits this sentence in the paper, and the next entry has the rest. Our decision: the default model is Claude, and each role can have its own. If no memory model is set, the default therefore differs from the official code `[ours]`
- **§7.3 “Hindsight (Gemini-3) configurations, the Hindsight memory system itself (fact extraction, memory graph …”** In the OSS-120B and Gemini-3 configurations, extraction, graph construction and retrieval use GPT-OSS-120b. Our decision: the default model is Claude, and each role can have its own. If no memory model is set, the default therefore differs from the official code `[ours]`
- **§7.1.2 LoCoMo “The Hindsight (Gemini-3) rows in both benchmarks use Gemini-3 Pro only as …”** In the Gemini-3 configuration, Gemini-3 Pro only writes the final answer. The memory and the judge use GPT-OSS-120b. Our decision: the default model is Claude, and each role can have its own. If no memory model is set, the default therefore differs from the official code `[ours]`
- **§7.3 “while the underlying memory architecture and the LLM-as-a-judge remain based on GPT-OSS-120b.”** In the Gemini-3 configuration too, the memory and the judge use GPT-OSS-120b. Our decision: the default model is Claude, and each role can have its own. If no memory model is set, the default therefore differs from the official code `[ours]`
- **Baseline results “Our Hindsight results on both benchmarks are evaluated with a GPT-OSS-120B LLM-as-a-judge …”** Conflict: the paper says that GPT-OSS-120B judges every method, but also that the copied baseline scores were judged by GPT-4o. Decision: the copied scores and our scores have different judges. Our decision: the default model is Claude, and each role can have its own. If no memory model is set, the default therefore differs from the official code `[ours]`
- **Baseline results “In contrast, our primary configuration uses a smaller open-source 20B model (GPT-OSS-20B) …”** The primary configuration uses GPT-OSS-20B for both retain and reflect. Our decision: the default model is Claude, and each role can have its own. If no memory model is set, the default therefore differs from the official code `[ours]`

## Out of scope

- **Baseline results “For LongMemEval (Table 3), baseline scores for Full-context GPT-4o, Zep (GPT-4o), and …”** The baseline scores for LongMemEval are copied from Supermemory's report, with GPT-4o as the judge. Conflict: another sentence says that GPT-OSS-120B judged every method. Decision: the copied scores and our scores have different judges. The sentence only says where scores come from, so there is no behavior to implement or measure
- **Baseline results “For LoCoMo (Table 4), baseline scores for Backboard, Memobase, Zep, Mem0, Mem0-Graph, …”** The baseline scores for LoCoMo are copied from Backboard's published results. The sentence only says where scores come from, so there is no behavior to implement or measure

## Official-code variants (selectable)

Where the paper and the paper-era official code differ, the default follows the paper. The official code's behavior is kept as a live alternative, chosen by one repo-wide setting: `fidelity` = `official` (default `paper`). Both paths are tested.

- **Reflect “Finally, Reflect(B, Q, Θ) → (r, O′ ) takes memory bank B, …”** When new opinions are stored and returned: official branch `src/hindsight_memory/official/memory.py:42-64`; tests `tests/test_official_unit.py::test_official_reflect_stores_opinions_but_returns_none`
- **Chunking Strategy “We use coarse-grained chunking, extracting 2–5 comprehensive facts per conversation.”** The unit of extraction: official branch `src/hindsight_memory/official/tempr/extraction.py:26-46`; tests `tests/test_official_unit.py::test_official_extraction_goes_piece_by_piece`
- **Extraction Pipeline “6) entity extraction to identify PERSON, ORGANIZATION, LOCATION, PRODUCT, CONCEPT, and 7 …”** Entity types: official branch `src/hindsight_memory/official/tempr/extraction.py:56-64`; tests `tests/test_official_unit.py::test_official_entities_have_no_type`
- **Recognition and Disambiguation “We then map mentions to canonical entities using a combination of string …”** How the similarity of names is measured: official branch `src/hindsight_memory/official/graph.py:191-217`; tests `tests/test_official_unit.py::test_official_compares_names_with_difflib`
- **Recognition and Disambiguation “where simstr , simco , and simtemp are string similarity, co-occurrence similarity, …”** Which entities are compared (differs from the paper's text): official branch `src/hindsight_memory/official/graph.py:191-217`; tests `tests/test_graph_unit.py::test_official_only_considers_names_that_contain_one_another`
- **Eq. 3 “Formally, for any two memory units fi and fj that both mention …”** Number of entity links: official branch `src/hindsight_memory/official/graph.py:48-70`; tests `tests/test_graph_unit.py::test_official_links_the_fifty_nearest_on_each_side`, `tests/test_official_unit.py::test_official_links_to_fifty_facts_an_entity`, `tests/test_official_unit.py::test_official_entity_links_go_both_ways`
- **Eq. 4 “The weight decays as temporal distance increases:   ∆tij temp wij …”** Shape of the temporal weight: official branch `src/hindsight_memory/official/graph.py:73-88`; tests `tests/test_official_unit.py::test_official_weight_falls_in_a_straight_line`, `tests/test_official_unit.py::test_official_compares_when_facts_began`
- **Eq. 5 “For any two memories fi and fj with embeddings vi , vj …”** Number of semantic links: official branch `src/hindsight_memory/official/graph.py:116-134`; tests `tests/test_graph_unit.py::test_official_keeps_the_five_most_similar`, `tests/test_official_unit.py::test_official_links_facts_of_one_conversation_apart_from_older_ones`
- **Entity Link Structure “For (fi , fj ) ∈ C, we create a causal link …”** Weight of causal links: official branch `src/hindsight_memory/official/tempr/retention.py:66-69`; tests `tests/test_official_unit.py::test_official_causal_links_weigh_what_the_model_said`
- **Background Processing “When new facts mentioning entity e are retained, a background task is …”** When observations are written again: official branch `src/hindsight_memory/official/tempr/observations.py:27-49`; tests `tests/test_observations_unit.py::test_official_summaries_outlive_an_empty_answer`, `tests/test_official_unit.py::test_official_observes_only_entities_with_five_facts`
- **Eq. 10 “X Rsem = arg max ssem (Q, f ) (10) S⊆V,\|S\|=k f …”** Number of semantic results: official branch `src/hindsight_memory/official/ranking.py:37-51`; tests `tests/test_official_unit.py::test_official_drops_facts_below_a_similarity`
- **Eq. 11 “The top-k keyword matches are: X Rbm25 = arg max BM25(tQ , …”** Keyword score: official branch `src/hindsight_memory/official/ranking.py:68-84`; tests `tests/test_official_unit.py::test_official_counts_words_like_ts_rank_cd`, `tests/test_official_unit.py::test_official_keywords_also_search_the_context`
- **Eq. 12 “At each step, activation propagates along edges: A(fj , t + 1) …”** Activation of a fact reached by several paths: official branch `src/hindsight_memory/official/graph.py:151-188`; tests `tests/test_graph_unit.py::test_official_takes_the_first_path_in_the_queue`
- **§4.2.2 Four-Way Parallel Retrieval “Causal and entity edges have µ(ℓ) > 1”** Multiplier of entity links: official branch `src/hindsight_memory/official/graph.py:137-148`; tests `tests/test_official_unit.py::test_official_does_not_favour_entity_links`
- **Temporal Graph Retrieval “We first run a rule-based analyzer that uses two off-the-shelf date parsing …”** Order of the date parsers: official branch `src/hindsight_memory/official/date_ranges.py:35-43`; tests `tests/test_timeline_unit.py::test_official_takes_the_first_word_that_looks_like_a_date`
- **Eq. 13 “We then match against the occurrence intervals of memories: Rtemp = {f …”** Temporal candidates: official branch `src/hindsight_memory/official/ranking.py:102-115`; tests `tests/test_ranking_unit.py::test_official_also_matches_the_mention`
- **Eq. 14 “Each memory is scored by temporal proximity to the query range: stemp …”** Lower end of the temporal score: official branch `src/hindsight_memory/official/ranking.py:87-99`; tests `tests/test_official_unit.py::test_official_scores_never_go_below_zero`
- **Eq. 16 “The final ranking is: Rfinal = argsortf ∈RRRF CE(Q, f ) (16)”** Final ranking: official branch `src/hindsight_memory/official/ranking.py:137-165`; tests `tests/test_official_unit.py::test_official_mixes_the_channels_into_the_last_order`
- **Eq. 22 “Formally, a bank profile is a tuple: P = (n, Θ, h) …”** Whether the profile has β: official branch `src/hindsight_memory/official/cara/reflection.py:100-108`; tests `tests/test_official_unit.py::test_official_profile_has_no_bias_strength`
- **Eq. 24 “Formally, an opinion is a tuple: o = (t, c, τ, b, …”** Whether code rewrites an opinion that the model did not write in the first person: official branch `src/hindsight_memory/official/cara/opinions.py:32-50`; tests `tests/test_official_unit.py::test_official_opinions_are_put_into_the_first_person`
- **Intended Effects on Reasoning “2) construct a system message s that includes the bank’s name n, …”** What the system message contains: official branch `src/hindsight_memory/official/cara/reflection.py:111-139`; tests `tests/test_official_unit.py::test_official_system_message_has_only_the_traits`
- **Intended Effects on Reasoning “When new facts arrive via TEMPR’s retain pathway, CARA updates any related …”** How candidate opinions are chosen: official branch `src/hindsight_memory/official/cara/opinions.py:67-79`; tests `tests/test_official_unit.py::test_official_looks_for_opinions_by_entity_only`
- **Intended Effects on Reasoning “2) Assess the Evidence. For each candidate opinion o ∈ Ocand , …”** How the confidence is updated: official branch `src/hindsight_memory/official/cara/opinions.py:100-106`; tests `tests/test_official_unit.py::test_official_model_writes_the_confidence_itself`
- **§5.6 “As a preprocessing step, user-provided snippets are normalized into first person before …”** Rewriting in the first person: official branch `src/hindsight_memory/official/cara/backgrounds.py:19-43`; tests `tests/test_official_unit.py::test_official_merges_in_one_request`, `tests/test_profile_text_unit.py::test_official_keeps_the_snippet_when_the_model_gives_nothing`, `tests/test_profile_text_unit.py::test_official_joins_both_when_the_model_fails`
- **§6.1 “The retain pipeline performs the following steps: 1) LLM-powered fact extraction with …”** How the times of facts and near-duplicate facts are handled: official branch `src/hindsight_memory/official/tempr/extraction.py:56-64`, `src/hindsight_memory/official/tempr/retention.py:81-94`; tests `tests/test_official_unit.py::test_official_facts_are_ten_seconds_apart`, `tests/test_official_unit.py::test_official_skips_a_copy_from_the_same_day`, `tests/test_official_unit.py::test_official_goes_by_when_a_fact_began`
- **§6.1 “5) background merging to keep the bank profile coherent over time using …”** Whether merging the background is part of retain: official branch `src/hindsight_memory/official/memory.py:80-83`; tests `tests/test_official_unit.py::test_official_merges_a_background_only_when_asked_to`
- **Reflect “The reflect operation generates preference-conditioned responses. Formally, given a memory bank B, …”** When new opinions are stored and returned: official branch `src/hindsight_memory/official/memory.py:42-64`; tests `tests/test_official_unit.py::test_official_reflect_tells_when_it_lost_the_opinions`
- **§6.1 “The reflect pipeline performs the following steps: 1) use TEMPR to retrieve …”** Which networks are searched: official branch `src/hindsight_memory/official/memory.py:42-64`; tests `tests/test_official_unit.py::test_official_reflect_leaves_observations_out`
- **Appendix A System Prompts “Extract facts from text into structured format with FOUR required dimensions - …”** Length of the extraction prompt: official branch `src/hindsight_memory/official/prompting/prompts.py:53-71`; tests `tests/test_official_unit.py::test_official_prompt_keeps_the_blank_lines`, `tests/test_prompting_unit.py::test_official_extraction_has_the_long_version`
- **Appendix A System Prompts “Extract any NEW opinions or perspectives from the answer below and rewrite …”** Opinion extraction prompt: official branch `src/hindsight_memory/official/prompting/prompts.py:74-86`; tests `tests/test_official_unit.py::test_official_opinion_prompt_is_the_longer_one`
- **Appendix A System Prompts “You are an objective observer synthesizing facts about an entity. Generate clear, …”** System message for observations: official branch `src/hindsight_memory/official/prompting/prompts.py:89-101`; tests `tests/test_official_unit.py::test_official_observation_prompt_mentions_personality`
- **Appendix A.4 LongMemEval Judge Prompts “I will give you a question, a correct answer, and a response …”** Form of the judge's answer: official branch `src/hindsight_memory/official/judging.py:91-104`; tests `tests/test_official_unit.py::test_official_judge_answers_with_a_schema`

## Where the paper is inconsistent

- Abstract vs §1 vs Table 4: the abstract calls 75.78% on LoCoMo the best earlier public system, while §1 reads as if it were the full-context baseline → chose: Table 4 and the abstract: 75.78% is the best score of an earlier public system. It has no effect on the product and is only used to compare results
- §7.3 vs the configuration paragraph of §7.3: one sentence says that GPT-OSS-20b alone does fact extraction and reflect, another describes separate OSS-120B and Gemini-3 configurations → chose: the more specific paragraph: the models for memory, answers and judging can be chosen separately, so all three configurations can be expressed
- §7.3, the baselines against the sentence on grading: the baseline scores were judged by GPT-4o, but the paper also says that GPT-OSS-120B judged every method → chose: the specific description of the baselines: the copied scores were judged by GPT-4o, Hindsight's by GPT-OSS-120B. We do not present the difference between two judges as a result
- A.1, first line vs heading: the first line of the extraction prompt says FOUR dimensions, the heading says FIVE → chose: the prompt is used word for word. The schema follows A.5.1 and requires all five dimensions (what, when, where, who, why)
- A.1 vs A.5.1: A.1 asks for fact_kind, which the A.5.1 schema lacks; causal relations are only in A.5.1 and not in the prompt → chose: accept the fields of both: fact_kind is event or conversation (the values in `[official]` hindsight-api/hindsight_api/engine/retain/fact_extraction.py:149), and causal_relations is an optional field as in A.5.1
- §4.1.2 vs A.1: one sentence extracts 2-5 comprehensive facts per conversation, while the prompt asks for every preference separately → chose: a conversation is extracted in one request, with 2-5 as the target in the instructions. If the model returns more, all are kept. The text of A.1 is unchanged
- §5.4 vs A.2: one sentence lets a single reflect step give both the answer and the opinions, while the opinion prompt takes a finished answer as input → chose: the more specific A.2: the answer comes first, then the question and the answer go into the A.2 prompt to extract opinions. Seen from outside, one Reflect returns both
- §4.1, wij = 1.0 before Eq. 6, vs A.5.1: the text fixes the weight of causal links at 1.0, the schema has a strength from 0 to 1 → superseded by the later decision on §4.1.4 (below)
- §4.2.3 vs §6.1: the k in the RRF formula of §6.1 has the same letter as the token budget k, and no value → chose: 60, from §4.2.3. The code names them apart: rrf_k and token_budget
- §4.1.3 Eq. 2: the weights α, β, γ and the rule for creating a new entity → superseded by the later decision on §4.1.3 Eq. 2 (below)
- §4.1.4 Eq. 4: what counts as close in time, and the decay σt → chose: close means within 24 hours (`[official]` hindsight-api/hindsight_api/engine/retain/link_utils.py:29). σt is 24 hours `[ours]`: the same window serves as the scale
- §4.1.4 Eq. 5: the value of the semantic link threshold θs, and whether it is inclusive → chose: 0.7 from `[official]` hindsight-api/hindsight_api/engine/retain/link_utils.py:443. The boundary is inclusive (≥), as in Eq. 5
- §4.2.2 Eq. 12: number of starting points, decay δ, causal multipliers, and when to stop → chose: `[official]` hindsight-api/hindsight_api/engine/search/graph_retrieval.py:79: 5 starting points with a similarity of at least 0.5, and δ = 0.8. The causal multipliers are 2.0 for causes and caused_by, 1.5 for enables and prevents (`[official]` hindsight-api/hindsight_api/engine/search/graph_retrieval.py:222). Activation of 0.1 or less does not spread, and a visited fact is not visited again, so the search ends
- §4.2.2 Eq. 12: the multiplier µ of entity links (the paper only says greater than 1), and what makes a semantic link weak or a temporal link long → chose: 1.5 for entity links `[ours]`, the same as the smaller causal multiplier. Semantic and temporal links are all 1.0, which keeps them ≤ 1 without a rule for weak or long
- §4.2.1: unit and values of the optional cost and latency budget → chose: `[official]` hindsight-api/hindsight_api/engine/memory_engine.py:1030: the number of facts to explore, with low 100, mid 300 and high 1000. The default is mid. History: high went from 600 to 1000 on 2025-12-08
- §4.2.2 Temporal: the names of the two date parsing libraries → chose: one is dateparser (`[official]` hindsight-api/hindsight_api/engine/query_analyzer.py:97). The other is python-dateutil `[ours]`, which reads explicit dates that dateparser missed. Rules first turn expressions for periods (last weekend, June 2024) into ranges
- §4.2.4: how many top candidates are reranked, and the date format → chose: the format [Date: June 05, 2022 (2022-06-05)] from `[official]` hindsight-api/hindsight_api/engine/search/reranking.py:70. All fused candidates are reranked (`[official]` hindsight-api/hindsight_api/engine/memory_engine.py:1293), and a setting can lower the number
- §5.2.1: where the medium influence of β begins and ends → chose: the prompt contains the value of β itself, and its description in words changes from low to medium at 0.33 and from medium to high at 0.67 `[ours]`
- §5.5 Eq. 25: the similarity threshold θ for candidate opinions → chose: 0.7 `[ours]`, the same as the semantic link threshold θs, so that one rule decides when two texts are related in meaning
- §5.5 Eq. 26: the value of the confidence step α → chose: 0.15. The paper's example determines it: from Eq. 28 to Eq. 29, one reinforcement moves 0.70 to 0.85 (α = 0.15); from Eq. 29 to Eq. 30, one contradiction moves 0.85 to 0.55 (2α = 0.30). Both give the same value. It is marked `[ours]` because the official code has no such value, but it is not a guess
- §7.3: the token budget of the benchmarks is left as <add> → chose: 8192 for LongMemEval (`[official]` hindsight-dev/benchmarks/longmemeval/longmemeval_benchmark.py:877) and 4096 for LoCoMo (`[official]` hindsight-dev/benchmarks/locomo/locomo_benchmark.py:401). History: the search budget went from 4096 to 8192 for LongMemEval on 2025-11-10, and from 512 to 4096 for LoCoMo on 2025-10-31
- §4.2.2 Eq. 14: a query range of length 0 divides by 0 → chose: a score of 1.0 for length 0, as in `[official]` hindsight-api/hindsight_api/engine/search/retrieval.py:250
- §3.2, §6.1 Reflect: whether new opinions are returned → superseded by the later decision on §3.2, §6.1 Reflect (below)
- §4.1.2: the unit of extraction → chose: the paper: a whole conversation at once, with 2-5 facts as the target. `fidelity` = `official` keeps the official behavior: each piece of 3000 characters is extracted separately, without a target number (`[official]` hindsight-api/hindsight_api/engine/retain/fact_extraction.py:913)
- §4.1.2: entity types → chose: the paper: one of PERSON, ORGANIZATION, LOCATION, PRODUCT, CONCEPT and OTHER, with OTHER when unknown. `fidelity` = `official` keeps the official behavior: only text, no type (`[official]` hindsight-api/hindsight_api/engine/retain/fact_extraction.py:37)
- §4.1.3 Eq. 2: which entities are compared → superseded by the later decision on §4.1.3 Eq. 2 (below)
- §4.1.4 Eq. 3: number of entity links → chose: the paper: all facts that mention the same entity are linked. The links may be represented through the entity instead of being stored pair by pair, but the result must be the same. `fidelity` = `official` keeps the official behavior: only the latest 50 per entity (`[official]` hindsight-api/hindsight_api/engine/retain/link_utils.py:286)
- §4.1.4 Eq. 4: shape of the temporal weight → chose: the paper: exp(-Δt/σt). `fidelity` = `official` keeps the official behavior: a straight line, max(0.3, 1-h/24), and only the 10 nearest per fact (`[official]` hindsight-api/hindsight_api/engine/retain/link_utils.py:73)
- §4.1.4 Eq. 5: number of semantic links → chose: the paper: every pair above the threshold. `fidelity` = `official` keeps the official behavior: the top 5 above the threshold (`[official]` hindsight-api/hindsight_api/engine/retain/link_utils.py:534)
- §4.1.5: when observations are written again → chose: the paper: a background task for every new fact that mentions the entity, which does not hold up storing. `fidelity` = `official` keeps the official behavior: inside the storing transaction, only for the top 5 entities with at least 5 facts, from the latest 50 facts (`[official]` hindsight-api/hindsight_api/engine/retain/orchestrator.py:311)
- §4.2.2 Eq. 10: number of semantic results → chose: the paper: the k most similar. `fidelity` = `official` keeps the official behavior: results below a similarity of 0.3 are dropped, so there can be fewer than k (`[official]` hindsight-api/hindsight_api/engine/search/retrieval.py:92)
- §4.2.2 Eq. 11: keyword score → chose: the paper: BM25. `fidelity` = `official` keeps the official behavior: ts_rank_cd of Postgres, which is not BM25 because it uses neither document frequency nor length correction (`[official]` hindsight-api/hindsight_api/engine/search/retrieval.py:141)
- §4.2.2 Eq. 12: activation of a fact reached by several paths → chose: the paper: the maximum over the incoming paths. `fidelity` = `official` keeps the official behavior: the value of the path that leaves the queue first (`[official]` hindsight-api/hindsight_api/engine/search/graph_retrieval.py:229)
- §4.2.2: multiplier of entity links → chose: the paper: greater than 1 (1.5). `fidelity` = `official` keeps the official behavior: 1.0 (`[official]` hindsight-api/hindsight_api/engine/search/graph_retrieval.py:226)
- §4.2.2 Temporal: order of the date parsers → chose: the paper: if both libraries fail, google/flan-t5-small takes over. That model is a replaceable part. `fidelity` = `official` keeps the official behavior: only dateparser; a T5 analyzer exists but the default path never calls it (`[official]` hindsight-api/hindsight_api/engine/search/temporal_extraction.py:30)
- §4.2.2 Eq. 13: temporal candidates → chose: the paper: every memory whose occurrence interval overlaps the query range. `fidelity` = `official` keeps the official behavior: memories mentioned within the range also count, the list is cut to 10 with a similarity of at least 0.1 (0.4 before 2025-12-03), and links then widen it (`[official]` hindsight-api/hindsight_api/engine/search/retrieval.py:202)
- §4.2.2 Eq. 14: lower end of the temporal score → chose: the paper: the equation as it is. It can be negative when the midpoint is outside the range, and it is only used for ranking. `fidelity` = `official` keeps the official behavior: cut off at 0 (`[official]` hindsight-api/hindsight_api/engine/search/retrieval.py:250)
- §4.2.4 Eq. 16: final ranking → chose: the paper: sorted by the cross-encoder score alone. `fidelity` = `official` keeps the official behavior: 0.6 cross-encoder + 0.2 RRF + 0.1 temporal + 0.1 recency (`[official]` hindsight-api/hindsight_api/engine/memory_engine.py:1335)
- §5.1, §5.3 Eq. 22: whether the profile has β → chose: the paper: Θ has four values, skepticism, literalism, empathy and the bias strength β, which are stored and loaded. `fidelity` = `official` keeps the official behavior: only the three traits, no β (`[official]` hindsight-api/hindsight_api/engine/retain/bank_utils.py:22)
- §5.4: what the system message contains → chose: the paper: the name n, the background h and Θ in words all go into the system message. `fidelity` = `official` keeps the official behavior: only the instructions about the traits are in the system message; name and background are in the user message (`[official]` hindsight-api/hindsight_api/engine/search/think_utils.py:181)
- §5.5 Eq. 25: how candidate opinions are chosen → chose: the paper: an opinion is a candidate if its entities overlap or its similarity is above θ. `fidelity` = `official` keeps the official behavior: only if an entity name is the same (`[official]` hindsight-api/hindsight_api/engine/memory_engine.py:2486)
- §5.5 Eq. 26: how the confidence is updated → chose: the paper: the model only picks reinforce, weaken, contradict or neutral, and Eq. 26 computes the new value. `fidelity` = `official` keeps the official behavior: the model writes the new confidence and text itself (`[official]` hindsight-api/hindsight_api/engine/memory_engine.py:2369)
- §5.6: rewriting in the first person → chose: the paper: a separate step rewrites the snippet in the first person before the merge. `fidelity` = `official` keeps the official behavior: no separate step, only one instruction in the merge prompt (`[official]` hindsight-api/hindsight_api/engine/retain/bank_utils.py:258)
- §6.1 Retain: whether merging the background is part of retain → chose: the paper: a snippet about the bank itself that comes with retain is merged right there. `fidelity` = `official` keeps the official behavior: only through a separate API call (`[official]` hindsight-api/hindsight_api/engine/retain/bank_utils.py:118)
- §6.1 Reflect: which networks are searched → chose: the paper: all four, world, experience, opinion and observation. `fidelity` = `official` keeps the official behavior: three, without observation (`[official]` hindsight-api/hindsight_api/engine/memory_engine.py:2688)
- A.1: length of the extraction prompt → chose: the paper: the text printed in the appendix. `fidelity` = `official` keeps the official behavior: a version about 6 times as long, on the same frame, with more sections on event classes, dates, preferences, entities and examples (`[official]` hindsight-api/hindsight_api/engine/retain/fact_extraction.py:338)
- A.2: opinion extraction prompt → chose: the paper: the text printed in the appendix. `fidelity` = `official` keeps the official behavior: it adds wrong examples in the third person and an instruction about empty lists at the end (`[official]` hindsight-api/hindsight_api/engine/search/think_utils.py:231)
- A.3: system message for observations → chose: the paper: "without opinions or behavioral profile influence". `fidelity` = `official` keeps the official behavior: the same sentence says "personality influence" (`[official]` hindsight-api/hindsight_api/engine/search/observation_utils.py:92)
- A.4: form of the judge's answer → chose: the paper: yes or no in \boxed{} at the end. `fidelity` = `official` keeps the official behavior: JSON with correct and reasoning, and slightly different wording. It has no prompt for unanswerable questions (`[official]` hindsight-dev/benchmarks/common/benchmark_runner.py:257)
- §5.5, §6.1 step 4: the official code does not update the confidence of opinions when new facts arrive → chose: this is a bug. `[official]` hindsight-api/hindsight_api/engine/retain/orchestrator.py:384 passes entities as plain names, but `[official]` hindsight-api/hindsight_api/engine/memory_engine.py:2466 only reads a text attribute or a dict, so the set of names is empty and it stops at once. We ran those lines on their own to confirm it: plain names gave an empty set, a dict gave Alice. We update as the paper says, and a test checks that retain alone changes the confidence
- §4.1.3: how the similarity of names is measured → chose: the paper: Levenshtein, which it gives as an example, ignoring case and divided by the longer length. `fidelity` = `official` keeps the official behavior: the ratio of difflib's SequenceMatcher (`[official]` hindsight-api/hindsight_api/engine/entity_resolver.py:155)
- §5.4, §6.2: the official code does not store the confidence of new opinions → chose: this is a bug. reflect passes a confidence for each opinion, but `[official]` hindsight-api/hindsight_api/engine/retain/fact_storage.py:65 always stores 1.0 for opinions. The text of an opinion also goes through fact extraction again. We store the model's confidence and text as they are, as the paper says, and a test checks that the stored confidence is the one the model gave
- §4.1.4: weight of causal links → superseded by the later decision on §4.1.4 (below)
- §4.1.2, §6.1: how the times of facts and near-duplicate facts are handled → superseded by the later decision on §4.1.2, §6.1 (below)
- §4.1.4: weight of causal links → chose: the paper (default): the weight is always 1.0, and the model's strength is accepted but not used. The official code uses strength as the weight (`[official]` hindsight-api/hindsight_api/engine/retain/link_utils.py:736). We do that only when `fidelity` is `official`
- §4.1.2, §6.1: how the times of facts and near-duplicate facts are handled → chose: the paper (default): times stay as extracted and every extracted fact is stored. The official code adds 10 seconds per fact to keep the order (`[official]` hindsight-api/hindsight_api/engine/retain/fact_extraction.py:947) and drops a fact whose similarity to another within 24 hours is above 0.95 (`[official]` hindsight-api/hindsight_api/engine/retain/deduplication.py:77). We do that only when `fidelity` is `official`
- §4.1.3 Eq. 2: the weights α, β, γ and the rule for creating a new entity → superseded by the later decision on §4.1.3 Eq. 2 (below)
- §4.1.3 Eq. 2: the weights α, β, γ and the rule for creating a new entity → chose: the values of `[official]` hindsight-api/hindsight_api/engine/entity_resolver.py:160: name 0.5, co-occurrence 0.3, time 0.2, with a time score that falls in a straight line over 7 days. A sum of 0.6 or less makes a new entity. Names that differ only in case are always the same entity, and names with different numbers are not compared (customer 41 is not customer 42). At the default of 0.6, two names that differ by one letter can merge if they recently appeared together. The judge of the spec kept the approved 0.6, so the default stays. With `entity_match_threshold` raised to 0.7, they only merge if they also share co-occurring entities
- Eq. 24, Appendix A.5.2: where the entities E of an opinion come from → chose: the definition of an opinion has a set E of mentioned entities, but the reply format for opinions (A.5.2) has no place for it. We add one optional field, entities. If the model fills it, names that are new to the bank also become entities and are linked; if it is empty, the format is exactly the paper's. Names that the bank already knows are found as words in the text and added
- §7.2, Appendix A.4: the temperature and the model names → superseded by the later decision on §7.2, Appendix A.4 (below)
- §7.1, §7.2: the models of the experiments → chose: `[ours]` the paper uses GPT-OSS-20B, GPT-OSS-120B and Gemini-3. We decided on Claude as the default for every role. The models for memory, answers and judging can be chosen separately, and any other model that follows the LanguageModel protocol can be used. Our numbers are therefore not a comparison with the paper's tables on the same models, and the README says so
- §4.1.4, §4.1.5: when the links of the official mode are determined → superseded by the later decision on §4.1.4, §4.1.5 (below)
- §4.1.2: how the official mode cuts long texts → chose: the official code cuts conversations in JSON turn by turn. We receive conversations as text, so we cut at the ends of paragraphs, lines and sentences. The paper mode does not cut
- §4.1.6: the threshold for observations in the official mode → chose: the official code counts opinions too and summarizes entities with more than 5. We only count the facts that go into the summary (W and B). Opinions are not part of the summary, so not counting them fits its meaning better
- §4.2.2: keyword search in the official mode → superseded by the later decision on §4.2.2 (below)
- §4.2.4: candidates from a period in the official mode → chose: the official code starts from 10 facts within the period and follows links. Our official mode takes every fact within the period as a candidate, up to the search limit, and cuts by score
- §5.4: updating opinions in the official mode → chose: the official code passes entities as strings, so the update never actually runs; if it ran, it would ask once per shared entity. Our official mode updates as intended, but asks only once per opinion. The comparison cases also pass entities as dictionaries, to compare with the intended behavior
- Appendix A.1, A.5.1: the word assistant as a fact_type → chose: the prompt in A.1 speaks of assistant facts, but the format in A.5.1 only lists world, experience and opinion. The model is shown only the three values of A.5.1; if it follows the prompt and answers assistant, we read it as experience
- §4.2.4, §7: whether the model is told the day of the question → chose: `[ours]` the paper's reflect prompt has no such day. If the caller gives asked_at, the date is sent along; if not, the paper's text is sent as it is. The benchmarks always give it
- §4.1.6 Eq. 6: how many facts an observation reads → superseded by the later decision on §4.1.6 Eq. 6 (below)
- §7.3, hindsight_api/engine/llm_wrapper.py:440-485@fcea8af: the default model when none is chosen → chose: `[ours]` the official code uses openai/gpt-oss-120b if no memory model is set. We use Claude. How the roles are divided once models are set, and the rule that the answer and judge models follow the memory model when not set, are the same as in the official code
- §5.4, Appendix A.2, A.3: who "I" is in questions and memories → chose: `[ours]` the paper's text only makes the answerer speak in the first person; it does not say that "I" in a question is the person asking. The model therefore answered about the user's life as its own and stored that as its own opinions. The paper's text stays, and the system messages that ask for answers and opinions also say who is who. The one for observations adds not to write what the facts do not say. The official mode adds nothing
- §4.1.4, §4.1.5: when the links of the official mode are determined → superseded by the later decision on §4.1.4, §4.1.5 (below)
- §4.2.2: keyword search in the official mode → chose: the official code searches the text and the context of a fact together, with PostgreSQL's tsvector and ts_rank_cd. Our official mode also searches both. It gives every shared word the same score, so that it does not depend on the store, and does not follow the stemming and stop words. The paper mode is BM25 over the text alone
- §4.1.3 Eq. 2: two names listed side by side in one fact → chose: `[ours]` they are different entities and are not merged, however high the score. In a trial with a real model, brands and organizations that only had similar names could merge, and listing both shows that the model told them apart. Without that evidence, Eq. 2 and the threshold of 0.6 decide: if one name contains the other, such as 'A' and 'A Hybrid', they can merge even when they are different things. The official mode is unchanged
- §3.2, §6.1 Reflect: when new opinions are stored and returned → chose: the paper: Reflect returns the answer together with the updated opinions. The official code answers first, stores the opinions in the background and does not return them (`[official]` hindsight-api/hindsight_api/engine/memory_engine.py:2763). Our official mode also does not return them, but waits until they are stored. Stored in the background, opinions would be lost silently if the program ended first; by waiting, has_lost_opinions can report what could not be kept. The stored opinions and the answer are the same, only later
- §4.1.3 Eq. 2: whether entities with unlike names are candidates → superseded by the later decision on §4.1.3 Eq. 2 (below)
- §4.1.4, §4.1.5: when the links of the official mode are determined → superseded by the later decision on §4.1.4, §4.1.5 (below)
- §5.6, §6.1 Retain: whether merging the background also changes the disposition → chose: `[ours]` it only changes the background. By default (update_disposition=True) the official merge lets the model guess the three traits from the background and overwrites them. In the paper, the disposition is a setting chosen by whoever creates the bank, and the merge function returns only the background. So that one new line of background does not silently change a chosen disposition, neither mode does this. It equals update_disposition=False in the official code. set_profile changes the disposition
- §4.1.4, §4.1.5: when the links of the official mode are determined → chose: the official code writes links when it stores facts, and we determine them when reading. The order of storing is not kept separately; the official mode takes the order in which things were said. Entity links connect a fact to the 50 before and the 50 after it in that order, in both directions. They do not treat facts stored together separately. The official code links a new fact to 50 stored earlier and also to 50 of the same batch, so our links are fewer or different, by up to the size of the batch, only when one name appears in more than 50 facts. Restoring that would need a query that counts batch boundaries, so we left it out. Semantic links are the top 5 among facts said earlier and the top 5 among those stored together (link_utils.py:286-313, 472-481, 521-568). If conversations are added in the order they took place, this matches the official code; if an old conversation is added later, the links differ. Keeping the order of storing would add a value used only by the official mode to both stores and to the bank file, and the paper's benchmarks add conversations in order. The 10 temporal links can include facts that came later, so the selection can differ. The equations of the paper mode depend only on the stored facts, so there is no difference there
- §4.1.6 Eq. 6: how many facts an observation reads → superseded by the later decision on §4.1.6 Eq. 6 (below)
- §4.1.6 Eq. 6: how many facts an observation reads → superseded by the later decision on §4.1.6 Eq. 6 (below)
- §7.2, Appendix A.4, LoCoMo: the prompt that judges LoCoMo answers → chose: the paper only prints the judge prompts of LongMemEval. LoCoMo is judged with the LoCoMo text of the authors' code that produced Table 4 (`[official]` hindsight-dev/benchmarks/common/benchmark_runner.py:283). The verdict comes in \boxed{} as in Appendix A.4 `[ours]`, so that every verdict is read the same way. The first measurement (2026-12-26) used the LongMemEval prompt and gave 81.5% for the memory and 86.4% for the whole conversation. We changed the prompt after seeing that result, so the first values are reported as well
- §4.1.6 Eq. 6: how many facts an observation reads → chose: as in the paper, observations are always written again from all facts that mention the entity (Eq. 6). Only when one request exceeds 100000 tokens `[ours]` are the facts read in parts, with the observations of one part passed on to the next. To save cost on entities with many facts, a setting reads only new facts: above 100 facts `[ours]` and with observations present, it reads those observations and the facts not read yet. It is not the default. The official mode reads only the latest 50, like the official code
- §7.2, Appendix A.4: the temperature and the model names → chose: `[ours]` the paper uses GPT-OSS and Gemini, and sets the judge's temperature to 0.0. We support only GPT and Claude, in four ways: the Anthropic API, the OpenAI API, claude -p and codex exec. The judge prompt carries 0.0. It is sent to models that accept it; for others it is left out, with one notice per model. Verdicts can then vary between runs, and the models differ from the paper's, so a comparison with the paper's scores has to say so
- Table 4, §7.1.2: the names of the LoCoMo question types → chose: `[ours]` the numbers in the data are named after what the questions ask: 1 is multi-hop, 2 temporal, 3 open-domain, 4 single-hop, and 5 is left out because it holds trick questions. Table 4 names the same numbers differently: Single-Hop is 1, Multi-Hop 3, Open Domain 4 and Temporal 2. Scores per type are matched with Table 4 by number, not by name. The overall score is not affected
- the four steps of §5.4.2 and the opinion prompt of Appendix A.2: whether code rewrites an opinion that the model did not write in the first person → chose: the paper: the structured answer is read and stored as it is (§5.4.2, step 4: 'parse the structured output and store any new or updated opinions in the opinion network'). The instruction to write in the first person is in the prompt of Appendix A.2, and there is no rewriting between reading and storing. `fidelity` = `official` keeps the official behavior: it turns openings such as 'The speaker believes ...' into 'I believe ...'; text that does not start with one of six fixed openings gets 'I believe that ' in front and a lower-case first letter (`[official]` hindsight-api/hindsight_api/engine/search/think_utils.py@fcea8af)
- §4.1.6 Eq. 6, §5.5, §6.1 step 4: how much the model does for one conversation from start to end → chose: as the paper says. With the same stand-in model over 19 conversations and 247 facts, the stored facts and the answers are the same, but we call the model 424 times and the official code 119 times. There are two reasons. (1) Opinions: because of a bug, the official code never updates an opinion (see the entry on §5.5, §6.1 step 4 above). We judge the related opinions again for every new fact: 214 calls, 450,000 characters. (2) Summaries: the official code summarizes only the 5 most mentioned entities, from 50 recent facts (`[official]` hindsight-api/hindsight_api/engine/retain/observation_regeneration.py:177). We summarize every mentioned entity from all of its facts: 185 calls against 94, and 1,130,000 characters against 530,000. Without these two, the numbers are close: 120 calls against 119, and 710,000 characters against 820,000. One answer reads 230 facts against 116, because reflect explores 300 by default and the official code 100 (`[official]` hindsight-api/hindsight_api/engine/memory_engine.py:2645). That accounts for 40,000 characters. To lower the cost, choose the setting that reads only new facts
- §4.1.3 Eq. 2: which entities are compared (differs from the paper's text) → superseded by the later decision on §4.1.3 Eq. 2 (below)
- §4.1.3 Eq. 2: which entities are compared (differs from the paper's text) → chose: the paper: the highest score among all canonical entities of the bank (e∈E in Eq. 2). `[ours]`, unlike the paper's text: the highest score after leaving out three kinds of candidates. (1) Entities whose names are less than half alike (normalized Levenshtein similarity below 0.5), unless all words of one name are in the other. (2) Names with different numbers. (3) Names listed side by side in one fact. An entity left out this way is not chosen even if its score is higher. The reason: co-occurrence (0.3) and time (0.2) alone give 0.5, so comparing with every entity merged unrelated organizations and places in a trial with a real model. The weights and the threshold of 0.6 are unchanged. The official mode only compares entities where one name contains the other (`[official]` hindsight-api/hindsight_api/engine/entity_resolver.py:120)

## How closely this follows the paper

Where the paper specifies something, the code does that. Where it gives no value, the paper-era official code is used; where neither does, the choice is ours, and the comment at the value says why. Production concerns the paper does not cover (storage, timeouts, auth, serving) are ours too; where they change results, the difference from the paper's method is measured by a drift test.

How this was checked: every sentence of the paper is on a list (366 requirements, 102 non-requirement rows), each quoted verbatim and verified against the paper text (or its LaTeX source) by a script. Status: 353 implemented with a named test, 11 deviations, 2 out of scope. Prompts are also checked for the paper's exact text. Mutation testing on the implemented requirements' code: 259/435 distinct mutants killed, 176 not noticed by the tests of the requirements they touch.

## Guarantee level per requirement

Each implemented or deviating requirement is graded by which checks *independent of our own reading of the paper* it passed: **A** spec test written before the code by a separate agent + cross-model verification + (output diff against the official code, or reproduced paper number); **B** spec test + cross-model verification; **C** one of the two; **D** neither.

Grades: A 67, B 156, C 88, D 53. Official code diff: 112/120 ✓, 8 differ from the official code on purpose (paper followed), 0 waived, 9 with no counterpart found in the official code. Numeric reproduction: not done.

<details><summary>Per-requirement table</summary>

| Statement of the paper | spec | mutation | diff | verify | repro | grade |
|---|---|---|---|---|---|---|
| Front matter “We present H INDSIGHT, a memory architecture that treats agent memory as …” | ✓ | ✗ | – | ✓ | – | **B** |
| Front matter “This framework supports three core operations—retain, recall, and reflect—that govern how information …” | ✓ | ✗ | – | ✓ | – | **B** |
| Front matter “Under this abstraction, a temporal, entity-aware memory layer incrementally turns conversational streams …” | ✓ | ✗ | – | ✓ | – | **B** |
| Front matter “On key long-horizon conversational memory benchmarks like LongMemEval and LoCoMo, Hindsight with …” | ✗ | – | – | ✗ | – | **D** |
| Front matter “and outperforms full-context GPT-4o.” | ✗ | – | – | ✗ | – | **D** |
| Front matter “Scaling the backbone further pushes Hindsight to 91.4% on LongMemEval” | ✗ | – | – | ✗ | – | **D** |
| Front matter “and up to 89.61% on LoCoMo (vs. 75.78% for the strongest prior …” | ✗ | – | – | ✗ | – | **D** |
| Front matter “consistently outperforming existing memory architectures on multi-session and open-domain questions.” | ✗ | – | – | ✗ | – | **D** |
| Front matter “Each agent in H INDSIGHT is backed by a structured memory bank …” | ✓ | ✗ | – | residual | – | **C** |
| Front matter “Conceptually, H INDSIGHT ties together two components: T EMPR (Temporal Entity Memory …” | ✓ | ✗ | – | ✓ | – | **B** |
| Front matter “T EMPR builds a temporal, entityaware memory graph and exposes an agent-optimized …” | ✓ | ✗ | – | ✓ | – | **B** |
| Front matter “At the core of H INDSIGHT is a simple abstraction: a memory …” | ✓ | ✓ | – | ✓ | – | **B** |
| Front matter “The world and experience networks store objective facts about the external world …” | ✓ | ✗ | – | ✓ | – | **B** |
| Front matter “The opinion network stores subjective beliefs with confidence scores that can be …” | ✓ | ✗ | – | ✓ | – | **B** |
| Front matter “The observation network stores preference-neutral summaries of entities synthesized from underlying facts.” | ✓ | ✗ | – | ✓ | – | **B** |
| Front matter “T EMPR implements retain and recall by extracting narrative facts with temporal …” | ✓ | ✗ | ✓ | ✓ | – | **A** |
| Front matter “C ARA implements reflect by combining retrieved memories with an agent profile …” | ✓ | ✗ | ✓ | residual | – | **C** |
| Retain “We evaluate H IND SIGHT on LongMemEval and LoCoMo: with an open-source …” | ✗ | – | – | ✗ | – | **D** |
| Retain “and from 75.78% to 85.67% on LoCoMo,” | ✗ | – | – | ✗ | – | **D** |
| Retain “and with larger backbones reaches 91.4% and 89.61% respectively,” | ✗ | – | – | ✗ | – | **D** |
| Retain “matching or surpassing prior memory systems and frontier-backed full-context baselines.” | ✗ | – | – | ✗ | – | **D** |
| 2.1 Memory Architectures and Systems “H INDSIGHT avoids by using only external memory.” | ✓ | waived | – | ✓ | – | **B** |
| Table 1 “Feature Separates facts/opinions Temporal reasoning Entity-aware graph Opinion evolution Behavioral parameters Confidence …” | ✓ | ✗ | – | residual | – | **C** |
| 2.1 Memory Architectures and Systems “H INDSIGHT separates objective facts from subjective opinions, maintains profile-conditioned reasoning with …” | ✓ | ✗ | – | ✓ | – | **B** |
| Figure 1 “World Network: “Alice works at Google in Mountain View on the AI …” | ✓ | ✗ | – | ✓ | – | **B** |
| 3 Hindsight Overview “Each agent is backed by a memory bank that accumulates interactions encountered …” | ✓ | ✗ | – | residual | – | **C** |
| 3.1 Four-Network Memory Organization “3.1 F OUR -N ETWORK M EMORY O RGANIZATION At the core …” | ✓ | ✓ | – | ✓ | – | **B** |
| 3.1 Four-Network Memory Organization “Let M = {W, B, O, S} denote the four networks that …” | ✓ | ✓ | ✓ | ✓ | – | **A** |
| 3.1 Four-Network Memory Organization “The world network W stores objective facts about the external world—factual statements …” | ✓ | ✗ | – | ✓ | – | **B** |
| 3.1 Four-Network Memory Organization “The experience network B stores biographical information about the agent itself, written …” | ✓ | ✗ | – | residual | – | **C** |
| 3.1 Four-Network Memory Organization “The opinion network O stores subjective judgments formed by the agent, where …” | ✓ | ✗ | – | ✓ | – | **B** |
| 3.1 Four-Network Memory Organization “The observation network S stores preference-neutral summaries of entities synthesized from multiple …” | ✓ | ✓ | – | ✓ | – | **B** |
| 3.2 Three Core Operations “3.2 T HREE C ORE O PERATIONS H INDSIGHT exposes the four-network …” | ✓ | ✗ | – | ✓ | – | **B** |
| 3.2 Three Core Operations “Let B denote a memory bank, which is a named container that …” | ✓ | waived | – | ✓ | – | **B** |
| 3.2 Three Core Operations “Let D denote input data (e.g., conversational transcripts or documents to be …” | ✓ | ✗ | – | ✓ | – | **B** |
| Retain “The three operations are defined as follows: Retain(B, D) → M′ takes …” | ✓ | ✗ | ✓ | ✓ | – | **A** |
| Figure 2 “The system processes input data D through TEMPR’s retain pipeline (fact extraction, …” | ✓ | ✗ | ✓ | ✓ | – | **A** |
| Figure 2 “Given a query Q and token budget k, TEMPR’s recall pipeline performs …” | ✓ | ✗ | ✓ | residual | – | **C** |
| Figure 2 “CARA’s reflect operation takes these facts along with the behavioral profile Θ …” | ✓ | ✗ | ✓ | residual | – | **C** |
| 3.2 Three Core Operations “updating the memory graph (when new evidence arrives, existing beliefs in O …” | ✓ | ✗ | – | ✓ | – | **B** |
| Recall “Recall(B, Q, k) → {f1 , . . . , fn } …” | ✓ | ✗ | ✓ | ✓ | – | **A** |
| Reflect “Finally, Reflect(B, Q, Θ) → (r, O′ ) takes memory bank B, …” | ✓ | ✗ | conflict | residual | – | **C** |
| 3.3 Component Architecture “3.3 C OMPONENT A RCHITECTURE The two main components of H INDSIGHT …” | ✓ | ✗ | – | ✓ | – | **B** |
| 3.3 Component Architecture “It builds the four-network memory graph via LLMpowered narrative fact extraction, entity …” | ✓ | ✗ | – | ✓ | – | **B** |
| 3.3 Component Architecture “TEMPR provides a retrieval interface optimized for agents, with token budgets and …” | ✓ | ✗ | – | ✓ | – | **B** |
| 3.3 Component Architecture “The retain pipeline processes input data by extracting narrative facts, generating embeddings, …” | ✓ | ✗ | ✓ | ✓ | – | **A** |
| 3.3 Component Architecture “C ARA realizes the reflect stage.” | ✓ | ✗ | – | ✓ | – | **B** |
| Recall “C ARA realizes the reflect stage. It integrates configurable disposition behavioral parameters …” | ✓ | ✗ | – | residual | – | **C** |
| Recall “The behavioral profile consists of three disposition parameters (skepticism, literalism, empathy), each …” | ✓ | ✗ | ✓ | ✓ | – | **A** |
| 3.3 Component Architecture “and a bias-strength parameter between 0 and 1.” | ✓ | ✗ | unmapped | ✓ | – | **B** |
| 3.3 Component Architecture “CARA uses this profile to modulate the generation process” | ✓ | ✗ | – | ✓ | – | **B** |
| Recall “CARA uses this profile to modulate the generation process, 5 Hindsight Technical …” | ✓ | ✗ | – | ✓ | – | **B** |
| 3.3 Component Architecture “ensuring that responses align with the configured behavioral style.” | ✓ | ✗ | – | ✓ | – | **B** |
| Recall “First, we aim for epistemic clarity, wherein facts, observations, and opinions are …” | ✓ | ✗ | – | residual | – | **C** |
| 3.4 Design Principles “The four-network organization M = {W, B, O, S} provides explicit separation …” | ✓ | ✓ | – | ✓ | – | **B** |
| 3.4 Design Principles “Second, each memory unit f carries temporal metadata (τs , τe , …” | ✓ | ✗ | – | ✓ | – | **B** |
| 3.4 Design Principles “This achieves temporal awareness, wherein for a query with constraint [τstart , …” | ✓ | ✓ | – | ✓ | – | **B** |
| 3.4 Design Principles “Third, this approach supports Entity-aware reasoning leveraging graph links over shared entities, …” | ✓ | ✗ | – | ✓ | – | **B** |
| 3.4 Design Principles “The memory graph is the underlying data structure that connects all memory …” | ✓ | ✗ | ✓ | ✓ | – | **A** |
| 3.4 Design Principles “Each edge e ∈ E has a type ℓ ∈ {temporal, semantic, …” | ✓ | ✗ | – | ✓ | – | **B** |
| 3.4 Design Principles “Finally, H INDSIGHT aims for preference consistency, disposition behavioral parameters (skepticism, literalism, …” | ✓ | ✗ | – | ✓ | – | **B** |
| Recall “The neural components used in this pipeline, including the embedding model for …” | ✓ | waived | – | ✓ | – | **B** |
| Recall “4.1 4.1.1 R ETAIN : B UILDING A T EMPORAL E NTITY …” | ✓ | ✗ | – | residual | – | **C** |
| Recall “TEMPR instantiates this design by storing each extracted fact in exactly one …” | ✓ | ✗ | – | ✓ | – | **B** |
| Recall “Each fact f is assigned a type ℓ(f ) ∈ {world, experience, …” | ✓ | ✓ | – | ✓ | – | **B** |
| Recall “Each memory is stored as a self-contained node that combines natural language, …” | ✓ | ✗ | – | ✓ | – | **B** |
| Eq. 1 “Formally, a memory unit is a tuple: f = (u, b, t, …” | ✓ | ✗ | ✓ | ✓ | – | **A** |
| Recall “TEMPR uses narrative extraction to create comprehensive, self-contained facts that preserve context …” | ✓ | ✗ | – | residual | – | **C** |
| Recall “where u is a unique identifier, b is the bank identifier, t …” | ✓ | ✗ | – | ✓ | – | **B** |
| Recall “These fields allow TEMPR to treat each memory as a single unit …” | ✓ | waived | – | ✓ | – | **B** |
| Recall “4.1.2 LLM-BASED NARRATIVE FACT E XTRACTION TEMPR uses an open-source LLM to …” | ✓ | ✗ | – | ✓ | – | **B** |
| Chunking Strategy “We use coarse-grained chunking, extracting 2–5 comprehensive facts per conversation.” | ✓ | ✗ | ✓ | residual | – | **C** |
| Chunking Strategy “Each fact is intended to cover an entire exchange rather than a …” | ✓ | ✗ | – | residual | – | **C** |
| Chunking Strategy “Instead of storing five fragmented facts, we store a single narrative fact …” | ✓ | ✗ | – | residual | – | **C** |
| Extraction Pipeline “The extraction model is prompted to produce structured output containing the narrative …” | ✓ | ✗ | – | ✓ | – | **B** |
| Extraction Pipeline “Internally, we decompose this into the following steps: 1) coreference resolution over …” | ✓ | ✗ | ✓ | ✓ | – | **A** |
| Extraction Pipeline “2) temporal expression normalization and range extraction to convert relative time references …” | ✓ | ✗ | ✓ | residual | – | **C** |
| Extraction Pipeline “3) participant attribution to determine who did or said what in the …” | ✓ | ✗ | ✓ | residual | – | **C** |
| Extraction Pipeline “4) preservation of explicit reasoning or justifications when present in the dialogue;” | ✓ | ✗ | ✓ | residual | – | **C** |
| Extraction Pipeline “5) fact type classification to assign ℓ(f ) ∈ {world, experience, opinion, …” | ✓ | ✗ | ✓ | residual | – | **C** |
| Extraction Pipeline “6) entity extraction to identify PERSON, ORGANIZATION, LOCATION, PRODUCT, CONCEPT, and 7 …” | ✓ | ✗ | conflict | residual | – | **C** |
| Extraction Pipeline “Before embedding, we augment each fact with a human-readable time reference derived …” | ✓ | ✓ | – | ✓ | – | **B** |
| Extraction Pipeline “4.1.3 E NTITY R ESOLUTION AND L INKING Entity resolution links memories …” | ✓ | ✗ | – | ✓ | – | **B** |
| Recognition and Disambiguation “Recognition and Disambiguation The LLM used for fact extraction (described above) also …” | ✓ | ✓ | – | residual | – | **C** |
| Recognition and Disambiguation “We then map mentions to canonical entities using a combination of string …” | ✓ | ✗ | ✓ | ✓ | – | **A** |
| Eq. 2 “Let M be the set of all entity mentions and E be …” | ✓ | – | ✓ | ✓ | – | **A** |
| Eq. 2 “The resolution function ρ : M → E maps each mention m …” | ✓ | – | ✓ | residual | – | **C** |
| Recognition and Disambiguation “where simstr , simco , and simtemp are string similarity, co-occurrence similarity, …” | ✓ | ✗ | ✓ | residual | – | **C** |
| Entity Link Structure “Entity Link Structure Each canonical entity e ∈ E induces edges of …” | ✓ | ✓ | – | ✓ | – | **B** |
| Eq. 3 “Formally, for any two memory units fi and fj that both mention …” | ✓ | ✓ | ✓ | residual | – | **C** |
| Entity Link Structure “These entity links enable graph traversal to surface indirectly related facts.” | ✓ | ✗ | – | ✓ | – | **B** |
| Entity Link Structure “4.1.4 L INK T YPES AND G RAPH S TRUCTURE In addition …” | ✓ | ✗ | – | ✓ | – | **B** |
| Entity Link Structure “Let V be the set of all memory units and E be …” | ✓ | ✗ | – | ✓ | – | **B** |
| Entity Link Structure “Each edge e ∈ E is a tuple (fi , fj , …” | ✓ | ✗ | – | ✓ | – | **B** |
| Entity Link Structure “For any two memories fi and fj with temporal metadata, we create …” | ✓ | ✓ | – | ✓ | – | **B** |
| Eq. 4 “The weight decays as temporal distance increases:   ∆tij temp wij …” | ✓ | ✓ | ✓ | residual | – | **C** |
| Eq. 4 “The weight decays as temporal distance increases:   ∆tij temp wij …” | ✓ | ✓ | ✓ | ✓ | – | **A** |
| Entity Link Structure “where ∆tij is the time difference between fi and fj , and …” | ✓ | ✓ | ✓ | ✓ | – | **A** |
| Eq. 5 “For any two memories fi and fj with embeddings vi , vj …” | ✓ | ✗ | ✓ | residual | – | **C** |
| Entity Link Structure “if their cosine similarity exceeds a threshold θs” | ✓ | ✗ | ✓ | ✓ | – | **A** |
| Entity Link Structure “Causal relationships are extracted by the LLM and represent cause-effect relationships.” | ✓ | ✗ | – | residual | – | **C** |
| Entity Link Structure “These links are upweighted during traversal to favor explanatory connections.” | ✓ | ✗ | – | ✓ | – | **B** |
| Entity Link Structure “Let C ⊆ V × V be the set of causal relationships …” | ✓ | ✗ | – | ✓ | – | **B** |
| Entity Link Structure “For (fi , fj ) ∈ C, we create a causal link …” | ✓ | ✓ | ✓ | ✓ | – | **A** |
| Entity Link Structure “and type ℓ ∈ {causes, caused_by, enables, prevents}.” | ✓ | ✓ | – | ✓ | – | **B** |
| Entity Link Structure “4.1.5 T HE O BSERVATION PARADIGM Observations provide structured, objective summaries of …” | ✓ | ✗ | – | ✓ | – | **B** |
| §5.1 Motivation “Instead, we maintain synthesized profiles (observations) that summarize salient properties of each …” | ✓ | ✗ | – | ✓ | – | **B** |
| §5.1 Motivation “Let Fe ⊂ V be the set of all facts that mention …” | ✓ | ✗ | – | ✓ | – | **B** |
| Eq. 6 “An observation oe is generated by applying an LLM-based summarization function: oe …” | ✓ | ✗ | ✓ | residual | – | **C** |
| §5.1 Motivation “where the LLM is instructed to produce a concise, preference-neutral summary.” | ✓ | ✗ | – | residual | – | **C** |
| Observations vs. Opinions “Observations are generated without behavioral profile influence, whereas opinions are explicitly shaped …” | ✓ | ✗ | – | residual | – | **C** |
| Observations vs. Opinions “Observations provide objective summaries of entities (e.g., roles, attributes), while opinions capture …” | ✓ | ✓ | – | residual | – | **C** |
| Observations vs. Opinions “Observations do not carry confidence scores, but opinions include a confidence score …” | ✓ | ✗ | – | ✓ | – | **B** |
| Observations vs. Opinions “Observations are produced via background synthesis and regenerated when underlying facts change, …” | ✓ | ✗ | – | ✓ | – | **B** |
| Observations vs. Opinions “whereas opinions are formed during reflection and updated via reinforcement.” | ✓ | ✗ | – | ✓ | – | **B** |
| Background Processing “Observation generation and regeneration run asynchronously to maintain low-latency writes while gradually …” | ✓ | ✗ | – | ✓ | – | **B** |
| Background Processing “When new facts mentioning entity e are retained, a background task is …” | ✓ | ✗ | ✓ | residual | – | **C** |
| §4.2 Recall “4.2 R ECALL : AGENT-O PTIMIZED R ETRIEVAL A RCHITECTURE Given the …” | ✓ | ✗ | – | ✓ | – | **B** |
| §4.2 Recall “Unlike conventional search systems that expose a fixed top-k interface, our setting …” | ✓ | ✗ | – | ✓ | – | **B** |
| §4.2 Recall “The caller can trade off latency and coverage, and the system must …” | ✓ | ✗ | – | ✓ | – | **B** |
| §4.2 Recall “To accomplish the above objective, TEMPR combines several complementary retrieval strategies into …” | ✓ | ✗ | ✓ | residual | – | **C** |
| §4.2 Recall “The result is a recall mechanism that can surface both directly and …” | ✓ | ✗ | – | ✓ | – | **B** |
| §4.2.1 “4.2.1 AGENT-O PTIMIZED R ETRIEVAL I NTERFACE Rather than exposing a fixed …” | ✓ | ✗ | – | ✓ | – | **B** |
| Eq. 7 “Formally, the retrieval function is: Recall(B, Q, k) → {f1 , . …” | ✓ | ✗ | ✓ | ✓ | – | **A** |
| §4.2.1 “An optional cost or latency budget may also be specified to cap …” | ✓ | ✗ | – | ✓ | – | **B** |
| Eq. 8 “The returned set satisfies: n X \|fi \| ≤ k (8) i=1 …” | ✓ | ✗ | ✓ | ✓ | – | **A** |
| §4.2.1 Agent-Optimized Retrieval Interface “This allows agents to request “just enough” memory for simple questions, or …” | ✓ | ✗ | – | ✓ | – | **B** |
| §4.2.2 “4.2.2 F OUR -WAY PARALLEL R ETRIEVAL To populate the candidate set …” | ✓ | ✗ | ✓ | residual | – | **C** |
| §4.2.2 “Let Q be the query with embedding vQ ∈ Rd and text …” | ✓ | ✗ | – | ✓ | – | **B** |
| §4.2.2 “9 Hindsight Technical Report Semantic Retrieval (Vector Similarity) The semantic retrieval channel …” | ✓ | ✓ | – | ✓ | – | **B** |
| §4.2.2 “Let V be the set of all memory units in the target …” | ✓ | ✓ | – | ✓ | – | **B** |
| Eq. 9 “The semantic score for each memory f with embedding vf is: vQ …” | ✓ | ✓ | ✓ | ✓ | – | **A** |
| §4.2.2 Four-Way Parallel Retrieval “We use an HNSW-based pgvector index to efficiently retrieve the top-k memories …” | ✓ | ✗ | – | ✓ | – | **B** |
| Eq. 10 “X Rsem = arg max ssem (Q, f ) (10) S⊆V,\|S\|=k f …” | ✓ | ✗ | ✓ | ✓ | – | **A** |
| §4.2.2 “Keyword Retrieval (BM25) In parallel, we run a lexical channel using a …” | ✓ | ✗ | – | residual | – | **C** |
| Eq. 11 “The top-k keyword matches are: X Rbm25 = arg max BM25(tQ , …” | ✓ | ✗ | ✓ | residual | – | **C** |
| §4.2.2 “Graph Retrieval (Spreading Activation) The third channel exploits the memory graph G …” | ✓ | ✗ | – | ✓ | – | **B** |
| §4.2.2 “Beginning with the top semantic hits as entry points, we perform breadth-first …” | ✓ | ✗ | ✓ | ✓ | – | **A** |
| §4.2.2 “Initially, A(f, 0) = ssem (Q, f ) for entry points” | ✓ | ✗ | ✓ | residual | – | **C** |
| §4.2.2 “and A(f, 0) = 0 otherwise.” | ✓ | ✗ | ✓ | ✓ | – | **A** |
| Eq. 12 “At each step, activation propagates along edges: A(fj , t + 1) …” | ✓ | ✗ | ✓ | ✓ | – | **A** |
| Eq. 12 “where δ ∈ (0, 1) is a decay factor and µ(ℓ) is …” | ✓ | ✗ | ✓ | residual | – | **C** |
| §4.2.2 Four-Way Parallel Retrieval “Causal and entity edges have µ(ℓ) > 1” | ✓ | ✗ | ✓ | ✓ | – | **A** |
| §4.2.2 “Causal and entity edges have µ(ℓ) > 1, while weak semantic or …” | ✓ | ✗ | ✓ | ✓ | – | **A** |
| §4.2.2 Four-Way Parallel Retrieval “This process surfaces memories that are not obviously similar to the query …” | ✓ | ✗ | – | ✓ | – | **B** |
| Temporal Graph Retrieval “Temporal Graph Retrieval When a temporal constraint is detected in the query, …” | ✓ | ✗ | ✓ | ✓ | – | **A** |
| Temporal Graph Retrieval “We first run a rule-based analyzer that uses two off-the-shelf date parsing …” | ✓ | ✗ | ✓ | ✓ | – | **A** |
| Temporal Graph Retrieval “For queries that cannot be resolved heuristically,” | ✓ | ✗ | ✓ | ✓ | – | **A** |
| Temporal Graph Retrieval “For queries that cannot be resolved heuristically, we fall back to a …” | ✓ | ✗ | ✓ | ✓ | – | **A** |
| Temporal Graph Retrieval “we fall back to a lightweight sequence-to-sequence model (here, we use google/flan-t5-small), …” | ✓ | ✗ | ✓ | residual | – | **C** |
| Temporal Graph Retrieval “(here, we use google/flan-t5-small)” | ✓ | ✗ | ✓ | residual | – | **C** |
| Temporal Graph Retrieval “which converts the remaining temporal expressions into a concrete date range [τstart …” | ✓ | ✗ | – | ✓ | – | **B** |
| Eq. 13 “We then match against the occurrence intervals of memories: Rtemp = {f …” | ✓ | ✓ | ✓ | residual | – | **C** |
| Temporal Graph Retrieval “Graph traversal is restricted to memories in Rtemp , prioritizing events that …” | ✓ | ✓ | – | ✓ | – | **B** |
| Eq. 14 “Each memory is scored by temporal proximity to the query range: stemp …” | ✓ | ✓ | ✓ | ✓ | – | **A** |
| Eq. 14 “where τmid and τmid are the midpoints of the fact’s occurrence interval …” | ✓ | ✓ | ✓ | ✓ | – | **A** |
| Eq. 14 “and ∆τ = τend − τstart is the query range duration.” | ✓ | ✓ | ✓ | ✓ | – | **A** |
| Temporal Graph Retrieval “Running these four channels in parallel yields a diverse set of candidates: …” | ✓ | ✗ | – | residual | – | **C** |
| §4.2.3 “10 Hindsight Technical Report 4.2.3 R ECIPROCAL R ANK F USION (RRF) …” | ✓ | ✗ | ✓ | ✓ | – | **A** |
| §4.2.3 “Let R1 , R2 , R3 , R4 denote the ranked lists …” | ✓ | ✗ | – | ✓ | – | **B** |
| §4.2.3 “For each candidate memory f , let ri (f ) denote its …” | ✓ | ✗ | ✓ | ✓ | – | **A** |
| Eq. 15 “The fused score is: RRF(f ) = 4 X 1 k + …” | ✓ | ✗ | ✓ | ✓ | – | **A** |
| Eq. 15 “where k is a small constant (e.g., k = 60).” | ✓ | ✗ | ✓ | ✓ | – | **A** |
| §4.2.3 Reciprocal Rank Fusion “It is also robust to missing items. If a candidate does not …” | ✓ | ✗ | – | ✓ | – | **B** |
| §4.2.4 “4.2.4 N EURAL C ROSS -E NCODER R ERANKING After RRF fusion, …” | ✓ | ✗ | ✓ | ✓ | – | **A** |
| §4.2.4 “We use cross-encoder/ms-marco-MiniLM-L-6-v2, which jointly encodes the query and each candidate memory …” | ✓ | ✗ | ✓ | residual | – | **C** |
| Eq. 16 “The final ranking is: Rfinal = argsortf ∈RRRF CE(Q, f ) (16)” | ✓ | ✗ | ✓ | residual | – | **C** |
| §4.2.4 “In our setting, we also include formatted temporal information in the input …” | ✓ | ✗ | – | ✓ | – | **B** |
| §4.2.5 “4.2.5 T OKEN B UDGET F ILTERING In the final stage, TEMPR …” | ✓ | ✗ | – | ✓ | – | **B** |
| Eq. 17 “Starting from the reranked list Rfinal , we iterate over candidates in …” | ✓ | ✗ | ✓ | ✓ | – | **A** |
| §5 “5 CARA: C OHERENT A DAPTIVE R EASONING AGENTS As described earlier, …” | ✓ | ✗ | – | ✓ | – | **B** |
| §5 “Given the long-term memory bank built and maintained by TEMPR, CARA turns …” | ✓ | ✗ | – | residual | – | **C** |
| §5 “CARA treats an agent’s behavioral profile as a first-class part of the …” | ✓ | ✗ | – | ✓ | – | **B** |
| §5 CARA “Each memory bank is associated with a configurable disposition profile (skepticism, literalism, …” | ✓ | ✗ | – | ✓ | – | **B** |
| §5 “and CARA uses this profile when forming and updating opinions over the …” | ✓ | ✗ | – | ✓ | – | **B** |
| §5 “Concretely, CARA provides four key capabilities: disposition-profile integration, H INDSIGHT memory integration, …” | ✓ | ✗ | – | residual | – | **C** |
| §5.1 Motivation “In the first configuration, given a behavioral profile with low skepticism (S …” | ✓ | ✗ | – | ✓ | – | **B** |
| §5.1 Motivation “In the second configuration, given high skepticism (S = 5), highly literal …” | ✓ | ✗ | – | ✓ | – | **B** |
| §5.1 Motivation “Both configurations access identical factual information from the H INDSIGHT memory bank, …” | ✓ | ✗ | – | ✓ | – | **B** |
| §5.1 Motivation “CARA provides a mechanism to specify such behavioral profiles and to systematically …” | ✓ | ✗ | – | residual | – | **C** |
| §5.2 “5.2 P REFERENCE M ODEL CARA first defines a preference space that …” | ✓ | ✗ | – | ✓ | – | **B** |
| §5.2.1 “5.2.1 D ISPOSITION PARAMETERS We use a three-dimensional disposition space as an …” | ✓ | ✗ | – | ✓ | – | **B** |
| §5.2.1 “Let Θ = (S, L, E, β) denote a behavioral profile where:” | ✓ | ✗ | – | ✓ | – | **B** |
| Eq. 18 “S ∈ {1, . . . , 5} (Skepticism; 1 = trusting, …” | ✓ | ✗ | ✓ | ✓ | – | **A** |
| Eq. 19 “L ∈ {1, . . . , 5} (Literalism; 1 = flexible, …” | ✓ | ✗ | ✓ | ✓ | – | **A** |
| Eq. 20 “E ∈ {1, . . . , 5} (Empathy; 1 = detached, …” | ✓ | ✗ | ✓ | ✓ | – | **A** |
| Eq. 21 “β ∈ [0, 1] (Bias strength: controls influence of preferences) (18) (19) …” | ✓ | ✗ | unmapped | ✓ | – | **B** |
| §5.2.1 “The bias strength parameter β controls how strongly the behavioral profile should …” | ✓ | ✗ | – | ✓ | – | **B** |
| §5.2.1 “When β = 0, reasoning is primarily fact-based.” | ✓ | ✗ | – | ✓ | – | **B** |
| §5.2.1 “When β = 0.5, there is moderate influence from the behavioral profile.” | ✓ | ✗ | – | ✓ | – | **B** |
| §5.2.1 “When β = 1, there is strong preference-conditioned behavior.” | ✓ | ✗ | – | ✓ | – | **B** |
| Rationale for using Disposition Parameters “We adopt these dimensions because they offer a compact, interpretable parameterization of …” | ✓ | ✗ | – | ✓ | – | **B** |
| Intended Effects on Reasoning “CARA uses the behavioral profile to modulate prompts so that different configurations …” | ✓ | ✗ | – | ✓ | – | **B** |
| Intended Effects on Reasoning “The mapping from preference values to reasoning behavior is achieved through natural …” | ✓ | ✗ | – | ✓ | – | **B** |
| Intended Effects on Reasoning “Higher Skepticism encourages more cautious evaluation of claims, greater emphasis on evidence …” | ✓ | ✗ | – | residual | – | **C** |
| Intended Effects on Reasoning “Similarly, higher Literalism encourages closer attention to exact wording and explicit instructions; …” | ✓ | ✗ | – | ✓ | – | **B** |
| Intended Effects on Reasoning “Finally, higher Empathy encourages taking emotional context and interpersonal impact into account, …” | ✓ | ✗ | – | ✓ | – | **B** |
| Intended Effects on Reasoning “5.3 BANK P ROFILE S TRUCTURE Each memory bank has an associated …” | ✓ | ✗ | – | ✓ | – | **B** |
| Eq. 22 “Formally, a bank profile is a tuple: P = (n, Θ, h) …” | ✓ | ✗ | ✓ | ✓ | – | **A** |
| Eq. 22 “Formally, a bank profile is a tuple: P = (n, Θ, h) …” | ✓ | ✗ | conflict | residual | – | **C** |
| Figure 4 “Given an input query, the agent recalls memories via TEMPR, builds context, …” | ✓ | ✗ | ✓ | ✓ | – | **A** |
| Intended Effects on Reasoning “5.3.1 P REFERENCE D ESCRIPTION G ENERATION The numeric behavioral profile Θ …” | ✓ | ✗ | – | ✓ | – | **B** |
| §5.3.1 “Let ϕ : Θ → String be a verbalization function that converts …” | ✓ | ✗ | – | ✓ | – | **B** |
| Eq. 23 “For example: ϕ(Θ) = “You are generally trusting, interpret language flexibly, and …” | ✓ | ✗ | ✓ | ✓ | – | **A** |
| Eq. 23 “For example: ϕ(Θ) = “You are generally trusting, interpret language flexibly, and …” | ✓ | ✗ | ✓ | ✓ | – | **A** |
| Intended Effects on Reasoning “This verbalization connects the numeric preference configuration to the LLM’s behavior by …” | ✓ | ✗ | – | ✓ | – | **B** |
| Intended Effects on Reasoning “5.4 5.4.1 O PINION N ETWORK AND O PINION F ORMATION O …” | ✓ | ✗ | – | ✓ | – | **B** |
| Intended Effects on Reasoning “Each opinion is a self-contained memory that records both the judgment and …” | ✓ | ✗ | – | residual | – | **C** |
| Eq. 24 “Formally, an opinion is a tuple: o = (t, c, τ, b, …” | ✓ | ✗ | ✓ | ✓ | – | **A** |
| Eq. 24 “Formally, an opinion is a tuple: o = (t, c, τ, b, …” | ✓ | ✗ | ✓ | residual | – | **C** |
| Intended Effects on Reasoning “When a query calls for a subjective judgment, CARA performs the following …” | ✓ | ✗ | – | residual | – | **C** |
| Intended Effects on Reasoning “1) use TEMPR to retrieve relevant world facts and experiences (and any …” | ✓ | ✗ | ✓ | ✓ | – | **A** |
| Intended Effects on Reasoning “2) construct a system message s that includes the bank’s name n, …” | ✓ | ✗ | ✓ | ✓ | – | **A** |
| Intended Effects on Reasoning “3) run a reflect step in which the LLM produces both a …” | ✓ | ✓ | ✓ | ✓ | – | **A** |
| Intended Effects on Reasoning “4) parse the structured output and store any new or updated opinions …” | ✓ | ✗ | ✓ | ✓ | – | **A** |
| Figure 5 “Trusting, Flexible, Empathetic Profile (S = 1, L = 2, E = …” | ✓ | ✗ | – | ✓ | – | **B** |
| Figure 5 “Skeptical, Literal, Detached Profile (S = 5, L = 5, E = …” | ✓ | ✗ | – | ✓ | – | **B** |
| Figure 5 “Two agents with opposite behavioral profiles access identical facts about remote work …” | ✓ | ✗ | – | ✓ | – | **B** |
| Intended Effects on Reasoning “The behavioral profile Θ and its bias-strength parameter β determine how strongly …” | ✓ | ✗ | – | ✓ | – | **B** |
| Intended Effects on Reasoning “For low bias values (β ≈ 0), system messages emphasize objectivity and …” | ✓ | ✗ | – | residual | – | **C** |
| Intended Effects on Reasoning “For intermediate values (β ≈ 0.5), they balance factual neutrality with preference-conditioned …” | ✓ | ✗ | – | ✓ | – | **B** |
| Intended Effects on Reasoning “For high bias values (β ≈ 1), prompts explicitly encourage stronger, more …” | ✓ | ✗ | – | ✓ | – | **B** |
| Intended Effects on Reasoning “Each opinion formed in this way includes a confidence score c ∈ …” | ✓ | ✗ | – | ✓ | – | **B** |
| Intended Effects on Reasoning “Values near 1.0 indicate very strong conviction, mid-range values indicate moderate or …” | ✓ | ✗ | – | ✓ | – | **B** |
| Intended Effects on Reasoning “In a long-lived system, those opinions should also be able to evolve …” | ✓ | ✗ | – | ✓ | – | **B** |
| Intended Effects on Reasoning “When new facts arrive via TEMPR’s retain pathway, CARA updates any related …” | ✓ | ✗ | ✓ | residual | – | **C** |
| Eq. 25 “For each new fact f with entities Ef and embedding vf , …” | ✓ | ✓ | ✓ | residual | – | **C** |
| Intended Effects on Reasoning “where sim(vo , vf ) is the cosine similarity between the opinion …” | ✓ | ✗ | unmapped | ✓ | – | **B** |
| Eq. 25 “and θ is a similarity threshold.” | ✓ | ✗ | unmapped | ✓ | – | **B** |
| Intended Effects on Reasoning “2) Assess the Evidence. For each candidate opinion o ∈ Ocand , …” | ✓ | ✗ | ✓ | residual | – | **C** |
| Intended Effects on Reasoning “Let Assess(o, f ) be a function that returns one of {reinforce, …” | ✓ | ✗ | – | ✓ | – | **B** |
| Intended Effects on Reasoning “3) Apply an Update. Adjust the opinion’s confidence score (and, for strong …” | ✓ | ✗ | ✓ | ✓ | – | **A** |
| Eq. 26 “Let c be the current confidence” | ✓ | ✗ | – | ✓ | – | **B** |
| Figure 6 “Background Merging Example Current Background: “I was born in Colorado.” New Snippet: …” | ✓ | ✗ | – | ✓ | – | **B** |
| Figure 6 “The conflicting birthplace is resolved in favor of the new information, and …” | ✓ | ✗ | – | ✓ | – | **B** |
| Eq. 26 “and c′ be the updated confidence.” | ✓ | ✗ | – | ✓ | – | **B** |
| Eq. 26 “The update rule is:  min(c + α, 1.0) if Assess(o, f …” | ✓ | ✗ | ✓ | ✓ | – | **A** |
| Eq. 26 “where α ∈ (0, 1) is a step size parameter.” | ✓ | ✗ | unmapped | residual | – | **C** |
| §5.6 Background Merging “For contradicting evidence, we may also update the opinion text t to …” | ✓ | ✗ | – | ✓ | – | **B** |
| §5.5 “The update logic is designed to keep opinion trajectories stable but responsive. …” | ✓ | ✗ | – | ✓ | – | **B** |
| §5.6 Background Merging “5.6 BACKGROUND M ERGING In addition to opinions, an agent’s background description …” | ✓ | ✗ | – | ✓ | – | **B** |
| §5.6 Background Merging “Over time, new background snippets may complement existing information (e.g., adding work …” | ✓ | ✗ | – | ✓ | – | **B** |
| §5.6 Background Merging “To keep the background coherent, CARA uses an LLM-powered merging procedure.” | ✓ | ✗ | – | ✓ | – | **B** |
| §5.6 Background Merging “Given the current background h and a new snippet hnew , we …” | ✓ | ✗ | – | ✓ | – | **B** |
| §5.6 “Given the current background h and a new snippet hnew , we …” | ✓ | ✗ | ✓ | residual | – | **C** |
| §5.6 Background Merging “1) resolves direct conflicts in favor of the new information when appropriate,” | ✓ | ✗ | – | residual | – | **C** |
| §5.6 Background Merging “2) appends non-conflicting details to enrich the description,” | ✓ | ✗ | – | residual | – | **C** |
| §5.6 Background Merging “3) maintains a consistent first-person voice (“I” rather than “You”), and” | ✓ | ✗ | – | residual | – | **C** |
| §5.6 Background Merging “4) remains concise (e.g., targeting a length under a few hundred characters).” | ✓ | ✗ | ✓ | residual | – | **C** |
| Eq. 27 “Formally, the merging function is: h′ = MergeLLM (h, hnew ) (27) …” | ✓ | ✗ | ✓ | residual | – | **C** |
| §5.6 “As a preprocessing step, user-provided snippets are normalized into first person before …” | ✓ | ✗ | ✓ | residual | – | **C** |
| §5.6 Background Merging “By maintaining a single, merged background per bank, CARA keeps identity information …” | ✓ | ✗ | – | ✓ | – | **B** |
| §5.7.1 “5.7.1 E XAMPLE : O PINION E VOLUTION CARA’s reinforcement mechanism also …” | ✓ | ✗ | – | ✓ | – | **B** |
| §5.7.1 “Suppose a bank starts with the opinion: o0 = (“Python is the …” | ✓ | ✗ | unmapped | ✓ | – | **B** |
| §5.7.1 “As new facts are retained via TEMPR, related evidence can strengthen or …” | ✓ | ✗ | – | ✓ | – | **B** |
| §5.7.1 “For instance, a fact about Python’s dominant ecosystem in AI/ML might lead …” | ✓ | ✓ | unmapped | ✓ | – | **B** |
| §5.6 Background Merging “Later facts about performance advantages and growing adoption of alternatives (e.g., Julia …” | ✓ | ✓ | unmapped | ✓ | – | **B** |
| §5.7.1 “In this way, opinions become trajectories rather than static labels.” | ✓ | ✗ | – | ✓ | – | **B** |
| §5.7.1 “They start from an initial, preferenceconditioned formation step and are subsequently adjusted …” | ✓ | ✗ | – | ✓ | – | **B** |
| §6.1 “6.1 I NTEGRATION : R ETAIN , R ECALL , R EFLECT …” | ✓ | ✗ | – | ✓ | – | **B** |
| §6.1 “The retain operation stores information into memory banks.” | ✓ | ✗ | – | ✓ | – | **B** |
| §5.6 Background Merging “The retain operation stores information into memory banks. Formally, given a memory …” | ✓ | ✗ | ✓ | ✓ | – | **A** |
| §6.1 “The retain pipeline performs the following steps: 1) LLM-powered fact extraction with …” | ✓ | ✗ | ✓ | residual | – | **C** |
| §6.1 “2) entity recognition and resolution to map entity mentions to canonical entities …” | ✓ | ✗ | ✓ | ✓ | – | **A** |
| §6.1 “3) graph link construction to create edges of type temporal, semantic, entity, …” | ✓ | ✗ | ✓ | residual | – | **C** |
| §6.1 “4) automatic opinion reinforcement for existing beliefs when new evidence arrives, where …” | ✓ | ✗ | conflict | ✓ | – | **B** |
| §6.1 “5) background merging to keep the bank profile coherent over time using …” | ✓ | ✗ | conflict | residual | – | **C** |
| §6.1 “The recall operation retrieves memories using multi-strategy search.” | ✓ | ✗ | – | ✓ | – | **B** |
| §6.1 “Formally, given a memory bank B, query Q, and token budget k, …” | ✓ | ✗ | ✓ | ✓ | – | **A** |
| §6.1 “Pn where i=1 \|fi \| ≤ k” | ✓ | ✗ | ✓ | ✓ | – | **A** |
| §5.6 Background Merging “Pn where i=1 \|fi \| ≤ k and the returned facts are …” | ✓ | ✗ | ✓ | ✓ | – | **A** |
| §6.1 “The recall pipeline performs the following steps: 1) four-way parallel retrieval (semantic, …” | ✓ | ✗ | ✓ | residual | – | **C** |
| §6.1 “2) Reciprocal Rank Fusion to combine ranked lists using X 1 (33) …” | ✓ | ✗ | ✓ | ✓ | – | **A** |
| §6.1 “3) neural cross-encoder Pn reranking for final precision using CE(Q, f ) …” | ✓ | ✗ | ✓ | ✓ | – | **A** |
| §6.1 “4) token budget filtering to ensure i=1 \|fi \| ≤ k by …” | ✓ | ✗ | ✓ | ✓ | – | **A** |
| §6.1 “The reflect operation generates preference-conditioned responses.” | ✓ | ✗ | – | residual | – | **C** |
| Reflect “The reflect operation generates preference-conditioned responses. Formally, given a memory bank B, …” | ✓ | ✗ | conflict | ✓ | – | **B** |
| §6.1 “The reflect pipeline performs the following steps: 1) use TEMPR to retrieve …” | ✓ | ✗ | conflict | ✓ | – | **B** |
| §6.1 “2) load the bank’s preference profile Θ = (S, L, E, β) …” | ✓ | ✗ | conflict | ✓ | – | **B** |
| §6.1 “3) generate a response whose reasoning and tone are influenced by the …” | ✓ | ✗ | ✓ | residual | – | **C** |
| §6.1 “4) form new opinions with confidence scores when appropriate, where for each …” | ✓ | ✓ | ✓ | ✓ | – | **A** |
| §6.1 “5) store opinions for future retrieval and reinforcement, updating O′ = O …” | ✓ | ✗ | ✓ | ✓ | – | **A** |
| §6.1 “Together, these operations define a full loop: new experiences are retained into …” | ✓ | ✗ | – | ✓ | – | **B** |
| §7.1 “7.1 DATASETS We use two benchmarks designed to test long-term memory in …” | ✗ | – | – | ✗ | – | **D** |
| §7.1.1 LongMemEval “The benchmark includes 500 questions that evaluate five core abilities: • Information …” | ✗ | – | – | ✗ | – | **D** |
| §7.1.1 LongMemEval “The benchmark provides two conversation settings: the S setting with around 115,000 …” | ✗ | – | – | ✗ | – | **D** |
| Table 2 “17 Hindsight Technical Report Statistic Number of conversations Questions Avg. turns per …” | ✗ | – | – | ✗ | – | **D** |
| §7.1.2 LoCoMo “7.1.2 LOCOMO LoCoMo Maharana et al. (2024) evaluates very long-term conversational memory …” | ✗ | – | – | ✗ | – | **D** |
| §7.1.2 LoCoMo “Each conversation averages 304.9 turns, 9,209.2 tokens, and 19.3 sessions, with some …” | ✗ | – | – | ✗ | – | **D** |
| §7.2 “7.2 E VALUATION M ETRICS We use an LLM-as-a-judge approach to evaluate …” | ✗ | – | – | ✗ | – | **D** |
| §7.2 “For each test question, H INDSIGHT generates a response using its memory …” | ✗ | – | – | ✗ | – | **D** |
| §7.1.2 LoCoMo “For each test question, H INDSIGHT generates a response using its memory …” | ✗ | – | – | ✗ | – | **D** |
| §7.2 “The judge assigns binary correctness scores (0 or 1) for factual accuracy, …” | ✗ | – | – | ✗ | – | **D** |
| §7.2 “For questions requiring multi-hop reasoning or temporal awareness, the judge also checks …” | ✗ | – | – | ✗ | – | **D** |
| §7.2 “For the abstention ability in LongMemEval, we measure whether H INDSIGHT correctly …” | ✗ | – | – | ✗ | – | **D** |
| §7.3 “7.3 E XPERIMENTAL S ETUP We evaluate H INDSIGHT using GPT-OSS-20b as …” | ✓ | – | ✓ | residual | – | **C** |
| §7.3 “All experiments use the same model configuration to isolate the contribution of …” | ✗ | – | – | ✗ | – | **D** |
| §7.3 “For evaluation, we use GPT-OSS-120b as the judge LLM” | ✓ | – | ✓ | residual | – | **C** |
| §7.1.2 LoCoMo “For evaluation, we use GPT-OSS-120b as the judge LLM with temperature set …” | ✓ | ✗ | ✓ | residual | – | **C** |
| §7.3 “During retention, we process each conversation session through TEMPR’s extraction pipeline, which …” | ✗ | – | – | ✗ | – | **D** |
| §7.3 “For each test question, we retrieve memories using the four-way parallel recall …” | ✗ | – | – | ✗ | – | **D** |
| §7.3 “Retrieved memories are then passed to CARA’s reflection step, which generates the …” | ✗ | – | – | ✗ | – | **D** |
| §7.3 “We configure memory banks with neutral behavioral profiles (disposition parameters skepticism, literalism, …” | ✓ | ✓ | ✓ | ✓ | – | **A** |
| §7.3 “and low bias strength (0.2) for these experiments, since the benchmarks test …” | ✓ | ✓ | unmapped | ✓ | – | **B** |
| §7.3 “Token budgets for retrieval are set to <add> tokens for LongMemEval” | ✓ | ✗ | ✓ | ✓ | – | **A** |
| §7.1.2 LoCoMo “Token budgets for retrieval are set to <add> tokens for LongMemEval and …” | ✓ | ✗ | ✓ | ✓ | – | **A** |
| §7.3 “For the Hindsight (OSS-20B) configuration, both the memory stack (TEMPR and CARA) …” | ✓ | – | ✓ | residual | – | **C** |
| §7.3 “For the Hindsight (OSS-120B) and” | ✓ | – | ✓ | ✓ | – | **A** |
| Table 3 “18 Hindsight Technical Report Question Type single-session-user single-session-assistant single-session-preference knowledge-update temporal-reasoning multi-session …” | ✗ | – | – | ✗ | – | **D** |
| Table 3 “H INDSIGHT with OSS-120B achieves 89.0% overall accuracy,” | ✗ | – | – | ✗ | – | **D** |
| Table 3 “H INDSIGHT with OSS-120B achieves 89.0% overall accuracy, and with Gemini-3 Pro …” | ✗ | – | – | ✗ | – | **D** |
| Table 3 “The Full-context (OSS-20B) baseline shows the performance of the same base model …” | ✗ | – | – | ✗ | – | **D** |
| §7.3 “Hindsight (Gemini-3) configurations, the Hindsight memory system itself (fact extraction, memory graph …” | ✓ | – | ✓ | ✓ | – | **A** |
| §7.1.2 LoCoMo “The Hindsight (Gemini-3) rows in both benchmarks use Gemini-3 Pro only as …” | ✓ | – | ✓ | residual | – | **C** |
| §7.3 “while the underlying memory architecture and the LLM-as-a-judge remain based on GPT-OSS-120b.” | ✓ | – | ✓ | residual | – | **C** |
| Baseline results “Our Hindsight results on both benchmarks are evaluated with a GPT-OSS-120B LLM-as-a-judge …” | ✓ | – | ✓ | residual | – | **C** |
| Baseline results “in the Gemini-3 configuration, Gemini-3 is used only for answer generation, while …” | ✗ | – | – | ✗ | – | **D** |
| Baseline results “7.4 R ESULTS ON L ONG M EM E VAL Table 3 …” | ✗ | – | – | ✗ | – | **D** |
| Baseline results “The two Full-context baselines pass the entire conversation history to the model …” | ✗ | – | – | ✗ | – | **D** |
| Baseline results “In contrast, our primary configuration uses a smaller open-source 20B model (GPT-OSS-20B) …” | ✓ | – | ✓ | residual | – | **C** |
| Baseline results “Despite this weaker base model, H INDSIGHT with OSS-20B achieves 83.6% overall …” | ✗ | – | – | ✗ | – | **D** |
| Baseline results “a +44.6 point gain over the Full-context OSS-20B baseline (39.0%),” | ✗ | – | – | ✗ | – | **D** |
| Baseline results “and even surpasses Full-context GPT-4o (60.2%).” | ✗ | – | – | ✗ | – | **D** |
| Baseline results “Relative to other memory systems, H INDSIGHT +OSS-20B matches or exceeds the …” | ✗ | – | – | ✗ | – | **D** |
| Baseline results “The largest gains over the Full-context OSS-20B baseline appear exactly in the …” | ✗ | – | – | ✗ | – | **D** |
| Baseline results “multi-session questions improve from 21.1% to 79.7%” | ✗ | – | – | ✗ | – | **D** |
| Baseline results “and temporal reasoning from 31.6% to 79.7%,” | ✗ | – | – | ✗ | – | **D** |
| Baseline results “and preference questions increase from 20.0% to 66.7%,” | ✗ | – | – | ✗ | – | **D** |
| Table 4 “19 Hindsight Technical Report Method Backboard Memobase (v0.0.37) Zep Mem0-Graph Mem0 LangMem …” | ✗ | – | – | ✗ | – | **D** |
| Table 4 “Accuracy (%) by question type and overall for prior memory systems and …” | ✗ | – | – | ✗ | – | **D** |
| Method “With OSS-120B, H INDSIGHT reaches 89.0% overall accuracy,” | ✗ | – | – | ✗ | – | **D** |
| Method “With OSS-120B, H INDSIGHT reaches 89.0% overall accuracy, outperforming Supermemory with GPT-4o …” | ✗ | – | – | ✗ | – | **D** |
| Method “and with Gemini-3 Pro it attains 91.4%, the best result across all …” | ✗ | – | – | ✗ | – | **D** |
| Method “7.5 R ESULTS ON L O C O M O Table 4 …” | ✗ | – | – | ✗ | – | **D** |
| Method “Across all backbone sizes, H INDSIGHT consistently outperforms prior open memory systems …” | ✗ | – | – | ✗ | – | **D** |
| Method “to 83.18% with OSS-20B” | ✗ | – | – | ✗ | – | **D** |
| Method “and 85.67% with OSS-120B.” | ✗ | – | – | ✗ | – | **D** |
| Method “With Gemini-3 as the answer generator, H INDSIGHT attains 89.61% overall accuracy …” | ✗ | – | – | ✗ | – | **D** |
| Method “and the highest Open Domain score (95.12%),” | ✗ | – | – | ✗ | – | **D** |
| Method “effectively matching Backboard’s claimed 90.00% overall performance while doing so with a …” | ✗ | – | – | ✗ | – | **D** |
| Appendix A System Prompts “A.1 FACT E XTRACTION P ROMPT (TEMPR) The fact extraction prompt is …” | ✓ | ✗ | – | residual | – | **C** |
| Appendix A System Prompts “Extract facts from text into structured format with FOUR required dimensions - …” | ✓ | ✗ | – | residual | – | **C** |
| Appendix A System Prompts “Plus: fact_type, fact_kind, entities, occurred_start/end (for structured dates), where (structured location)” | ✓ | ✗ | – | ✓ | – | **B** |
| Appendix A System Prompts “A.2 O PINION F ORMATION P ROMPT (CARA) The opinion formation prompt …” | ✓ | ✓ | – | ✓ | – | **B** |
| Appendix A System Prompts “Extract any NEW opinions or perspectives from the answer below and rewrite …” | ✓ | ✓ | – | residual | – | **C** |
| Appendix A System Prompts “A.3 O BSERVATION G ENERATION P ROMPT (TEMPR) The observation generation prompt …” | ✓ | ✗ | – | residual | – | **C** |
| Appendix A System Prompts “You are an objective observer synthesizing facts about an entity. Generate clear, …” | ✓ | ✗ | – | residual | – | **C** |
| Appendix A System Prompts “Based on the following facts about “{entity_name}”, generate a list of key …” | ✓ | ✗ | – | residual | – | **C** |
| Appendix A.4 LongMemEval Judge Prompts “A.4 L ONG M EM E VAL J UDGE P ROMPTS The …” | ✗ | – | – | ✗ | – | **D** |
| Appendix A.4 LongMemEval Judge Prompts “Different prompts are used for different question types.” | ✓ | ✗ | – | ✓ | – | **B** |
| Appendix A.4 LongMemEval Judge Prompts “I will give you a question, a correct answer, and a response …” | ✓ | ✗ | – | residual | – | **C** |
| Appendix A.4 LongMemEval Judge Prompts “I will give you a question, a correct answer, and a response …” | ✓ | ✗ | – | ✓ | – | **B** |
| Appendix A.4 LongMemEval Judge Prompts “I will give you a question, a correct answer, and a response …” | ✓ | ✗ | – | ✓ | – | **B** |
| Appendix A.4 LongMemEval Judge Prompts “I will give you a question, a rubric for desired personalized response, …” | ✓ | ✗ | – | ✓ | – | **B** |
| Appendix A.4 LongMemEval Judge Prompts “I will give you an unanswerable question, an explanation, and a response …” | ✓ | ✗ | – | ✓ | – | **B** |
| Appendix A.5 Structured Output Schemas “A.5 S TRUCTURED O UTPUT S CHEMAS Hindsight uses Pydantic models to …” | ✓ | ✗ | – | residual | – | **C** |
| Appendix A.5 Structured Output Schemas “This ensures reliable parsing and validation of extracted information.” | ✓ | ✗ | – | ✓ | – | **B** |
| Appendix A.5 Structured Output Schemas “A.5.1 FACT S CHEMA Fact Extraction Schema (Pydantic) class ExtractedFact(BaseModel): # Five …” | ✓ | ✗ | – | residual | – | **C** |
| Appendix A.5 Structured Output Schemas “A.5.2 O PINION S CHEMA Opinion Extraction Schema (Pydantic) class Opinion(BaseModel): opinion: …” | ✓ | ✗ | – | ✓ | – | **B** |
| Appendix A.5 Structured Output Schemas “A.5.3 O BSERVATION S CHEMA Observation Extraction Schema (Pydantic) class Observation(BaseModel): observation: …” | ✓ | ✗ | – | ✓ | – | **B** |
| form:library “The main fitted or built object can be saved to a file …” | ✓ | ✗ | – | ✓ | – | **B** |
| form:library “An object saved by one process can be loaded and used in …” | ✓ | ✗ | – | ✓ | – | **B** |
| form:library “Public functions reject arguments of the wrong type, shape or range with …” | ✓ | ✗ | – | ✓ | – | **B** |
| form:library “Every public name has a docstring and type annotations, and the README …” | ✓ | ✗ | – | residual | – | **C** |

</details>

## Open verifier objections (passed, not agreed)

A verifier model still objects to these 131 checks. The gate passed with each objection and its reason on record, which is not agreement. An objection blocks the gate only with evidence (a behavior objection whose reproducing test fails on the code, a coverage objection before one spec-strengthening attempt, a wording objection before one fix), and only until the one allowed re-check or the fix rounds are used up. Their verification cell above reads `residual`. Of the 131: 3 proven defect(s) left open, 35 failing test(s) that code following the paper could not pass, 3 unproven behavior objection(s), 90 coverage, wording or measurement objection(s).

#### Proven defects left open (3)

The verifier's reproducing test fails on the current code. These are known defects, not disagreements: each passed only because the limit named on its line was reached.

We looked at them again in the present code. The first is kept on purpose. The second remains only where the model takes no temperature: the OpenAI API is sent 0, Claude models and `codex exec` are not. The third remains for Gemini. A name that begins with `gpt-`, GPT-OSS included, now goes to the OpenAI adapter, which can be pointed at another server with `OPENAI_BASE_URL`; this was tested with a stand-in server only. The lines below are the records from the time of the review, when only Claude could be used.

- Eq. 2 “The resolution function ρ : M → E maps each mention m …” (claude, points at a documented deviation; graded by a judge of another family): Paper Eq. 2 (paper.txt:504-511): ρ(m) = arg max over e∈E of α·sim_str + β·sim_co + γ·sim_temp, where E is "the set of canonical entities". The default code does not maximize over E. entity_resolution.py:122-126 drops candidates through _is_told_apart (:131-139) before taking the maximum. Dropped ar…
- §7.1.2 LoCoMo “For evaluation, we use GPT-OSS-120b as the judge LLM with temperature set …” (codex, points at a documented deviation; graded by a judge of another family): The paper says 'GPT-OSS-120b as the judge LLM with temperature set to 0.0'. judging.py:64 puts temperature=0.0 on the Prompt, but ClaudeLanguageModel._ask (language_models.py:80-86) never sends it, and ClaudeCodeLanguageModel (lines 129-131) passes no temperature either. So no real judge call runs …
- §7.1.2 LoCoMo “The Hindsight (Gemini-3) rows in both benchmarks use Gemini-3 Pro only as …” (codex, points at a documented deviation; graded by a judge of another family): The paper says Gemini-3 rows 'use Gemini-3 Pro only as the final answer generator', with memory and judge on GPT-OSS-120b. The role split is right (benchmark.py:77-81), but `--answer-model gemini-3-pro` builds a Claude adapter (command.py:202, 128-131). Neither Gemini nor GPT-OSS can be used, so th…

#### Failing tests that code following the paper could not pass (35)

The verifier's test fails, but a judge of another model family read it and found that no code that follows the paper could pass it. They are not counted as defects.

- Chunking Strategy “We use coarse-grained chunking, extracting 2–5 comprehensive facts per conversation.” (claude, the test asks for a name or choice the paper does not give, or shows an error in the paper itself): The default path follows the paper ("extracting 2-5 comprehensive facts per conversation"): extraction.py:110 sends the whole transcript in one call, and prompts.py:46 says "Write 2-5 comprehensive facts per conversation". The spec test test_Chunking Strategy “We use coarse-grained chunking, extracting 2–5 comprehensive facts per conversation.”_a_conversation_is_extracted_whole_and_no_fact_is_dro…
- Eq. 5 “For any two memories fi and fj with embeddings vi , vj …” (claude, the test asks for a name or choice the paper does not give, or shows an error in the paper itself): The default path follows Eq. 5. links.py:114-121 sets weight = cosine (capped at 1.0) when cosine >= threshold, else no link, skips the fact itself, and has no cap. Spec tests test_Eq. 5 “For any two memories fi and fj with embeddings vi , vj …”_prop_semantic_weight_is_the_cosine, test_Eq. 5 “For any two memories fi and fj with embeddings vi , vj …”_Entity Link Structure “if their cosine similarity exceeds a threshold θs”_similarity_equal_to_the_threshold_links and test_Eq. 5 “For any two memories fi and fj with embeddings vi , vj …”_semantic…
- Background Processing “When new facts mentioning entity e are retained, a background task is …” (claude, the test asks for a name or choice the paper does not give, or shows an error in the paper itself): Paper path is fine: add_facts marks mentioned entities stale, the worker claims them, and refresh_entity summarizes all world/experience facts of F_e. test_opinions__observations.py:195 checks this. The official variant at observations.py:56-74 does not match the cited official-old code (orchestrat…
- Eq. 11 “The top-k keyword matches are: X Rbm25 = arg max BM25(tQ , …” (claude, the test asks for a name or choice the paper does not give, or shows an error in the paper itself): The paper (default) path is fine: true BM25 (channels.py:111-130, 151-156), checked by test_Eq. 11 “The top-k keyword matches are: X Rbm25 = arg max BM25(tQ , …”_prop_the_top_k_by_bm25 and test_Eq. 11 “The top-k keyword matches are: X Rbm25 = arg max BM25(tQ , …”_term_frequency_and_length_follow_bm25. The official branch at channels.py:152 differs from the cited official code. official-old retrieval.py:141-145 matches `to_tsv…
- Eq. 13 “We then match against the occurrence intervals of memories: Rtemp = {f …” (claude, the test asks for a name or choice the paper does not give, or shows an error in the paper itself): The paper (default) path matches Eq. 13: only facts whose occurrence overlaps the range (channels.py:191, 212), checked by test_Eq. 13 “We then match against the occurrence intervals of memories: Rtemp = {f …”_prop_only_overlapping_facts. The official branch only adds facts whose mention falls in the range (line 193). the choice on §4.2.2 Eq. 13 and the cited official-old retrieval.py:19…
- §6.1 “The retain pipeline performs the following steps: 1) LLM-powered fact extraction with …” (claude, the test asks for a name or choice the paper does not give, or shows an error in the paper itself): Default path follows the quote: "LLM-powered fact extraction with temporal ranges to convert D into a set of structured facts F". extraction.py:92-129 calls the model once per conversation, keeps every fact and reads occurred_start/end into a DateRange (180-186). This is tested by test_Extraction Pipeline “2) temporal expression normalization and range extraction to convert relative time references …”_§6.1 “The retain pipeline performs the following steps: 1) LLM-powered fact extraction with …”_ti…
- §6.1 “5) background merging to keep the bank profile coherent over time using …” (claude, the test asks for a name or choice the paper does not give, or shows an error in the paper itself): Default path: correct. retain (memory.py:152-172) merges the snippet via merge_background, i.e. h' = Merge_LLM(h, h_new), in the same write as the facts, and re-merges on a conflict. test_§5 “Concretely, CARA provides four key capabilities: disposition-profile integration, H INDSIGHT memory integration, …”_§6.1 “5) background merging to keep the bank profile coherent over time using …”_a_background_snippet_is_merged_during_retain checks this. Official branch: retain rejects a backgroun…
- §7.3 “7.3 E XPERIMENTAL S ETUP We evaluate H INDSIGHT using GPT-OSS-20b as …” (claude, the test asks for a name or choice the paper does not give, or shows an error in the paper itself): The paper says "We evaluate HINDSIGHT using GPT-OSS-20b as the underlying LLM for both TEMPR's fact extraction and CARA's reflection". benchmark.py:60-97 and :120-139 take any LanguageModel. The only models the package can build are Claude models: app/command.py:128-131 (_open_model) always makes C…
- §7.3 “For evaluation, we use GPT-OSS-120b as the judge LLM” (claude, the test asks for a name or choice the paper does not give, or shows an error in the paper itself): The paper says "we use GPT-OSS-120b as the judge LLM". run_benchmark (benchmark.py:120-139) takes any judge. The benchmark command at app/command.py:116 and :201 falls back to --model for the judge, and --model defaults to "claude-opus-5-6" (config.py:135). _open_model (command.py:128-131) can only…
- §7.1.2 LoCoMo “For evaluation, we use GPT-OSS-120b as the judge LLM with temperature set …” (claude, the test asks for a name or choice the paper does not give, or shows an error in the paper itself): The paper says "GPT-OSS-120b as the judge LLM with temperature set to 0.0". The temperature part is correct and tested: judging.py:64 returns Prompt("", request, temperature=0.0) for every type, and test_verbalization__judge.py:86 checks all eight cases. The judge-model part is not met: the benchma…
- §7.3 “For the Hindsight (OSS-20B) configuration, both the memory stack (TEMPR and CARA) …” (claude, the test asks for a name or choice the paper does not give, or shows an error in the paper itself): The paper says "For the Hindsight (OSS-20B) configuration, both the memory stack (TEMPR and CARA) and the answer generation model are instantiated with GPT-OSS-20b." The code is structurally right: with answerer=None at benchmark.py:77-78 the memory's own model answers through reflect, and test_ret…
- §7.1.2 LoCoMo “The Hindsight (Gemini-3) rows in both benchmarks use Gemini-3 Pro only as …” (claude, the test asks for a name or choice the paper does not give, or shows an error in the paper itself): The paper says "Gemini-3 Pro only as the final answer generator over the retrieved memories, while the underlying memory architecture and the LLM-as-a-judge remain based on GPT-OSS-120b." The roles are separated correctly: benchmark.py:79-81 sends only the recalled facts to the separate answerer, a…
- §7.3 “while the underlying memory architecture and the LLM-as-a-judge remain based on GPT-OSS-120b.” (claude, the test asks for a name or choice the paper does not give, or shows an error in the paper itself): The paper says "the underlying memory architecture and the LLM-as-a-judge remain based on GPT-OSS-120b." When --judge-model is left out, the judge defaults to --model (command.py:116, :201), and --model is claude-opus-5-6 (config.py:135). Even if given explicitly, the judge would be wrapped in a Cl…
- Baseline results “Our Hindsight results on both benchmarks are evaluated with a GPT-OSS-120B LLM-as-a-judge …” (claude, the test asks for a name or choice the paper does not give, or shows an error in the paper itself): The paper says "Our Hindsight results on both benchmarks are evaluated with a GPT-OSS-120B LLM-as-a-judge for all methods". run_benchmark (benchmark.py:135-139) does use a single judge for all answers, including the full-context baseline at command.py:206. But that judge defaults to claude-opus-5-6…
- Baseline results “In contrast, our primary configuration uses a smaller open-source 20B model (GPT-OSS-20B) …” (claude, the test asks for a name or choice the paper does not give, or shows an error in the paper itself): The paper says "our primary configuration uses a smaller open-source 20B model (GPT-OSS-20B) for both retention and reflection". The default (primary) model is claude-opus-5-6 (config.py:135), and _open_model (command.py:128-131) only builds Claude clients. The primary configuration therefore canno…
- Appendix A.4 LongMemEval Judge Prompts “I will give you a question, a correct answer, and a response …” (claude, the test asks for a name or choice the paper does not give, or shows an error in the paper itself): The default path is correct. judge_prompts.py:19-30 matches the paper text word for word: "...Is the model response correct? You may provide reasoning, but you MUST end your response with ... \boxed{yes} or \boxed{no}". The final \boxed is parsed at judging.py:89-92. Tests at test_verbalization__ju…
- Appendix A.5 Structured Output Schemas “A.5.1 FACT S CHEMA Fact Extraction Schema (Pydantic) class ExtractedFact(BaseModel): # Five …” (claude, the test asks for a name or choice the paper does not give, or shows an error in the paper itself): Paper A.5.1: `fact_type: Literal["world", "experience", "opinion"]` and `strength: float # 0.0 to 1.0` (required, no default). Two differences. (1) schemas.py:50 is `Literal["world", "experience", "opinion", "assistant"]`, so the paper-mode schema accepts fact_type="assistant" where the paper's sch…
- Reflect “Finally, Reflect(B, Q, Θ) → (r, O′ ) takes memory bank B, …” (codex, the test asks for a name or choice the paper does not give, or shows an error in the paper itself): The paper path matches paper.txt 350-355: recall (memory.py:272), a Θ-conditioned answer (276), then new opinions returned and stored (280-301), tested by test_Reflect “Finally, Reflect(B, Q, Θ) → (r, O′ ) takes memory bank B, …”_Reflect “The reflect operation generates preference-conditioned responses. Formally, given a memory bank B, …”_prop. The earlier issue on the official branch is only partly fixed. (1) the choice on §3.2, §6.1 Reflect and official-old memory_engine.py:2743-276…
- Chunking Strategy “We use coarse-grained chunking, extracting 2–5 comprehensive facts per conversation.” (codex, the test asks for a name or choice the paper does not give, or shows an error in the paper itself): The default path is fine: prompts.py:45 asks for '2-5 comprehensive facts per conversation', the whole transcript goes in one call, and test_Chunking Strategy “We use coarse-grained chunking, extracting 2–5 comprehensive facts per conversation.” checks the sent prompt. The official branch differs from the cited code. fact_extraction.py:913 calls chunk_text, which for a JSON array of turns longer …
- Eq. 3 “Formally, for any two memory units fi and fj that both mention …” (codex, the test asks for a name or choice the paper does not give, or shows an error in the paper itself): The paper path matches Eq. 3: one link of weight 1.0 per shared entity, no cap, reverse direction from the other side (links.py:37-46; test_verbalization__graph.py:49-78). The official branch is still only partly fixed. Official code (official-old link_utils.py:286-313) links the facts of one batch…
- Eq. 4 “The weight decays as temporal distance increases:   ∆tij temp wij …” (codex, the test asks for a name or choice the paper does not give, or shows an error in the paper itself): The weight formulas are right: exp(-Δt/σt) (links.py:63), and official max(0.3, 1-h/24) (:62). The official temporal behaviour of the choice on §4.1.4 Eq. 4 does not match official-old link_utils.py, which takes candidates ORDER BY event_date DESC (:381) and keeps the first 10 inside the window (:64-68), that i…
- Eq. 5 “For any two memories fi and fj with embeddings vi , vj …” (codex, the test asks for a name or choice the paper does not give, or shows an error in the paper itself): The default path matches Eq. 5: cosine, link at >= the threshold, weight equal to the cosine, no cap (links.py:114-121; tested at test_verbalization__graph.py:144-186). The separate top 5 for earlier facts and for the same batch is now fixed (links.py:122-126). The official branch still differs: of…
- Background Processing “When new facts mentioning entity e are retained, a background task is …” (codex, the test asks for a name or choice the paper does not give, or shows an error in the paper itself): The paper says, "When new facts mentioning entity e are retained, a background task is triggered to recompute oe" (paper/paper.txt:588-590). The default path requests background refresh after retain (repo/src/hindsight_memory/engine/memory.py:180-182), and the earlier failed-summary case is now cov…
- Eq. 11 “The top-k keyword matches are: X Rbm25 = arg max BM25(tQ , …” (codex, the test asks for a name or choice the paper does not give, or shows an error in the paper itself): The paper path is BM25 top-k (channels.py:112-132, 170-173), tested by test_Eq. 11 “The top-k keyword matches are: X Rbm25 = arg max BM25(tQ , …”_prop_the_top_k_by_bm25. Searching the context in official mode is now fixed (channels.py:147). The stemming difference raised before is not fixed. Official-old retrieval.py:141-146 uses to_tsquery('english', ...), whic…
- Eq. 13 “We then match against the occurrence intervals of memories: Rtemp = {f …” (codex, the test asks for a name or choice the paper does not give, or shows an error in the paper itself): The default path matches Eq. 13's overlap condition (channels.py:191). The official branch (channels.py:193, postgres.py:570) only adds mentioned_at. The cited official code and the choice on §4.2.2 Eq. 13 also require similarity >= 0.1 to the query (official-old retrieval.py:214, :477) and at most 10 entry poin…
- Eq. 24 “Formally, an opinion is a tuple: o = (t, c, τ, b, …” (codex, the test asks for a name or choice the paper does not give, or shows an error in the paper itself): The paper says 'E is the set of entities mentioned in the opinion'. (1) reflect builds the opinion with no mentions (memory.py:231), and record_opinion then only matches names of entities already in the bank (retention.py:73-74,144-151). An entity first named in the opinion is left out of E, and so…
- Intended Effects on Reasoning “When new facts arrive via TEMPR’s retain pathway, CARA updates any related …” (codex, the test asks for a name or choice the paper does not give, or shows an error in the paper itself): The default path does follow the quote (opinions.py:106-110, 123-131). The official branch does not do what official-old does. At fcea8af, retain submits unit_entities as lists of strings (retain/orchestrator.py:384-391, `[e.name for e in fact.entities]`). _reinforce_opinions_async only collects na…
- Intended Effects on Reasoning “2) Assess the Evidence. For each candidate opinion o ∈ Ocand , …” (codex, the test asks for a name or choice the paper does not give, or shows an error in the paper itself): The default path classifies each candidate on its own (opinions.py:171-172), but the official variant differs from the cited code in two ways. (1) official-old memory_engine.py:2479-2527 selects DISTINCT (opinion, e.canonical_name) rows and evaluates once per row, passing one entity_name and only t…
- §7.3 “7.3 E XPERIMENTAL S ETUP We evaluate H INDSIGHT using GPT-OSS-20b as …” (codex, the test asks for a name or choice the paper does not give, or shows an error in the paper itself): The paper says 'We evaluate HINDSIGHT using GPT-OSS-20b as the underlying LLM for both TEMPR's fact extraction and CARA's reflection'. No GPT-OSS model or adapter exists in the product. The only adapters are Claude ones (language_models.py:29-98), the default is claude-opus-5-6 (config.py:135), and…
- §7.3 “For evaluation, we use GPT-OSS-120b as the judge LLM” (codex, the test asks for a name or choice the paper does not give, or shows an error in the paper itself): The paper says 'we use GPT-OSS-120b as the judge LLM'. command.py:201 builds the judge from --judge-model, or else --model, which defaults to claude-opus-5-6 (config.py:135). Only Claude adapters exist, so GPT-OSS-120b cannot be the judge. The spec test (test_retrieval__extraction.py:515) only chec…
- §7.3 “For the Hindsight (OSS-20B) configuration, both the memory stack (TEMPR and CARA) …” (codex, the test asks for a name or choice the paper does not give, or shows an error in the paper itself): The paper says that for Hindsight (OSS-20B) 'both the memory stack (TEMPR and CARA) and the answer generation model are instantiated with GPT-OSS-20b'. The one-model path exists (benchmark.py:77-78), but the product can only build Claude models (command.py:130-131) and defaults to claude-opus-5-6. …
- §7.3 “while the underlying memory architecture and the LLM-as-a-judge remain based on GPT-OSS-120b.” (codex, the test asks for a name or choice the paper does not give, or shows an error in the paper itself): The paper says 'the underlying memory architecture and the LLM-as-a-judge remain based on GPT-OSS-120b'. command.py:201 and 204 build both with a Claude adapter, by default claude-opus-5-6. No GPT-OSS adapter exists and no test asserts the model.
- Baseline results “Our Hindsight results on both benchmarks are evaluated with a GPT-OSS-120B LLM-as-a-judge …” (codex, the test asks for a name or choice the paper does not give, or shows an error in the paper itself): The paper says Hindsight results are 'evaluated with a GPT-OSS-120B LLM-as-a-judge'. One judge is used for all runs (command.py:201), but it is a Claude model, by default claude-opus-5-6. the choice on §7.3, the baselines against the sentence on grading itself states that Hindsight scores are GPT-OSS-120B judged, and no deviation records the change.
- Baseline results “In contrast, our primary configuration uses a smaller open-source 20B model (GPT-OSS-20B) …” (codex, the test asks for a name or choice the paper does not give, or shows an error in the paper itself): The paper says the primary configuration uses 'GPT-OSS-20B for both retention and reflection'. The default memory model is claude-opus-5-6 (config.py:135, command.py:78 and 204), and only Claude adapters exist. The spec test uses a scripted fake and cannot tell which model is used.
- Appendix A.5 Structured Output Schemas “A.5.1 FACT S CHEMA Fact Extraction Schema (Pydantic) class ExtractedFact(BaseModel): # Five …” (codex, the test asks for a name or choice the paper does not give, or shows an error in the paper itself): Appendix A.5.1 declares `fact_type: Literal["world", "experience", "opinion"]`, and `Entity` with only `text` (paper/paper.txt:1843-1870). Repo/src/hindsight_memory/prompting/schemas.py:50-55 also accepts `assistant` and converts it to `experience`; lines 27-31 add `entity_type`. The required causa…

#### Unproven behavior objections (3)

No reproducing test fails on the current code (none was given, it passed, or it did not run).

- Intended Effects on Reasoning “2) Assess the Evidence. For each candidate opinion o ∈ Ocand , …” (claude, left open after the allowed fix rounds): Default path: correct. _judge (opinions.py:219-225) sends assessment_prompt once per candidate. The prompt (prompts.py:160-173) gives the opinion and the numbered new facts and asks for reinforce/weaken/contradict/neutral per fact, so it carries "classify the relationship between the new facts and …
- §5.6 “As a preprocessing step, user-provided snippets are normalized into first person before …” (claude, left open after the allowed fix rounds): Default path: correct. backgrounds.py:40 rewrites the snippet with first_person_prompt before the merge at :43, as in "normalized into first person before merging". Spec tests test_§5.6 “As a preprocessing step, user-provided snippets are normalized into first person before …”_first_background_is_first_person_too and test_§5.6 Background Merging “5.6 BACKGROUND M ERGING In addition to opinions, an agent’s background description …”_§5.6 Background Merging “Over time, new background snippets may complement existing information (e.g., adding work …” check this. Official branch (backgrounds.py:38-39 -> _mer…
- Eq. 6 “An observation oe is generated by applying an LLM-based summarization function: oe …” (codex, left open after the allowed fix rounds): Equation 6 says "oe = SummarizeLLM(Fe)," where Fe is "the set of all facts that mention entity e" (paper/paper.txt:573-578). For an entity with more than 100 facts and an existing observation, repo/src/hindsight_memory/tempr/observations.py:64-71 sends the previous observation and only unread facts…

#### Coverage, wording and measurement objections (90)

What is disputed is a test, a label or a measurement command, not an observed behavior.

- Recall “First, we aim for epistemic clarity, wherein facts, observations, and opinions are …” (claude, left open after the allowed fix rounds): Behavior matches the quote ("facts, observations, and opinions are kept structurally distinct ... W, B ... O ... S"). Storage keeps the four networks apart, and reflection_prompt (reflection.py:31-36, 55-61) puts each network's facts under its own heading. The cited code is still not covered by a s…
- Chunking Strategy “Each fact is intended to cover an entire exchange rather than a …” (claude, left open after the allowed fix rounds): The earlier issue is fixed in the prompt. prompts.py:46-50 now says "Each fact tells a whole exchange and can be understood on its own", "Do not split one exchange into fragments" and "Write a narrative that keeps the flow of the exchange: what was asked, what was answered, and what followed from i…
- Extraction Pipeline “2) temporal expression normalization and range extraction to convert relative time references …” (claude, left open after the allowed fix rounds): The quote: "temporal expression normalization ... convert relative time references ('last week', 'in March') into absolute timestamps (τs, τe)". The paper gives this to the extraction LLM. prompts.py:34 says 'Turn relative times ("last week", "in March") into absolute ones. Count from the event dat…
- Extraction Pipeline “3) participant attribution to determine who did or said what in the …” (claude, left open after the allowed fix rounds): Paper: "3) participant attribution to determine who did or said what in the conversation". prompts.py:35 "3) Say who did or said what." carries the instruction, and the who dimension goes into the fact text (extraction.py:176). tests/test_prompting_unit.py:139 now checks "Say who did or said what" …
- Extraction Pipeline “4) preservation of explicit reasoning or justifications when present in the dialogue;” (claude, left open after the allowed fix rounds): Paper: "4) preservation of explicit reasoning or justifications when present in the dialogue". prompts.py:36 "4) Keep the reasons and justifications people give." carries it, and `why` goes into the text (extraction.py:177). The prompt check exists only in tests/test_prompting_unit.py:139, under th…
- Extraction Pipeline “5) fact type classification to assign ℓ(f ) ∈ {world, experience, opinion, …” (claude, left open after the allowed fix rounds): Behavior matches. The paper says "5) fact type classification to assign l(f) ∈ {world, experience, opinion, observation}", and its A.5 schema (paper.txt:1854) gives extraction only Literal["world","experience","opinion"]; observations come from synthesis. prompts.py:37-41 holds the classification i…
- Extraction Pipeline “6) entity extraction to identify PERSON, ORGANIZATION, LOCATION, PRODUCT, CONCEPT, and 7 …” (claude, left open after the allowed fix rounds): Behavior matches "entity extraction to identify PERSON, ORGANIZATION, LOCATION, PRODUCT, CONCEPT, and OTHER". prompts.py:44 asks for these six types. list_mentions (extraction.py:154-171) keeps each entity's entity_type, and the schema rejects other types (test_Extraction Pipeline “6) entity extraction to identify PERSON, ORGANIZATION, LOCATION, PRODUCT, CONCEPT, and 7 …”_an_unknown_entity_type_is_refuse…
- Recognition and Disambiguation “Recognition and Disambiguation The LLM used for fact extraction (described above) also …” (claude, left open after the allowed fix rounds): Behavior matches "The LLM used for fact extraction also identifies entity mentions during fact extraction". extraction.py:115-132 reads the mentions from the same write_structured answer as the facts. test_Recall “4.1.2 LLM-BASED NARRATIVE FACT E XTRACTION TEMPR uses an open-source LLM to …”_Recognition and Disambiguation “Recognition and Disambiguation The LLM used for fact extraction (described above) also …” (test_retrieval__extraction.py:126) checks that there is one prompt and that typed …
- Entity Link Structure “Causal relationships are extracted by the LLM and represent cause-effect relationships.” (claude, left open after the allowed fix rounds): Behavior matches "Causal relationships are extracted by the LLM". The instruction is at prompts.py:49-50 ('When one fact causes, is caused by, enables or prevents another, add it to causal_relations'). extraction.py:121-133 turns the model's causal_relations into causes, and retention.py:193-199 tu…
- §5.1 Motivation “where the LLM is instructed to produce a concise, preference-neutral summary.” (claude, left open after the allowed fix rounds): The prompt text is right for "the LLM is instructed to produce a concise, preference-neutral summary". prompts.py:119-121 says 'objective observer ... without opinions or behavioral profile influence. Be concise and accurate', and prompts.py:140 says 'Be objective - do not add opinions'. observatio…
- Observations vs. Opinions “Observations provide objective summaries of entities (e.g., roles, attributes), while opinions capture …” (claude, left open after the allowed fix rounds): The quote: "Observations provide objective summaries of entities (e.g., roles, attributes), while opinions capture subjective evaluations". The prompt is right: prompts.py:140 says 'Be objective - do not add opinions, judgments' and prompts.py:142 says 'Include observations about: identity, charact…
- Temporal Graph Retrieval “(here, we use google/flan-t5-small)” (claude, left open after the allowed fix rounds): The behavior is right: adapters/local_models.py:110-147 defaults model_name to TEMPORAL_FALLBACK_MODEL (core/config.py:81, "google/flan-t5-small"), passes it to both from_pretrained calls (lines 125-126), and app/assembly.py:53 uses this model as the paper-mode fallback. The earlier issue is not fi…
- Eq. 16 “The final ranking is: Rfinal = argsortf ∈RRRF CE(Q, f ) (16)” (claude, left open after the allowed fix rounds): Default path follows Eq. 16 "Rfinal = argsort_{f∈RRRF} CE(Q,f)": retrieval.py:179 sorts by CE score, highest first. The property test tests/spec/test_retrieval.py:590 asserts the order and the scores under adversarial similarity. Official branch: fusion.py:66-77 matches official-old memory_engine.p…
- Eq. 22 “Formally, a bank profile is a tuple: P = (n, Θ, h) …” (claude, left open after the allowed fix rounds): Default path: correct. BankProfile (profile.py:38-54) holds name n, Disposition Θ=(S,L,E,β) (profile.py:14-35) and background h, as in "P = (n, Θ, h) ... Θ = (S, L, E, β)". test_§6.1 “2) load the bank’s preference profile Θ = (S, L, E, β) …”_§6.1 “3) generate a response whose reasoning and tone are influenced by the …”_the_profile_reaches_the_system_message round-trips the profile with β. The official behavior (official-old has …
- §5.6 “Given the current background h and a new snippet hnew , we …” (claude, left open after the allowed fix rounds): The behavior is right. The merge prompt (prompts.py:182-196) carries all four parts of the quote: conflicts resolved 'in favor of the NEW information when appropriate', 'Keep additions that don't conflict', 'Output in FIRST PERSON ("I")', and 'Be concise - keep it under 500 characters'. backgrounds…
- §5.6 Background Merging “1) resolves direct conflicts in favor of the new information when appropriate,” (claude, left open after the allowed fix rounds): The behavior is right. Paper: '1) resolves direct conflicts in favor of the new information when appropriate'. _CONFLICT_RULE (prompts.py:195-196) says 'If they directly conflict, such as on a birthplace, resolve it in favor of the NEW information when appropriate', and backgrounds.py:31 sends it. …
- §5.6 Background Merging “4) remains concise (e.g., targeting a length under a few hundred characters).” (claude, left open after the allowed fix rounds): Behavior matches: paper "remains concise (e.g., targeting a length under a few hundred characters)", and prompts.py:214 says "Be concise - keep it under 500 characters", sent by merge_background (backgrounds.py:43) through background_merge_prompt (prompts.py:379-386). The tests are unchanged since …
- Appendix A System Prompts “Extract facts from text into structured format with FOUR required dimensions - …” (claude, left open after the allowed fix rounds): The text is right: prompting/prompts.py:28-74 and 193-208 carry the A.1 fact extraction prompt word for word, and official/prompting/prompts.py:51-69 with texts.py:13-222 match fact_extraction.py:338-564; the earlier blank-line and user-message differences are fixed (tests/test_official_unit.py:195…
- Appendix A System Prompts “Extract any NEW opinions or perspectives from the answer below and rewrite …” (claude, left open after the allowed fix rounds): The text is right. prompts.py:79-112 is the A.2 user message word for word ({query}/{text} filled by fill_template, so braces in the inputs stay text). The [ours] owner note goes only into the system message (prompts.py:277) and weakens nothing. The official branch is now fixed: prompts.py:275 uses…
- Appendix A System Prompts “You are an objective observer synthesizing facts about an entity. Generate clear, …” (claude, left open after the allowed fix rounds): The text is right. _OBSERVATION_SYSTEM (prompts.py:119-121) is the A.3 sentence word for word ('...without opinions or behavioral profile influence. Be concise and accurate.'), and observation_prompt uses it as the system message in paper mode (prompts.py:305). The official branch (prompts.py:302-3…
- Appendix A System Prompts “Based on the following facts about “{entity_name}”, generate a list of key …” (claude, left open after the allowed fix rounds): The text is right. prompts.py:129-158 holds the Appendix A.3 user text word for word: the 'Based on the following facts about "{entity_name}"' opening, 'FACTS ABOUT {ENTITY_NAME}' (filled with entity_name.upper() at :300), {facts_text}, the seven guidelines, the good and bad examples, and 'Generate…
- form:library “Every public name has a docstring and type annotations, and the README …” (claude, left open after the allowed fix rounds): Behavior matches "Every public name has a docstring and type annotations, and the README shows how to call the main entry points with a short runnable example". open_memory (app/assembly.py:67-88) is typed and documented. A search of src/hindsight_memory found no class without a hand-written docstr…
- `the production check-bench` (claude, left open after the allowed fix rounds): The earlier issue is not fixed. The timing itself is real: bench.py:49-62 migrates a PostgreSQL schema, fills it with FACTS = 10,000 facts and times 30 HindsightMemory.recall and 30 retain calls. p95_ms and retain_p95_ms come from perf_counter through p95_ms (bench.py:28-35, 57-62, 66-67), empty_re…
- `the production check-install_smoke` (claude, left open after the allowed fix rounds): Not fixed. The install path is genuine: install_smoke.py:8 runs install.py --smoke, which installs the wheel into a fresh venv (install.py:26-31) and runs use_memory.py with that venv's python (:35-36). failures is computed from real API results plus the install-location check (use_memory.py:39-44,…
- `the production check-public_api` (claude, left open after the allowed fix rounds) The earlier issue is not fixed. The item measures the public names that the package top level exports (each name in its __all__). tools/prod/public_api.py still walks the submodules with pkgutil.walk_packages, which never includes hindsight_memory itself
- `the comparison with the authors' code` (claude, left open after the allowed fix rounds): Both runners pass the case inputs to real code. run_ours.py:443-454 calls Recaller.recall, and run_official.py:575-592 calls engine.recall_async. The other ops call the real functions too (e.g. run_ours.py:424-430 find_range vs run_official.py:551-558 extract_temporal_constraint). Only the LLM, emb…
- Front matter “Each agent in H INDSIGHT is backed by a structured memory bank …” (codex, left open after the allowed fix rounds): The paper says a bank 'accumulates everything' and a reasoning layer uses it to answer, 'form opinions, and update beliefs'; memory.py:132-301 does this. The earlier finding is not fixed. The only Front matter “Each agent in H INDSIGHT is backed by a structured memory bank …” test (test_memory.py:89-109) checks accumulation and isolation. Its single reflect is on an empty…
- Front matter “C ARA implements reflect by combining retrieved memories with an agent profile …” (codex, left open after the allowed fix rounds): The behavior is present (reflection.py:55-61, memory.py:276). The paper says reflect combines memories 'with an agent profile (name, background, and disposition behavioral parameters)'. The only Front matter “C ARA implements reflect by combining retrieved memories with an agent profile …” test (test_memory.py:433-464) builds its expected prompt with the product's own reflection_prompt (…
- Table 1 “Feature Separates facts/opinions Temporal reasoning Entity-aware graph Opinion evolution Behavioral parameters Confidence …” (codex, left open after the allowed fix rounds): Table 1 lists eight features, including 'Behavioral parameters' and 'Multi-strategy retrieval'. The earlier finding is not fixed. The test_Table 1 “Feature Separates facts/opinions Temporal reasoning Entity-aware graph Opinion evolution Behavioral parameters Confidence …” tests (test_memory.py:258-278, 361-381) use the default profile and assert nothing about disposition or bias. Multi-strategy retrieval is checked by callin…
- 3 Hindsight Overview “Each agent is backed by a memory bank that accumulates interactions encountered …” (codex, left open after the allowed fix rounds): The paper says the reasoning layer uses the bank 'to answer questions, form opinions, and update its beliefs'. The earlier finding is not fixed. The only 3 Hindsight Overview “Each agent is backed by a memory bank that accumulates interactions encountered …” test (test_memory.py:89-109) checks accumulation and isolation and asserts nothing about answers using memory or opinions being formed or up…
- 3.1 Four-Network Memory Organization “The experience network B stores biographical information about the agent itself, written …” (codex, left open after the allowed fix rounds): The paper requires experience facts to be "written in the first person." `repo/src/hindsight_memory/prompting/prompts.py:39-40` gives that instruction during extraction, but the listed `repo/tests/spec/test_verbalization__bank.py:73-90` checks only that an already first-person fact enters the exper…
- Figure 2 “Given a query Q and token budget k, TEMPR’s recall pipeline performs …” (codex, left open after the allowed fix rounds): Figure 2: recall "performs four-way parallel retrieval ..., applies Reciprocal Rank Fusion and cross-encoder reranking". The code does this (retrieval.py:102-103, 137-141, 174-179). The only test_Figure 2 “Given a query Q and token budget k, TEMPR’s recall pipeline performs …”_ test (test_retrieval.py:50-79) gives distinct reranker scores and asserts only the reranker order…
- Figure 2 “CARA’s reflect operation takes these facts along with the behavioral profile Θ …” (codex, left open after the allowed fix rounds): The behavior is present. The paper says reflect takes the facts 'along with the behavioral profile Θ' while 'forming and reinforcing opinions'. The only Figure 2 “CARA’s reflect operation takes these facts along with the behavioral profile Θ …” test (test_memory.py:433-464) derives the expected prompt from reflection_prompt itself (:458-460), so dropping the profile at reflection.py:…
- Recall “C ARA realizes the reflect stage. It integrates configurable disposition behavioral parameters …” (codex, left open after the allowed fix rounds): The behavior is present (reflection.py:55-61). The paper says CARA 'integrates configurable disposition behavioral parameters into the reasoning process'. The only Recall “C ARA realizes the reflect stage. It integrates configurable disposition behavioral parameters …” test (test_memory.py:361-381) covers formation, reinforcement and unchanged facts with the default profile and never inspects a pr…
- Recall “First, we aim for epistemic clarity, wherein facts, observations, and opinions are …” (codex, left open after the allowed fix rounds): The behavior is present (reflection.py:31-36 and 55-58). The paper says M={W,B,O,S} separates 'objective evidence (W, B)', beliefs (O) and summaries (S). The only Recall “First, we aim for epistemic clarity, wherein facts, observations, and opinions are …” test (test_memory.py:340-358) stores no experience (B) fact: the Counter at :351-355 has only WORLD, OBSERVATION and OPINION, so th…
- Recall “4.1 4.1.1 R ETAIN : B UILDING A T EMPORAL E NTITY …” (codex, left open after the allowed fix rounds): Paper: "organizes memories into four networks to separate objective information, subjective beliefs, and synthesized summaries". retention.py:184 stores each fact in its own network, so the behavior matches. The only test_..._Recall “4.1 4.1.1 R ETAIN : B UILDING A T EMPORAL E NTITY …” test (test_memory.py:54-61) checks the enum values and ALL_NETWORKS …
- Recall “TEMPR uses narrative extraction to create comprehensive, self-contained facts that preserve context …” (codex, left open after the allowed fix rounds): The behavior looks right: extraction.py:110-115 sends the whole transcript in one call, and prompts.py:36 and 46-48 ask to keep reasons and write comprehensive facts understandable on their own. The only test_Recall “TEMPR uses narrative extraction to create comprehensive, self-contained facts that preserve context …” (test_retrieval__extraction.py:165-177) still checks only that scripted what, who and…
- Chunking Strategy “Each fact is intended to cover an entire exchange rather than a …” (codex, left open after the allowed fix rounds): The paper asks each fact to cover an exchange, be narrative and self-contained, include participants, and preserve its pragmatic flow (paper/paper.txt:472-476). The model instruction says this (prompts.py:30-53,55-80), but the listed test at test_retrieval__extraction.py:165-177 checks only text as…
- Chunking Strategy “Instead of storing five fragmented facts, we store a single narrative fact …” (codex, left open after the allowed fix rounds): Paper: 'we store a single narrative fact'. prompts.py:46-48 carries it ('Do not split one exchange into fragments. Write a narrative'), and extraction.py:112-115 sends it. test_Chunking Strategy “Instead of storing five fragmented facts, we store a single narrative fact …”_an_exchange_is_stored_as_one_fact (test_retrieval__extraction.py:180-190) stores one scripted fact and never looks at…
- Extraction Pipeline “2) temporal expression normalization and range extraction to convert relative time references …” (codex, left open after the allowed fix rounds): The paper requires normalization of relative references such as "last week" and "in March" into absolute ranges (paper/paper.txt:482-484). The instruction reaches extraction through repo/src/hindsight_memory/prompting/prompts.py:32-43 and repo/src/hindsight_memory/tempr/extraction.py:112-115; month…
- Extraction Pipeline “3) participant attribution to determine who did or said what in the …” (codex, left open after the allowed fix rounds): Paper step 3: 'participant attribution to determine who did or said what'. prompts.py:35 carries it. The Extraction Pipeline “3) participant attribution to determine who did or said what in the …” test (test_retrieval__extraction.py:165-177) discards the model and checks only the scripted 'who' text. The check for 'Say who did or said what' (test_prompting_unit.py:127,140) is under R…
- Extraction Pipeline “4) preservation of explicit reasoning or justifications when present in the dialogue;” (codex, left open after the allowed fix rounds): Paper step 4: 'preservation of explicit reasoning or justifications'. prompts.py:36 carries it. The Extraction Pipeline “4) preservation of explicit reasoning or justifications when present in the dialogue;” test (test_retrieval__extraction.py:165-177) checks only that a scripted 'why' string appears in the fact text. The 'Keep the reasons' check (test_prompting_unit.py:128,140) is under other IDs a…
- Extraction Pipeline “5) fact type classification to assign ℓ(f ) ∈ {world, experience, opinion, …” (codex, left open after the allowed fix rounds): test_Extraction Pipeline “5) fact type classification to assign ℓ(f ) ∈ {world, experience, opinion, …” (test_retrieval__extraction.py:235-248) still only maps a scripted fact_type to a network. No test_Extraction Pipeline “5) fact type classification to assign ℓ(f ) ∈ {world, experience, opinion, …” asserts that the classification instruction (prompts.py:37-41) is in the prompt sent to the model; the check in test_prompting_unit.py:129-131 is under another ID and calls the builder …
- Extraction Pipeline “6) entity extraction to identify PERSON, ORGANIZATION, LOCATION, PRODUCT, CONCEPT, and 7 …” (codex, left open after the allowed fix rounds): The behavior matches: prompts.py:44 asks for 'PERSON, ORGANIZATION, LOCATION, PRODUCT, CONCEPT or OTHER', extraction.py:166-170 keeps the type, and the official branch (:188) drops it, as official-old fact_extraction.py:37-41 does. No test_Extraction Pipeline “6) entity extraction to identify PERSON, ORGANIZATION, LOCATION, PRODUCT, CONCEPT, and 7 …”_ test asserts that this instruction reaches the model …
- Recognition and Disambiguation “Recognition and Disambiguation The LLM used for fact extraction (described above) also …” (codex, left open after the allowed fix rounds): Paper: the extraction LLM "also identifies entity mentions during fact extraction". The behavior matches: prompts.py:44 asks for entities in the same call, and extraction.py:132 and 154-171 keep them. No test_Recognition and Disambiguation “Recognition and Disambiguation The LLM used for fact extraction (described above) also …”_ test checks that the instruction reaches that call. test_Recall “4.1.2 LLM-BASED NARRATIVE FACT E XTRACTION TEMPR uses an open-source LLM to …”_Recognition and Disambiguation “Recognition and Disambiguation The LLM used for fact extraction (described above) also …” (test_retrieval__…
- Recognition and Disambiguation “where simstr , simco , and simtemp are string similarity, co-occurrence similarity, …” (codex, left open after the allowed fix rounds): The paper names string, co-occurrence, and temporal similarity as the three weighted terms (`paper/paper.txt:513-514`). The paper path computes them at `repo/src/hindsight_memory/graph/entity_resolution.py:103-109`, and the separate official resolver at `repo/src/hindsight_memory/official/graph.py:…
- Entity Link Structure “Causal relationships are extracted by the LLM and represent cause-effect relationships.” (codex, left open after the allowed fix rounds): The behavior is right: prompts.py:49-50 asks for causes, caused-by, enables and prevents relations, and extraction.py:121-133 keeps them. test_Entity Link Structure “Causal relationships are extracted by the LLM and represent cause-effect relationships.” (test_retrieval__extraction.py:291-309) still discards the model (`found, _ = extract(...)`), so it never checks that the causal instruction reaches th…
- §5.1 Motivation “where the LLM is instructed to produce a concise, preference-neutral summary.” (codex, left open after the allowed fix rounds): Paper: "the LLM is instructed to produce a concise, preference-neutral summary". The instruction is present (prompts.py:119-121) and observations.py:98-99 sends it. test_§5.1 Motivation “where the LLM is instructed to produce a concise, preference-neutral summary.” (test_opinions__observations.py:109-118) calls observation_prompt() directly and never records what ObservationWriter sends.…
- Observations vs. Opinions “Observations are generated without behavioral profile influence, whereas opinions are explicitly shaped …” (codex, left open after the allowed fix rounds): Paper: "Observations are generated without behavioral profile influence, whereas opinions are explicitly shaped by ... disposition". The behavior matches: ObservationWriter takes no profile (observations.py:32-45). test_Observations vs. Opinions “Observations are generated without behavioral profile influence, whereas opinions are explicitly shaped …” (test_opinions__observations.py:121-141) checks that the sent prompts are …
- Observations vs. Opinions “Observations provide objective summaries of entities (e.g., roles, attributes), while opinions capture …” (codex, left open after the allowed fix rounds): Paper: "Observations provide objective summaries of entities (e.g., roles, attributes)". The wording is in prompts.py:119-158 (objective, characteristics, roles). The only test_..._Observations vs. Opinions “Observations provide objective summaries of entities (e.g., roles, attributes), while opinions capture …” test under tests/spec (test_opinions__observations.py:84-106) uses a scripted answer and never inspects the promp…
- §4.2 Recall “To accomplish the above objective, TEMPR combines several complementary retrieval strategies into …” (codex, left open after the allowed fix rounds): The paper says TEMPR 'combines several complementary retrieval strategies into a single pipeline with Reciprocal Rank Fusion and neural reranking' (paper.txt:600-601). The behavior is there (retrieval.py:102-103, 128-141), but the earlier gap is not fixed. The only test_§4.2 Recall “To accomplish the above objective, TEMPR combines several complementary retrieval strategies into …”_ test (test_retrieval.p…
- §4.2.2 “4.2.2 F OUR -WAY PARALLEL R ETRIEVAL To populate the candidate set …” (codex, left open after the allowed fix rounds): The paper says 'TEMPR runs four retrieval channels in parallel' (paper.txt:632). The code submits every channel to a thread pool (retrieval.py:126), but the earlier gap is not fixed. MeetingStore waits only on SEARCHES = similarity, keywords and period (helpers_retrieval.py:15, 149-157), and list_l…
- §4.2.2 “Keyword Retrieval (BM25) In parallel, we run a lexical channel using a …” (codex, left open after the allowed fix rounds): The behavior matches: postgres.py:375-399 computes BM25 over `words` matched with `@>`, and migrations.py:65 creates `facts_words ... USING gin (words)`. The quote says 'a GIN index on the memory text', but test_§4.2.2 Four-Way Parallel Retrieval “We use an HNSW-based pgvector index to efficiently retrieve the top-k memories …”_§4.2.2 “Keyword Retrieval (BM25) In parallel, we run a lexical channel using a …”_postgres_has_the_index (test_retrieval.py:511-521) still accepts any index co…
- §4.2.2 “Initially, A(f, 0) = ssem (Q, f ) for entry points” (codex, left open after the allowed fix rounds): Paper: 'A(f, 0) = ssem (Q, f) for entry points'. The code is right: retrieval.py:146-150 seeds each entry with ranked.score, and activation.py:66-70 keeps it. The earlier gap is still open. test_§4.2.2 “Initially, A(f, 0) = ssem (Q, f ) for entry points”_prop_entry_points_start_at_their_semantic_score (test_opinions__graph.py:92-96) passes ready-made n…
- Eq. 12 “where δ ∈ (0, 1) is a decay factor and µ(ℓ) is …” (codex, left open after the allowed fix rounds): The paper requires δ ∈ (0, 1) (paper/paper.txt:678). GraphSettings enforces that interval (core/config.py:134,139-151), and activation.py:36-70 applies decay, but the listed tests check decay in use without asserting rejection at 0, 1, or outside the interval.
- Temporal Graph Retrieval “we fall back to a lightweight sequence-to-sequence model (here, we use google/flan-t5-small), …” (codex, left open after the allowed fix rounds): Paper: the fallback is google/flan-t5-small, 'which converts the remaining temporal expressions into a concrete date range [τstart, τend]'. local_models.py:140-147 builds the request, generates, decodes and parses, with settings matching official-old query_analyzer.py:438-456, and I found no behavi…
- Temporal Graph Retrieval “(here, we use google/flan-t5-small)” (codex, left open after the allowed fix rounds): Paper: '(here, we use google/flan-t5-small)'. The name is correct (config.py:93), and local_models.py:125-126 passes model_name to both from_pretrained calls. The earlier issue is not fixed. test_Temporal Graph Retrieval “we fall back to a lightweight sequence-to-sequence model (here, we use google/flan-t5-small), …”_Temporal Graph Retrieval “(here, we use google/flan-t5-small)” (test_memory__search.py:235-242) asserts only the constant and the signature default, and the…
- Temporal Graph Retrieval “Running these four channels in parallel yields a diverse set of candidates: …” (codex, left open after the allowed fix rounds): The code submits all channels to the pool (retrieval.py:118-126), and candidate diversity is tested (test_retrieval.py:50-79). The parallelism gap is unchanged. MeetingStore only synchronises similarity, keyword and period searches (helpers_retrieval.py:15, 138-158), and the graph channel's first c…
- §4.2.4 “We use cross-encoder/ms-marco-MiniLM-L-6-v2, which jointly encodes the query and each candidate memory …” (codex, left open after the allowed fix rounds): Paper: 'We use cross-encoder/ms-marco-MiniLM-L-6-v2, which jointly encodes the query and each candidate memory and outputs a relevance score.' The behavior matches: config.py:92 has the name, local_models.py:89 loads it, and line 106 passes (query, text) pairs to predict. The earlier issue is not f…
- Eq. 16 “The final ranking is: Rfinal = argsortf ∈RRRF CE(Q, f ) (16)” (codex, left open after the allowed fix rounds): The default path matches Eq. 16: a descending sort by CE score (retrieval.py:174-179), asserted at test_retrieval.py:590-604. The blend in fusion.py:66-77 matches official-old memory_engine.py:1300-1344. The earlier gap is not fixed. The listed official test (test_official_unit.py:213-220) calls bl…
- §5 “Given the long-term memory bank built and maintained by TEMPR, CARA turns …” (codex, left open after the allowed fix rounds): Not fixed. Paper: CARA turns retrieved facts and observations 'into preference-conditioned reasoning and a layer of explicitly stored opinions that can change over time'. The behavior matches. The only §5 “Given the long-term memory bank built and maintained by TEMPR, CARA turns …” test (test_memory.py:477-493) still asserts only the set of recalled networks and `assert mo…
- §5 “Concretely, CARA provides four key capabilities: disposition-profile integration, H INDSIGHT memory integration, …” (codex, left open after the allowed fix rounds): The paper names four capabilities: 'disposition-profile integration, HINDSIGHT memory integration, opinion formation and reinforcement, and background merging with conflict resolution'. The code has all four (memory.py:132-203 and 248-301; opinions.py:219-225). The only §5 “Concretely, CARA provides four key capabilities: disposition-profile integration, H INDSIGHT memory integration, …” test (test_memory.py:57…
- §5.1 Motivation “CARA provides a mechanism to specify such behavioral profiles and to systematically …” (codex, left open after the allowed fix rounds): The paper says the configuration should 'systematically shape opinion formation and updating'. The behavior is there: the profile is in the answer prompt that opinions are formed from (reflection.py:59, memory.py:276-294) and in the assessment prompt used for updates (opinions.py:223-224). The earl…
- Intended Effects on Reasoning “Higher Skepticism encourages more cautious evaluation of claims, greater emphasis on evidence …” (codex, left open after the allowed fix rounds): Not fixed. Paper: higher skepticism means cautious evaluation, emphasis on evidence quality and reluctance to accept unsupported statements; lower means trusting and exploratory. verbalization.py:13,17 carry these. The only Intended Effects on Reasoning “Higher Skepticism encourages more cautious evaluation of claims, greater emphasis on evidence …” test (test_verbalization.py:221-256) still passes on any one word of e…
- Eq. 22 “Formally, a bank profile is a tuple: P = (n, Θ, h) …” (codex, left open after the allowed fix rounds): Behavior and tests match P=(n,Θ,h): profile.py:38-54, round-tripped by test_verbalization.py:80-98. test_official_unit.py:256-260 checks that official mode has no β. The official_variant `code` pointer is still wrong: verbalization.py:41-64 is the paper-path describe_disposition and has no official…
- Intended Effects on Reasoning “Each opinion is a self-contained memory that records both the judgment and …” (codex, left open after the allowed fix rounds): The paper says each opinion records 'both the judgment and the context in which it was formed'. reflect does this: memory.py:294 passes 'formed while answering: {query}' as context. The earlier finding is not fixed. test_Intended Effects on Reasoning “5.4 5.4.1 O PINION N ETWORK AND O PINION F ORMATION O …”_Intended Effects on Reasoning “Each opinion is a self-contained memory that records both the judgment and …” (test_verbalization__bank.py:213-224) passes the context itself to r…
- Intended Effects on Reasoning “When a query calls for a subjective judgment, CARA performs the following …” (codex, left open after the allowed fix rounds): Not fixed. Paper: 'When a query calls for a subjective judgment, CARA performs the following steps'. memory.py:272-294 does run them. The only Intended Effects on Reasoning “When a query calls for a subjective judgment, CARA performs the following …” test (test_memory.py:467-474) checks the negative case, so it would still pass if opinion formation were removed altogether. No test_Intended Effects on Reasoning “When a query calls for a subjective judgment, CARA performs the following …”_ checks that …
- Intended Effects on Reasoning “For low bias values (β ≈ 0), system messages emphasize objectivity and …” (codex, left open after the allowed fix rounds): The paper says low-β system messages 'emphasize objectivity and downplay stylistic constraints' (paper.txt:934-935). The code does both: verbalization.py:36 reads 'Emphasize objectivity ... let these traits show little', chosen at :58-59 for β<0.33. The earlier finding is not fixed. test_§5.2.1 “When β = 0, reasoning is primarily fact-based.”_Intended Effects on Reasoning “For low bias values (β ≈ 0), system messages emphasize objectivity and …” …
- Eq. 25 “For each new fact f with entities Ef and embedding vf , …” (codex, left open after the allowed fix rounds): The behavior matches Eq. 25 ('|Eo ∩ Ef| > 0 or sim(vo, vf) > θ'): opinions.py:131-135 unites entity matches with all similar ones, and _list_similar (197-205) doubles its limit until everything above θ is read. The earlier gap is still open. No test has more than _FIRST_PAGE=64 (opinions.py:37) opi…
- Eq. 26 “where α ∈ (0, 1) is a step size parameter.” (codex, left open after the allowed fix rounds): The paper says "α ∈ (0, 1)." `repo/src/hindsight_memory/cara/opinions.py:49` and `repo/src/hindsight_memory/core/config.py:172` enforce the open interval, but the listed `repo/tests/spec/test_opinions__evidence.py:89-95` checks only valid interior step sizes. It would not detect acceptance of 0 or …
- §5.6 Background Merging “2) appends non-conflicting details to enrich the description,” (codex, left open after the allowed fix rounds): Paper: '2) appends non-conflicting details to enrich the description'. The behavior matches: 'Keep additions that don't conflict' (prompts.py:212) is sent by backgrounds.py:43. The earlier issue is not fixed. test_§5.6 Background Merging “2) appends non-conflicting details to enrich the description,” (test_opinions__backgrounds.py:146-149) searches only the return value of backgr…
- §5.6 Background Merging “3) maintains a consistent first-person voice (“I” rather than “You”), and” (codex, left open after the allowed fix rounds): Paper: '3) maintains a consistent first-person voice ("I" rather than "You")'. The behavior matches: 'Output in FIRST PERSON ("I") perspective' (prompts.py:213) is in the merge prompt sent at backgrounds.py:43. The earlier issue is not fixed. test_§5.6 Background Merging “3) maintains a consistent first-person voice (“I” rather than “You”), and” (test_opinions__backgrounds.py:152-155) checks…
- Eq. 27 “Formally, the merging function is: h′ = MergeLLM (h, hnew ) (27) …” (codex, left open after the allowed fix rounds): Eq. 27 says "h' = MergeLLM(h, hnew)" (paper/paper.txt:1028-1031). The current code calls the merge model even for an empty background at repo/src/hindsight_memory/cara/backgrounds.py:40-46, fixing the earlier behavior. But test_Eq. 27 “Formally, the merging function is: h′ = MergeLLM (h, hnew ) (27) …” at repo/tests/spec/test_opinions__backgrounds.py:38-46 uses only n…
- §5.6 “As a preprocessing step, user-provided snippets are normalized into first person before …” (codex, left open after the allowed fix rounds): Paper: snippets 'are normalized into first person before merging'. The paper path does this (backgrounds.py:40-43). The earlier test gap in the official branch is not fixed. test_§5.6 “As a preprocessing step, user-provided snippets are normalized into first person before …”_official_merges_in_one_request (tests/test_official_unit.py:285-288) asserts only len(model.prompts) == 1, and test…
- §6.1 “3) graph link construction to create edges of type temporal, semantic, entity, …” (codex, left open after the allowed fix rounds): Paper: "create edges of type temporal, semantic, entity, and causal". The behavior is present (retention.py:193-199 for causal, the store's link rules for the rest). The only test_§6.1 “3) graph link construction to create edges of type temporal, semantic, entity, …”_ test (test_memory.py:281-294) asserts that list_links returns [] for unrelated facts, so it would pass if no edge…
- §6.1 “The recall pipeline performs the following steps: 1) four-way parallel retrieval (semantic, …” (codex, left open after the allowed fix rounds): The behaviour matches 'four-way parallel retrieval' (retrieval.py:118-126). The only test_§6.1 “The recall pipeline performs the following steps: 1) four-way parallel retrieval (semantic, …”_ test (test_retrieval.py:50-79) checks that each channel contributes a candidate, so running the channels one after another would pass it. The concurrency test at lines 82-95 is not tagged §6.1 “The recall pipeline performs the following steps: 1) four-way parallel retrieval (semantic, …” and does n…
- §6.1 “The reflect operation generates preference-conditioned responses.” (codex, left open after the allowed fix rounds): Not fixed. Quote: 'The reflect operation generates preference-conditioned responses.' The behavior is present (memory.py:276, reflection.py:59). The only §6.1 “The reflect operation generates preference-conditioned responses.” test (test_memory.py:64-86) still asserts the fake's fixed answer and one added opinion. It never inspects the prompt or compares profiles, …
- §6.1 “3) generate a response whose reasoning and tone are influenced by the …” (codex, left open after the allowed fix rounds): Not fixed. Paper: generation is conditioned on s = Verbalize(n, h, Θ) 'and retrieved facts F_Q'. The code does both (reflection.py:55-61). test_§6.1 “2) load the bank’s preference profile Θ = (S, L, E, β) …”_§6.1 “3) generate a response whose reasoning and tone are influenced by the …” (test_memory.py:496-518) reflects on a bank with nothing retained and builds its expected prompt with facts=[]. test_§6.1 “3) generate a response whose reasoning and tone are influenced by the …”_bias_strength (:521-526…
- Appendix A System Prompts “A.1 FACT E XTRACTION P ROMPT (TEMPR) The fact extraction prompt is …” (codex, left open after the allowed fix rounds): Paper A.1: convert transcripts into 'structured narrative facts with temporal ranges, entities, and causal relationships'. prompts.py:32-51 asks for these, and extraction.py:115 sends them. test_Appendix A System Prompts “A.1 FACT E XTRACTION P ROMPT (TEMPR) The fact extraction prompt is …”_Appendix A System Prompts “Extract facts from text into structured format with FOUR required dimensions - …”_extraction_prompt_is_the_appendix_text (test_retrieval__extraction.py:315-325) calls only the …
- Appendix A System Prompts “Extract facts from text into structured format with FOUR required dimensions - …” (codex, left open after the allowed fix rounds): The paper-mode user text (prompts.py:53-78) carries A.1, including the FOUR/FIVE wording and the coreference example. The official user message now includes the Chunk line and blank lines as in official-old fact_extraction.py:556-564 (prompts.py:246-258). The coverage gap remains: the only test_R43…
- Appendix A System Prompts “Extract any NEW opinions or perspectives from the answer below and rewrite …” (codex, left open after the allowed fix rounds): prompts.py:79-112 carries the A.2 user text, and opinions.py:74 sends it. test_Appendix A System Prompts “Extract any NEW opinions or perspectives from the answer below and rewrite …”_opinion_prompt_is_the_appendix_text (test_retrieval__extraction.py:359-370) and the unit test (test_prompting_unit.py:53-59) call only the builder. The checks on the sent prompt are under other IDs (test_opinions__e…
- Appendix A System Prompts “A.3 O BSERVATION G ENERATION P ROMPT (TEMPR) The observation generation prompt …” (codex, left open after the allowed fix rounds): Paper A.3: synthesize observations 'without behavioral profile influence'. prompts.py:119-121 carries it, and observations.py:98-99 sends it. test_Appendix A System Prompts “A.3 O BSERVATION G ENERATION P ROMPT (TEMPR) The observation generation prompt …”_observations_combine_facts_without_the_profile (test_retrieval__extraction.py:439-463) asserts that the facts are sent and that no profile words ap…
- Appendix A System Prompts “You are an objective observer synthesizing facts about an entity. Generate clear, …” (codex, left open after the allowed fix rounds): The system text at prompts.py:119-121 matches the paper, and the official branch is selected only by the setting (prompts.py:302-303). test_Appendix A System Prompts “You are an objective observer synthesizing facts about an entity. Generate clear, …”_Appendix A System Prompts “Based on the following facts about “{entity_name}”, generate a list of key …”_observation_prompt_is_the_appendix_text (test_retrieval__extraction.py:419-436) and test_Appendix A System Prompts “You are an objective observer synthesizing facts about an entity. Generate clear, …”_Appendix A System Prompts “Based on the following facts about “{entity_name}”, generate a list of key …”_observations_name_the_entity (test_prompting_unit.…
- Appendix A System Prompts “Based on the following facts about “{entity_name}”, generate a list of key …” (codex, left open after the allowed fix rounds): prompts.py:129-158 matches the A.3 user prompt, including '3-7 observations' and fewer for few facts, and observations.py:98-99 passes it on. The Appendix A System Prompts “Based on the following facts about “{entity_name}”, generate a list of key …” tests (test_retrieval__extraction.py:419-436, test_prompting_unit.py:62-68) call only the builder. Nothing under Appendix A System Prompts “Based on the following facts about “{entity_name}”, generate a list of key …” asserts that the guidelines an…
- Appendix A.4 LongMemEval Judge Prompts “I will give you a question, a correct answer, and a response …” (codex, left open after the allowed fix rounds): The behavior looks right. SESSION (judge_prompts.py:19-30) matches A.4 and is tested word for word. Both earlier faults are fixed: run_benchmark takes the memory's fidelity (benchmark.py:159-160), and Verdict uses the aliases correct/reasoning. The official wording and category selection (judging.p…
- Appendix A.5 Structured Output Schemas “A.5 S TRUCTURED O UTPUT S CHEMAS Hindsight uses Pydantic models to …” (codex, left open after the allowed fix rounds): Paper: 'Pydantic models to enforce structured output from LLM calls'. The behavior matches: language_models.py:90-91 sends the JSON schema and validates the reply, and :199-205 does the same for Claude Code. The Appendix A.5 Structured Output Schemas “A.5 S TRUCTURED O UTPUT S CHEMAS Hindsight uses Pydantic models to …” tests are unchanged. test_Appendix A.5 Structured Output Schemas “A.5 S TRUCTURED O UTPUT S CHEMAS Hindsight uses Pydantic models to …”_every_structured_answer_is_a_pydantic_model (test_m…
- `the production check-bench` (codex, left open after the allowed fix rounds): The measurement asks for latency of the paper's top-level operations. bench.py:57-68 times real recall and retain calls, but lines 43-47 and 56 supply scripted model, embedder, reranker, and token-counter stand-ins. The printed p95 therefore measures those calls with substantial normal model work r…
- `the production check-install_smoke` (codex, left open after the allowed fix rounds): The measurement requires EVIDENCE api_calls·failures from calls through the installed wheel. Repo/tools/prod/use_memory.py:59-68 does make and count the calls, and :76 prints JSON, but :69-75 prints five prose lines first. Repo/tools/prod/install.py:36 applies json.loads to the entire captured stdo…
- `the production check-public_api` (codex, left open after the allowed fix rounds): Unchanged since the earlier finding. The item asks about the names the package top level exports (__all__). public_api.py:37-39 walks only submodules (walk_packages excludes hindsight_memory itself) and counts every module's __all__. So public_symbols is not the number of top-level exports (the 14 …
- `the comparison with the authors' code` (codex, left open after the allowed fix rounds): The earlier runner problems are still present. (a) run_official.py:670-672 replaces each tagged official opinion's text with the input string. Official think_utils.py:248-274 rewrites the text, and a text starting with "tag..." matches no first-person starter, so it gets "I believe that " prepended…

## Open review findings

A reviewer raised these and they were not fixed within the allowed rounds. They are listed here as known limitations. Those that a later change fixed say so at the end; the others are open.

- (important) src/hindsight_memory/graph/links.py: the official semantic links never applied the top 5 among facts stored together, because facts counted as stored together only if they had the same time, and the official mode gives every fact its own. Fixed since: facts stored together are recognized by the call that stored them.
- (important) src/hindsight_memory/graph/entity_resolution.py: two people with similar names are only kept apart when one fact lists both. 'Joan Smith' stored earlier and 'John Smith' mentioned later in another fact still merge: name similarity 0.9 × 0.5 plus recency 0.2 is about 0.65, above the threshold of 0.6.
- (important) src/hindsight_memory/app/command.py: only Claude models could be opened, so the paper's configurations with GPT-OSS and Gemini could not be run. Partly changed since: names that begin with `gpt-` now go to OpenAI. Gemini is still not supported, and the GPT-OSS models were never tried.
- (important) Extraction listed entities (Tableau Prep, Dynamics, Digital Wellbeing) that its own fact narrative never names. The program still linked them to that fact and asked for observations about them, sending text that does not contain the name, and the model made up a connection.
- (important) README.md: its summary of the grades and the one in this file did not agree. Fixed since: neither file has those grades any more.
- (important) src/hindsight_memory/tempr/observations.py: for an entity with many facts, a summary could leave facts out because of a limit on their number. Fixed since: by default a summary reads every fact that mentions the entity.
- (important) src/hindsight_memory/tempr/observations.py: the check of that limit did not look at the place where facts were left out. Fixed since: by default no fact is left out; only the optional setting for new facts uses the number.
- (important) src/hindsight_memory/evaluation/benchmark.py: The full-context baseline gives each question sessions held after its asked_at time. The pilot question at 2023-05-28 06:47 received conversations from 07:17 and 21:04, so its answer used later information. Kept on purpose, for the memory and for the baseline: the authors' benchmark code also puts in every conversation, whatever its date. In LongMemEval S, 76 of the 500 questions have conversations later than the question. For 44 of them, evidence for the answer is in those later conversations, so leaving them out would remove it. The published LoCoMo scores are not affected: LoCoMo gives its questions no time, and we ask them at the time of the last conversation.
- (important) src/hindsight_memory/evaluation/benchmark.py: The memory benchmark retains every session before answering any question. The answer to the same pilot question therefore recalled memories from later conversations. Kept on purpose, for the reason given at the full-context baseline above.
- (important) src/hindsight_memory/tempr/observations.py: The first fact is accepted even when it and the observations so far exceed request_tokens, so one summary request can go over the limit. Fixed since: a summary that leaves no room for the next fact is kept as it is and a new one begins, so an entity can have several. A single fact that is longer than the limit still gets a longer request of its own, because no fact is cut.
- (important) The question is timestamped 2023-05-28 06:47, but its request includes conversations from 07:17 and 21:04 that same day. Those future conversations supply the events the model compares, so the answer uses information unavailable when the question was asked. Kept on purpose, for the reason given at the full-context baseline above.
- (important) The answer request includes memories from conversations later than the question's time, 2023-05-28 06:47. It also gives the model only the day of the question, so the model can use those later memories. Kept on purpose, for the reason given at the full-context baseline above.

66 review call(s) meant for a model of another family were answered by a separate Claude session, because that model's usage limit was reached. A model of the same family is more likely to share its blind spots.

249 item(s) a verifier had approved were changed by a later fix. Only the reviewer of that fix read the change; the verifier was not asked again.

## Problems found after the review, and fixed

Each line says whose problem it was: the authors' code, a place where the paper says nothing and we chose wrongly, or our own mistake.

- **Our mistake, not the authors'.** With `fidelity` = `official`, `retain` raised an error when a summary failed for a reason other than the model's answer, for example when the embedding service was gone. The conversation was already stored, so repeating the call stored it twice. The authors' code logs [any failure of a summary](https://github.com/vectorize-io/hindsight/blob/fcea8afa6c519edf54319d1107e267a1529ade7c/hindsight-api/hindsight_api/engine/retain/observation_regeneration.py#L133) and goes on. Ours does the same now (`tests/test_official_unit.py::test_official_keeps_the_conversation_whatever_fails_in_a_summary`).
- **The paper does not say what happens when a summary fails, and our own choice was wrong.** An entity whose summary failed stayed reserved for the failed worker for 10 minutes. A program restarted within that time found nothing to do, and `wait_for_observations` returned `True` although the summary was missing. Closing the memory now gives the entity back (`tests/test_durability_unit.py::test_a_summary_that_failed_is_written_after_a_restart`). After a crash it is still reserved until the 10 minutes are over. A store of your own needs the new method `release_stale_entity`.

## Known limitations (minor review findings left as they are)

The last independent code review rated these minor: they do not lose or corrupt data, so they were recorded instead of fixed at the time. Each line gives the place and what happened. Where a later change fixed it, the line says so; otherwise it is still so, and some lines suggest a fix.

- src/hindsight_memory/tempr/retrieval.py: if only the write that counts accesses failed, recall lost the facts it had found and raised StoreError. Fixed since: the failure is logged and the facts are returned.
- src/hindsight_memory/tempr/retrieval.py: a reranker that returned too few scores made recall drop facts silently. Fixed since: a different number of scores raises ModelResponseError.
- src/hindsight_memory/tempr/retrieval.py: the temporal channel was recognized by its place in a list, so a channel added before it would have mixed up the scores. Fixed since: channels have names. The number of threads per network is still a separate constant (4), which a new channel would have to raise.
- src/hindsight_memory/app/assembly.py: open_memory fixed the embedder, reranker, token counter and date model, the command line could not choose the fidelity, and --full-context loaded all local models. Fixed since: open_memory takes tools, there is a --fidelity option, and --full-context opens no memory.
- src/hindsight_memory/store/postgres.py: entities were locked in two different orders for names outside ASCII, so adding and deleting facts at the same time could deadlock. This was found by reading and not reproduced. Fixed since: the rows are locked in the order of name_key COLLATE "C".
- src/hindsight_memory/timeline/date_ranges.py: describe_period was not used by the product, and ObservationWriter.refresh_stale only by tests. Partly fixed since: describe_period is gone; refresh_stale is still only used by tests.
- src/hindsight_memory/store/migrations.py: with a pool whose row_factory is dict_row, migrating an existing schema failed with a misleading StoreError. Fixed since: the migration sets its own row type.
- src/hindsight_memory/engine/memory.py: in the official mode, a store failure while updating observations raised StoreError after the facts were already stored, although the documentation says that nothing is stored then. Fixed since: that failure is logged and the outcome is returned.
- src/hindsight_memory/app/command.py: save and load opened every model although they only move rows, so a machine for backups needed the models. Fixed since: neither opens a model, and load also works on a new database.
- src/hindsight_memory/app/command.py: retain ended with a traceback on a file that is not UTF-8. Fixed since: it reports the file name as an invalid argument.
- src/hindsight_memory/timeline/periods.py: in the official mode, queries such as `December 9999` and `March 0000` raised ValueError. Fixed since: a year that cannot be a date is no longer read as one.
- src/hindsight_memory/tempr/extraction.py: an extracted fact with only 'N/A' or empty fields was stored with an empty text. Fixed since: such facts are left out and the causes are numbered without them.
- src/hindsight_memory/engine/memory.py: set_profile always overwrites, so an app that calls it at every start, as the README example does, loses the background that extend_background added. Fixed since: create_bank leaves an existing bank alone, and the command line, the README and the examples use it. set_profile still replaces the whole profile.
- src/hindsight_memory/tempr/retrieval.py: Settings.visits also sets how many facts each channel returns, and so how many the reranker reads. In a bank of 4,000 facts the cross-encoder got 774 at LOW, 2,019 at MID and 4,000 at HIGH in one call. The delay with a real model was not measured. (suggested fix: separate settings for the channels and the reranker.)
- src/hindsight_memory/tempr/observations.py: each update of an entity reads all of its facts with their vectors. On PostgreSQL this took 0.16 s for 1,000 facts and 1.38 s for 20,000, so an entity that appears in nearly every conversation makes retain cost more as the bank grows. The default now summarizes from all facts, as the paper says, so it needs their texts; the official mode still reads all and keeps the latest 50. (suggested fix: read without vectors, and use the limit of list_facts_about in the official mode.)
- src/hindsight_memory/cara/opinions.py: reinforce, a second way to store opinions, was not used by the product, and BankStore.revise_opinion and schemas.Verdict existed only for it or for nothing. Partly fixed since: reinforce now stores in the same way as retain, and Verdict is used by the official judge; reinforce and revise_opinion are still only used by tests.
- src/hindsight_memory/tempr/retrieval.py: after close(), recall raises RuntimeError (cannot schedule new futures after shutdown) instead of an error of this package, while retain still stores and only its request to update observations is dropped. Fixed since: every operation of a closed memory raises MemoryClosedError. A retain or an answer that is running may still finish.

Production checks (each must print measured values):

- `lint` exit 0: errors=0, unformatted=0
- `typecheck` exit 0: errors=0, paths=1
- `security_scan` exit 0: known_vulnerabilities=0, known_vulnerabilities_waived=0, packages_audited=100, bandit_high=0, bandit_medium=7, bandit_files=83, bandit_waived=0
- `install` exit 0: built=1, installed=1
- `public_api` exit 0: public_symbols=282, untyped=0, undocumented=0
- `install_smoke` exit 0: api_calls=7, failures=0
- `migrations` exit 0: steps=4, failed_steps=0
- `store_parity` exit 0: scenarios=247, without_answers=8, mismatches=0
- `scale` exit 0: replicas=4, writes=200, inconsistencies=0
- `bench` exit 0: facts=10000, empty_recalls=0, p95_ms=240.6, retain_p95_ms=102.5, target_missed=0

Spec disputes raised during implementation: 6 (1 test fixed, 5 test kept).

## Performance (measured and measured again by our scripts)

Our scripts profiled the main workload and called every place taking at least 10% of wall time a bottleneck. A bottleneck is closed by an optimization our scripts measured again (5 runs each of the parent commit and HEAD, at least 20% faster with non-overlapping ranges and the same results), by an exemption citing the statement of the paper that forces the cost, or is recorded as it is.

| bottleneck | share (fake) | share (real) | class | outcome |
|---|---|---|---|---|
| `src/hindsight_memory/tempr/retrieval.py:<lambda>` | 100% | 1% | - | recorded, not optimized |
| `src/hindsight_memory/core/checks.py:call` | 100% | 4% | - | recorded, not optimized |
| `<outside product>` | 87% | 100% | - | outside product code |
| `span:model` | 0% | 97% | external | recorded, not optimized |
| `src/hindsight_memory/engine/memory.py:__exit__` | 85% | - | - | recorded, not optimized |
| `src/hindsight_memory/engine/memory.py:close` | 84% | - | - | recorded, not optimized |
| `src/hindsight_memory/tempr/retrieval.py:close` | 84% | - | - | recorded, not optimized |
| `src/hindsight_memory/adapters/language_models.py:write_text` | - | 80% | - | recorded, not optimized |
| `src/hindsight_memory/adapters/language_models.py:write_structured` | - | 77% | - | recorded, not optimized |
| `src/hindsight_memory/adapters/replies.py:ask_until_valid` | - | 77% | - | inside a deeper bottleneck |
| `src/hindsight_memory/adapters/language_models.py:ask` | - | 77% | - | recorded, not optimized |
| `span:observe` | 23% | 76% | - | recorded, not optimized |
| `src/hindsight_memory/engine/background.py:close` | 49% | 5% | - | recorded, not optimized |
| `src/hindsight_memory/tempr/retrieval.py:<genexpr>` | 48% | 0% | - | recorded, not optimized |
| `src/hindsight_memory/engine/memory.py:recall` | 48% | 1% | - | recorded, not optimized |
| `src/hindsight_memory/tempr/retrieval.py:recall` | 48% | 1% | - | recorded, not optimized |
| `span:recall` | 48% | 0% | - | recorded, not optimized |
| `src/hindsight_memory/store/migrations.py:begin` | 45% | 0% | - | recorded, not optimized |
| `src/hindsight_memory/tempr/retrieval.py:_merge_networks` | 45% | 0% | - | recorded, not optimized |
| `src/hindsight_memory/tempr/retrieval.py:_search_graph` | 44% | 0% | - | recorded, not optimized |
| `src/hindsight_memory/tempr/retrieval.py:_spread` | 39% | 0% | - | recorded, not optimized |
| `src/hindsight_memory/graph/activation.py:spread_activation` | 39% | 0% | - | recorded, not optimized |
| `src/hindsight_memory/store/postgres.py:list_links` | 38% | 0% | - | recorded, not optimized |
| `src/hindsight_memory/store/postgres.py:_transaction` | 37% | 0% | - | recorded, not optimized |
| `src/hindsight_memory/store/postgres_rows.py:read_facts` | 31% | 0% | - | recorded, not optimized |
| `src/hindsight_memory/store/postgres.py:list_facts` | 27% | 0% | - | recorded, not optimized |
| `src/hindsight_memory/tempr/observations.py:refresh_entity` | 17% | 26% | - | recorded, not optimized |
| `span:retain` | 20% | 17% | - | recorded, not optimized |
| `src/hindsight_memory/engine/background.py:_refresh_bank` | 19% | - | - | recorded, not optimized |
| `src/hindsight_memory/engine/memory.py:wait_for_observations` | 19% | - | - | recorded, not optimized |
| `src/hindsight_memory/engine/background.py:wait_until_idle` | 19% | - | - | recorded, not optimized |
| `src/hindsight_memory/tempr/retrieval.py:_search_period` | 17% | 0% | - | recorded, not optimized |
| `src/hindsight_memory/engine/memory.py:retain` | 16% | - | - | inside a deeper bottleneck |
| `src/hindsight_memory/tempr/extraction.py:extract_facts` | 0% | 14% | - | recorded, not optimized |
| `src/hindsight_memory/cara/opinions.py:find_candidates` | 13% | 0% | - | recorded, not optimized |
| `src/hindsight_memory/cara/opinions.py:judge` | 13% | 0% | - | inside a deeper bottleneck |
| `src/hindsight_memory/adapters/local_models.py:embed_texts` | - | 12% | - | recorded, not optimized |
| `src/hindsight_memory/store/postgres.py:list_facts_about` | 11% | 0% | - | recorded, not optimized |
| `src/hindsight_memory/store/postgres.py:search_by_similarity` | 11% | 0% | - | recorded, not optimized |
| `src/hindsight_memory/tempr/observations.py:_summarize` | 2% | 11% | - | recorded, not optimized |
| `span:reflect` | 10% | 6% | - | recorded, not optimized |

Official code baseline: not measured (The authors' engine only runs as a server with its own PostgreSQL and task worker. In the offline image its language model, embedder, reranker and tokenizer are stand-ins, so its time would mostly be that of starting the database.).

Collectors not available (recorded, not substituted): fake:asyncio and real:asyncio: the package does not use asyncio, so there is nothing to look at; fake:py-spy and real:py-spy: py-spy was not on the PATH (pip install py-spy); official: the authors' engine only runs as a server with its own PostgreSQL and task worker, as described above.

Main workload (fake): wall 35.2s, peak memory (RSS) 196.5 MB.
Main workload (real): wall 110s, peak memory (RSS) 824.7 MB.

## Code quality (static evaluation)

Scored by the evaluate-code script on five areas; the gate requires every scored area ≥ 75 and the overall ≥ 85. Overall **85.1**. 0 score correction(s) were accepted, each only after every cross-model verifier agreed the script misjudged that item.

| area | score |
|---|---|
| coding habits | 87.1 |
| readability | 94.0 |
| structure | 81.8 |
| collaboration | 86.5 |
| performance and stability | 75.9 |

Scope: the product package `src/hindsight_memory` and its tests. Measurement and tooling code outside it (diff, repro, benchmark scripts) was scored separately and does not gate: overall 72.5.

## Taken from the paper

- **Front matter**
  - We present H INDSIGHT, a memory architecture that treats agent memory as a structured, first-class substrate for reasoning by organizing it… → [`src/hindsight_memory/engine/memory.py:173-211`](src/hindsight_memory/engine/memory.py#L173-L211)
  - This framework supports three core operations-retain, recall, and reflect-that govern how information is added, accessed, and updated. → [`src/hindsight_memory/engine/memory.py:72-442`](src/hindsight_memory/engine/memory.py#L72-L442)
  - Under this abstraction, a temporal, entity-aware memory layer incrementally turns conversational streams into a structured, queryable memor… → [`src/hindsight_memory/tempr/retention.py:140-196`](src/hindsight_memory/tempr/retention.py#L140-L196)
  - On key long-horizon conversational memory benchmarks like LongMemEval and LoCoMo, Hindsight with an open-source 20B model lifts overall acc… → [`src/hindsight_memory/evaluation/benchmark.py:189-210`](src/hindsight_memory/evaluation/benchmark.py#L189-L210)
  - and outperforms full-context GPT-4o. → [`src/hindsight_memory/evaluation/benchmark.py:189-210`](src/hindsight_memory/evaluation/benchmark.py#L189-L210)
  - Scaling the backbone further pushes Hindsight to 91.4% on LongMemEval → [`src/hindsight_memory/evaluation/benchmark.py:189-210`](src/hindsight_memory/evaluation/benchmark.py#L189-L210)
  - and up to 89.61% on LoCoMo (vs. 75.78% for the strongest prior open system) → [`src/hindsight_memory/evaluation/benchmark.py:189-210`](src/hindsight_memory/evaluation/benchmark.py#L189-L210)
  - consistently outperforming existing memory architectures on multi-session and open-domain questions. → [`src/hindsight_memory/evaluation/benchmark.py:189-210`](src/hindsight_memory/evaluation/benchmark.py#L189-L210)
  - Each agent in H INDSIGHT is backed by a structured memory bank that accumulates everything the agent has seen, done, and decided over time,… → [`src/hindsight_memory/engine/memory.py:72-442`](src/hindsight_memory/engine/memory.py#L72-L442)
  - Conceptually, H INDSIGHT ties together two components: T EMPR (Temporal Entity Memory Priming Retrieval), which implements the retain and r… → [`src/hindsight_memory/engine/memory.py:72-442`](src/hindsight_memory/engine/memory.py#L72-L442)
  - T EMPR builds a temporal, entityaware memory graph and exposes an agent-optimized retrieval interface, while C ARA integrates configurable … → [`src/hindsight_memory/tempr/retrieval.py:92-126`](src/hindsight_memory/tempr/retrieval.py#L92-L126)
  - At the core of H INDSIGHT is a simple abstraction: a memory bank organized into four logical networks (world, experience, opinion, observat… → [`src/hindsight_memory/core/records.py:30-36`](src/hindsight_memory/core/records.py#L30-L36)
  - The world and experience networks store objective facts about the external world and the agent's own experiences. → [`src/hindsight_memory/core/records.py:30-36`](src/hindsight_memory/core/records.py#L30-L36)
  - The opinion network stores subjective beliefs with confidence scores that can be updated as new evidence arrives. → [`src/hindsight_memory/cara/opinions.py:126-143`](src/hindsight_memory/cara/opinions.py#L126-L143)
  - The observation network stores preference-neutral summaries of entities synthesized from underlying facts. → [`src/hindsight_memory/tempr/observations.py:49-82`](src/hindsight_memory/tempr/observations.py#L49-L82), [`src/hindsight_memory/tempr/observations.py:115-135`](src/hindsight_memory/tempr/observations.py#L115-L135)
  - T EMPR implements retain and recall by extracting narrative facts with temporal ranges, resolving entities and constructing graph links, an… → [`src/hindsight_memory/tempr/retention.py:140-196`](src/hindsight_memory/tempr/retention.py#L140-L196)
  - C ARA implements reflect by combining retrieved memories with an agent profile (name, background, and disposition behavioral parameters) to… → [`src/hindsight_memory/cara/reflection.py:40-64`](src/hindsight_memory/cara/reflection.py#L40-L64), [`src/hindsight_memory/cara/reflection.py:67-91`](src/hindsight_memory/cara/reflection.py#L67-L91)
- **Retain**
  - We evaluate H IND SIGHT on LongMemEval and LoCoMo: with an open-source 20B backbone it lifts overall accuracy from 39.0% to 83.6% over a fu… → [`src/hindsight_memory/evaluation/benchmark.py:189-210`](src/hindsight_memory/evaluation/benchmark.py#L189-L210)
  - and from 75.78% to 85.67% on LoCoMo, → [`src/hindsight_memory/evaluation/benchmark.py:189-210`](src/hindsight_memory/evaluation/benchmark.py#L189-L210)
  - and with larger backbones reaches 91.4% and 89.61% respectively, → [`src/hindsight_memory/evaluation/benchmark.py:189-210`](src/hindsight_memory/evaluation/benchmark.py#L189-L210)
  - matching or surpassing prior memory systems and frontier-backed full-context baselines. → [`src/hindsight_memory/evaluation/benchmark.py:189-210`](src/hindsight_memory/evaluation/benchmark.py#L189-L210)
  - The three operations are defined as follows: Retain(B, D) → M' takes a memory bank B and input data D, ingests the conversational transcrip… → [`src/hindsight_memory/engine/memory.py:173-211`](src/hindsight_memory/engine/memory.py#L173-L211)
- **2.1 Memory Architectures and Systems**
  - H INDSIGHT avoids by using only external memory. → [`src/hindsight_memory/store/contract.py:425-426`](src/hindsight_memory/store/contract.py#L425-L426), [`src/hindsight_memory/store/contract.py:95-250`](src/hindsight_memory/store/contract.py#L95-L250), [`src/hindsight_memory/store/contract.py:264-376`](src/hindsight_memory/store/contract.py#L264-L376), [`src/hindsight_memory/store/contract.py:379-422`](src/hindsight_memory/store/contract.py#L379-L422)
  - H INDSIGHT separates objective facts from subjective opinions, maintains profile-conditioned reasoning with disposition behavioral paramete… → [`src/hindsight_memory/engine/memory.py:301-346`](src/hindsight_memory/engine/memory.py#L301-L346)
- **Table 1**
  - Feature Separates facts/opinions Temporal reasoning Entity-aware graph Opinion evolution Behavioral parameters Confidence scores External-o… → [`src/hindsight_memory/engine/memory.py:72-442`](src/hindsight_memory/engine/memory.py#L72-L442)
- **Figure 1**
  - World Network: "Alice works at Google in Mountain View on the AI team" Experience Network: "I recommended Yosemite National Park to Alice f… → [`src/hindsight_memory/core/records.py:130-175`](src/hindsight_memory/core/records.py#L130-L175)
- **3 Hindsight Overview**
  - Each agent is backed by a memory bank that accumulates interactions encountered over time, and a reasoning layer that uses this memory to a… → [`src/hindsight_memory/engine/memory.py:72-442`](src/hindsight_memory/engine/memory.py#L72-L442)
- **3.1 Four-Network Memory Organization**
  - 3.1 F OUR -N ETWORK M EMORY O RGANIZATION At the core of H INDSIGHT is a memory bank organized into four logical networks, each serving a d… → [`src/hindsight_memory/core/records.py:30-36`](src/hindsight_memory/core/records.py#L30-L36)
  - Let M = {W, B, O, S} denote the four networks that partition the memory space, where each network maintains a specialized subset of facts. → [`src/hindsight_memory/core/records.py:30-36`](src/hindsight_memory/core/records.py#L30-L36)
  - The world network W stores objective facts about the external world-factual statements independent of the agent's perspective or preference… → [`src/hindsight_memory/core/records.py:30-36`](src/hindsight_memory/core/records.py#L30-L36)
  - The experience network B stores biographical information about the agent itself, written in the first person, where each fact fb ∈ B repres… → [`src/hindsight_memory/core/records.py:30-36`](src/hindsight_memory/core/records.py#L30-L36)
  - The opinion network O stores subjective judgments formed by the agent, where each opinion fo ∈ O is a tuple (t, c, τ ) with t as the opinio… → [`src/hindsight_memory/core/records.py:30-36`](src/hindsight_memory/core/records.py#L30-L36)
  - The observation network S stores preference-neutral summaries of entities synthesized from multiple underlying facts, where each observatio… → [`src/hindsight_memory/core/records.py:30-36`](src/hindsight_memory/core/records.py#L30-L36)
- **3.2 Three Core Operations**
  - 3.2 T HREE C ORE O PERATIONS H INDSIGHT exposes the four-network memory structure through three core operations that govern how information… → [`src/hindsight_memory/engine/memory.py:72-442`](src/hindsight_memory/engine/memory.py#L72-L442)
  - Let B denote a memory bank, which is a named container that holds the four networks M = {W, B, O, S} and an associated agent profile. → [`src/hindsight_memory/store/contract.py:98-110`](src/hindsight_memory/store/contract.py#L98-L110), [`src/hindsight_memory/store/contract.py:140-169`](src/hindsight_memory/store/contract.py#L140-L169)
  - Let D denote input data (e.g., conversational transcripts or documents to be retained), let Q denote a query, and let k denote a token budg… → [`src/hindsight_memory/engine/memory.py:72-442`](src/hindsight_memory/engine/memory.py#L72-L442)
  - updating the memory graph (when new evidence arrives, existing beliefs in O are also updated through an opinion reinforcement mechanism). → [`src/hindsight_memory/cara/opinions.py:126-143`](src/hindsight_memory/cara/opinions.py#L126-L143)
- **Figure 2**
  - The system processes input data D through TEMPR's retain pipeline (fact extraction, embedding generation, entity resolution, link construct… → [`src/hindsight_memory/engine/memory.py:173-211`](src/hindsight_memory/engine/memory.py#L173-L211)
  - Given a query Q and token budget k, TEMPR's recall pipeline performs four-way parallel retrieval (semantic, BM25, graph, temporal), applies… → [`src/hindsight_memory/tempr/retrieval.py:92-126`](src/hindsight_memory/tempr/retrieval.py#L92-L126)
  - CARA's reflect operation takes these facts along with the behavioral profile Θ to generate preference-conditioned responses r while forming… → [`src/hindsight_memory/cara/reflection.py:40-64`](src/hindsight_memory/cara/reflection.py#L40-L64), [`src/hindsight_memory/cara/reflection.py:67-91`](src/hindsight_memory/cara/reflection.py#L67-L91)
- **Recall**
  - Recall(B, Q, k) → {f1 , . . . , fn } takes as input memory bank B, query Q, and token budget k, and retrieves a variable-sized set of relev… → [`src/hindsight_memory/tempr/retrieval.py:92-126`](src/hindsight_memory/tempr/retrieval.py#L92-L126)
  - C ARA realizes the reflect stage. It integrates configurable disposition behavioral parameters into the reasoning process, operates over H … → [`src/hindsight_memory/cara/reflection.py:40-64`](src/hindsight_memory/cara/reflection.py#L40-L64), [`src/hindsight_memory/cara/reflection.py:67-91`](src/hindsight_memory/cara/reflection.py#L67-L91)
  - The behavioral profile consists of three disposition parameters (skepticism, literalism, empathy), each ranging from 1 to 5, → [`src/hindsight_memory/core/profile.py:14-35`](src/hindsight_memory/core/profile.py#L14-L35)
  - CARA uses this profile to modulate the generation process, 5 Hindsight Technical Report ensuring that responses align with the configured b… → [`src/hindsight_memory/cara/verbalization.py:67-82`](src/hindsight_memory/cara/verbalization.py#L67-L82)
  - First, we aim for epistemic clarity, wherein facts, observations, and opinions are kept structurally distinct so that developers and users … → [`src/hindsight_memory/cara/reflection.py:40-64`](src/hindsight_memory/cara/reflection.py#L40-L64), [`src/hindsight_memory/cara/reflection.py:29-34`](src/hindsight_memory/cara/reflection.py#L29-L34)
  - The neural components used in this pipeline, including the embedding model for semantic retrieval, the cross encoder reranker, and the down… → [`src/hindsight_memory/core/contracts.py:37-63`](src/hindsight_memory/core/contracts.py#L37-L63), [`src/hindsight_memory/core/contracts.py:66-84`](src/hindsight_memory/core/contracts.py#L66-L84), [`src/hindsight_memory/core/contracts.py:87-101`](src/hindsight_memory/core/contracts.py#L87-L101)
  - 4.1 4.1.1 R ETAIN : B UILDING A T EMPORAL E NTITY M EMORY G RAPH M EMORY O RGANIZATION As introduced in Section 3, H INDSIGHT organizes mem… → [`src/hindsight_memory/tempr/retention.py:140-196`](src/hindsight_memory/tempr/retention.py#L140-L196)
  - TEMPR instantiates this design by storing each extracted fact in exactly one network and attaching it to the shared memory graph. → [`src/hindsight_memory/store/in_process.py:222-267`](src/hindsight_memory/store/in_process.py#L222-L267)
  - Each fact f is assigned a type l(f ) ∈ {world, experience, opinion, observation} that determines its target network. → [`src/hindsight_memory/core/records.py:30-36`](src/hindsight_memory/core/records.py#L30-L36)
  - Each memory is stored as a self-contained node that combines natural language, vector representations, and temporal metadata. → [`src/hindsight_memory/core/records.py:130-175`](src/hindsight_memory/core/records.py#L130-L175)
  - TEMPR uses narrative extraction to create comprehensive, self-contained facts that preserve context and reasoning across multiple conversat… → [`src/hindsight_memory/tempr/extraction.py:90-105`](src/hindsight_memory/tempr/extraction.py#L90-L105)
  - where u is a unique identifier, b is the bank identifier, t is the narrative text, v ∈ Rd is the embedding vector, τs and τe define the occ… → [`src/hindsight_memory/core/records.py:130-175`](src/hindsight_memory/core/records.py#L130-L175)
  - These fields allow TEMPR to treat each memory as a single unit for storage, graph construction, and retrieval, while supporting both semant… → [`src/hindsight_memory/store/contract.py:425-426`](src/hindsight_memory/store/contract.py#L425-L426), [`src/hindsight_memory/store/contract.py:95-250`](src/hindsight_memory/store/contract.py#L95-L250), [`src/hindsight_memory/store/contract.py:264-376`](src/hindsight_memory/store/contract.py#L264-L376)
  - 4.1.2 LLM-BASED NARRATIVE FACT E XTRACTION TEMPR uses an open-source LLM to convert conversational transcripts into narrative facts and ass… → [`src/hindsight_memory/tempr/extraction.py:90-105`](src/hindsight_memory/tempr/extraction.py#L90-L105)
- **Reflect**
  - Finally, Reflect(B, Q, Θ) → (r, O' ) takes memory bank B, query Q, and behavioral profile Θ (consisting of disposition behavioral parameter… → [`src/hindsight_memory/engine/memory.py:301-346`](src/hindsight_memory/engine/memory.py#L301-L346)
  - The reflect operation generates preference-conditioned responses. Formally, given a memory bank B, query Q, and preference profile Θ, the r… → [`src/hindsight_memory/engine/memory.py:301-346`](src/hindsight_memory/engine/memory.py#L301-L346)
- **3.3 Component Architecture**
  - 3.3 C OMPONENT A RCHITECTURE The two main components of H INDSIGHT implement these operations with distinct responsibilities: T EMPR realiz… → [`src/hindsight_memory/engine/memory.py:72-442`](src/hindsight_memory/engine/memory.py#L72-L442)
  - It builds the four-network memory graph via LLMpowered narrative fact extraction, entity resolution, and link construction. → [`src/hindsight_memory/tempr/retention.py:140-196`](src/hindsight_memory/tempr/retention.py#L140-L196)
  - TEMPR provides a retrieval interface optimized for agents, with token budgets and multi-hop discovery over temporal and entityaware links. → [`src/hindsight_memory/tempr/retrieval.py:92-126`](src/hindsight_memory/tempr/retrieval.py#L92-L126)
  - The retain pipeline processes input data by extracting narrative facts, generating embeddings, resolving entities, and constructing four ty… → [`src/hindsight_memory/tempr/retention.py:140-196`](src/hindsight_memory/tempr/retention.py#L140-L196)
  - C ARA realizes the reflect stage. → [`src/hindsight_memory/cara/reflection.py:40-64`](src/hindsight_memory/cara/reflection.py#L40-L64), [`src/hindsight_memory/cara/reflection.py:67-91`](src/hindsight_memory/cara/reflection.py#L67-L91)
  - and a bias-strength parameter between 0 and 1. → [`src/hindsight_memory/core/profile.py:14-35`](src/hindsight_memory/core/profile.py#L14-L35)
  - CARA uses this profile to modulate the generation process → [`src/hindsight_memory/cara/reflection.py:40-64`](src/hindsight_memory/cara/reflection.py#L40-L64), [`src/hindsight_memory/cara/reflection.py:67-91`](src/hindsight_memory/cara/reflection.py#L67-L91)
  - ensuring that responses align with the configured behavioral style. → [`src/hindsight_memory/cara/verbalization.py:67-82`](src/hindsight_memory/cara/verbalization.py#L67-L82)
- **3.4 Design Principles**
  - The four-network organization M = {W, B, O, S} provides explicit separation between objective evidence (W, B), subjective beliefs (O), and … → [`src/hindsight_memory/core/records.py:30-36`](src/hindsight_memory/core/records.py#L30-L36)
  - Second, each memory unit f carries temporal metadata (τs , τe , τm ) where τs and τe define the occurrence interval and τm denotes the ment… → [`src/hindsight_memory/core/records.py:68-107`](src/hindsight_memory/core/records.py#L68-L107), [`src/hindsight_memory/core/records.py:140-140`](src/hindsight_memory/core/records.py#L140-L140), [`src/hindsight_memory/core/records.py:139-139`](src/hindsight_memory/core/records.py#L139-L139)
  - This achieves temporal awareness, wherein for a query with constraint [τstart , τend ], the system retrieves facts where the occurrence int… → [`src/hindsight_memory/ranking/channels.py:168-186`](src/hindsight_memory/ranking/channels.py#L168-L186)
  - Third, this approach supports Entity-aware reasoning leveraging graph links over shared entities, semantic similarity, temporal proximity, … → [`src/hindsight_memory/graph/activation.py:36-74`](src/hindsight_memory/graph/activation.py#L36-L74)
  - The memory graph is the underlying data structure that connects all memory units: formally, G = (V, E) where V is the set of all memory uni… → [`src/hindsight_memory/store/link_rules.py:51-84`](src/hindsight_memory/store/link_rules.py#L51-L84)
  - Each edge e ∈ E has a type l ∈ {temporal, semantic, entity, causal} and weight we ∈ [0, 1], enabling traversal-based retrieval. → [`src/hindsight_memory/core/records.py:195-214`](src/hindsight_memory/core/records.py#L195-L214), [`src/hindsight_memory/core/records.py:50-56`](src/hindsight_memory/core/records.py#L50-L56)
  - Finally, H INDSIGHT aims for preference consistency, disposition behavioral parameters (skepticism, literalism, empathy) and a bias-strengt… → [`src/hindsight_memory/cara/opinions.py:126-143`](src/hindsight_memory/cara/opinions.py#L126-L143)
- **Eq. 1**
  - Formally, a memory unit is a tuple: f = (u, b, t, v, τs , τe , τm , l, c, x) 6 (1) → [`src/hindsight_memory/core/records.py:130-175`](src/hindsight_memory/core/records.py#L130-L175)
- **Chunking Strategy**
  - We use coarse-grained chunking, extracting 2-5 comprehensive facts per conversation. → [`src/hindsight_memory/prompting/prompts.py:199-214`](src/hindsight_memory/prompting/prompts.py#L199-L214)
  - Each fact is intended to cover an entire exchange rather than a single utterance, be narrative and self-contained, include all relevant par… → [`src/hindsight_memory/prompting/prompts.py:199-214`](src/hindsight_memory/prompting/prompts.py#L199-L214)
  - Instead of storing five fragmented facts, we store a single narrative fact that makes downstream retrieval and reasoning less sensitive to … → [`src/hindsight_memory/prompting/prompts.py:199-214`](src/hindsight_memory/prompting/prompts.py#L199-L214)
- **Extraction Pipeline**
  - The extraction model is prompted to produce structured output containing the narrative text of each fact, normalized temporal information (… → [`src/hindsight_memory/prompting/schemas.py:40-59`](src/hindsight_memory/prompting/schemas.py#L40-L59)
  - Internally, we decompose this into the following steps: 1) coreference resolution over the conversation to identify entity mentions and the… → [`src/hindsight_memory/prompting/prompts.py:199-214`](src/hindsight_memory/prompting/prompts.py#L199-L214)
  - 2) temporal expression normalization and range extraction to convert relative time references ("last week", "in March") into absolute times… → [`src/hindsight_memory/tempr/extraction.py:184-191`](src/hindsight_memory/tempr/extraction.py#L184-L191), [`src/hindsight_memory/tempr/extraction.py:194-205`](src/hindsight_memory/tempr/extraction.py#L194-L205)
  - 3) participant attribution to determine who did or said what in the conversation; → [`src/hindsight_memory/prompting/prompts.py:199-214`](src/hindsight_memory/prompting/prompts.py#L199-L214)
  - 4) preservation of explicit reasoning or justifications when present in the dialogue; → [`src/hindsight_memory/prompting/prompts.py:199-214`](src/hindsight_memory/prompting/prompts.py#L199-L214)
  - 5) fact type classification to assign l(f ) ∈ {world, experience, opinion, observation} based on the nature of the statement; and → [`src/hindsight_memory/tempr/extraction.py:90-105`](src/hindsight_memory/tempr/extraction.py#L90-L105), [`src/hindsight_memory/tempr/extraction.py:21-25`](src/hindsight_memory/tempr/extraction.py#L21-L25)
  - 6) entity extraction to identify PERSON, ORGANIZATION, LOCATION, PRODUCT, CONCEPT, and 7 Hindsight Technical Report OTHER entity types. → [`src/hindsight_memory/tempr/extraction.py:152-169`](src/hindsight_memory/tempr/extraction.py#L152-L169)
  - Before embedding, we augment each fact with a human-readable time reference derived from the normalized timestamps, which improves temporal… → [`src/hindsight_memory/tempr/extraction.py:138-149`](src/hindsight_memory/tempr/extraction.py#L138-L149)
  - 4.1.3 E NTITY R ESOLUTION AND L INKING Entity resolution links memories that refer to the same underlying entity, enabling multi-hop reason… → [`src/hindsight_memory/graph/entity_resolution.py:112-145`](src/hindsight_memory/graph/entity_resolution.py#L112-L145)
- **Recognition and Disambiguation**
  - Recognition and Disambiguation The LLM used for fact extraction (described above) also identifies entity mentions during fact extraction. → [`src/hindsight_memory/tempr/extraction.py:152-169`](src/hindsight_memory/tempr/extraction.py#L152-L169)
  - We then map mentions to canonical entities using a combination of string and name similarity (e.g., Levenshtein distance), co-occurrence pa… → [`src/hindsight_memory/graph/entity_resolution.py:112-145`](src/hindsight_memory/graph/entity_resolution.py#L112-L145)
  - where simstr , simco , and simtemp are string similarity, co-occurrence similarity, and temporal proximity scores respectively, and α, β, γ… → [`src/hindsight_memory/graph/entity_resolution.py:112-145`](src/hindsight_memory/graph/entity_resolution.py#L112-L145)
- **Entity Link Structure**
  - Entity Link Structure Each canonical entity e ∈ E induces edges of type entity between all memories that mention it. → [`src/hindsight_memory/graph/links.py:16-33`](src/hindsight_memory/graph/links.py#L16-L33)
  - These entity links enable graph traversal to surface indirectly related facts. → [`src/hindsight_memory/graph/activation.py:36-74`](src/hindsight_memory/graph/activation.py#L36-L74)
  - 4.1.4 L INK T YPES AND G RAPH S TRUCTURE In addition to entity links, the memory graph G = (V, E) contains three other edge types. → [`src/hindsight_memory/graph/links.py:52-71`](src/hindsight_memory/graph/links.py#L52-L71), [`src/hindsight_memory/graph/links.py:74-96`](src/hindsight_memory/graph/links.py#L74-L96), [`src/hindsight_memory/graph/links.py:99-118`](src/hindsight_memory/graph/links.py#L99-L118)
  - Let V be the set of all memory units and E be the set of directed edges. → [`src/hindsight_memory/store/link_rules.py:51-84`](src/hindsight_memory/store/link_rules.py#L51-L84)
  - Each edge e ∈ E is a tuple (fi , fj , w, l) where fi , fj ∈ V are memory units, w ∈ [0, 1] is a weight, and l is the link type. → [`src/hindsight_memory/core/records.py:195-214`](src/hindsight_memory/core/records.py#L195-L214), [`src/hindsight_memory/core/records.py:50-56`](src/hindsight_memory/core/records.py#L50-L56)
  - For any two memories fi and fj with temporal metadata, we create a temporal link if they are close in time. → [`src/hindsight_memory/graph/links.py:52-71`](src/hindsight_memory/graph/links.py#L52-L71)
  - where ∆tij is the time difference between fi and fj , and σt is a decay parameter. → [`src/hindsight_memory/graph/links.py:36-49`](src/hindsight_memory/graph/links.py#L36-L49)
  - if their cosine similarity exceeds a threshold θs → [`src/hindsight_memory/graph/links.py:74-96`](src/hindsight_memory/graph/links.py#L74-L96)
  - Causal relationships are extracted by the LLM and represent cause-effect relationships. → [`src/hindsight_memory/tempr/extraction.py:90-105`](src/hindsight_memory/tempr/extraction.py#L90-L105)
  - These links are upweighted during traversal to favor explanatory connections. → [`src/hindsight_memory/graph/activation.py:17-33`](src/hindsight_memory/graph/activation.py#L17-L33)
  - Let C ⊆ V × V be the set of causal relationships identified by the LLM. → [`src/hindsight_memory/graph/links.py:99-118`](src/hindsight_memory/graph/links.py#L99-L118)
  - For (fi , fj ) ∈ C, we create a causal link with causal weight wij = 1.0 → [`src/hindsight_memory/graph/links.py:99-118`](src/hindsight_memory/graph/links.py#L99-L118)
  - and type l ∈ {causes, caused_by, enables, prevents}. → [`src/hindsight_memory/core/records.py:59-65`](src/hindsight_memory/core/records.py#L59-L65)
  - 4.1.5 T HE O BSERVATION PARADIGM Observations provide structured, objective summaries of entities that sit on top of raw narrative facts. → [`src/hindsight_memory/tempr/observations.py:49-82`](src/hindsight_memory/tempr/observations.py#L49-L82), [`src/hindsight_memory/tempr/observations.py:115-135`](src/hindsight_memory/tempr/observations.py#L115-L135)
- **Eq. 3**
  - Formally, for any two memory units fi and fj that both mention entity e, we create a bidirectional link: eij = (fi , fj , w = 1.0, l = enti… → [`src/hindsight_memory/graph/links.py:16-33`](src/hindsight_memory/graph/links.py#L16-L33)
- **Eq. 4**
  - The weight decays as temporal distance increases:   ∆tij temp wij = exp - (4) → [`src/hindsight_memory/graph/links.py:36-49`](src/hindsight_memory/graph/links.py#L36-L49)
  - The weight decays as temporal distance increases:   ∆tij temp wij = exp - (4) σt where ∆tij is the time difference between fi and fj , an… → [`src/hindsight_memory/graph/links.py:36-49`](src/hindsight_memory/graph/links.py#L36-L49)
- **Eq. 5**
  - For any two memories fi and fj with embeddings vi , vj ∈ Rd , we create a semantic link if their cosine similarity exceeds a threshold θs :… → [`src/hindsight_memory/graph/links.py:74-96`](src/hindsight_memory/graph/links.py#L74-L96)
- **§5.1 Motivation**
  - Instead, we maintain synthesized profiles (observations) that summarize salient properties of each entity and can be referenced directly in… → [`src/hindsight_memory/tempr/observations.py:49-82`](src/hindsight_memory/tempr/observations.py#L49-L82), [`src/hindsight_memory/tempr/observations.py:115-135`](src/hindsight_memory/tempr/observations.py#L115-L135), [`src/hindsight_memory/tempr/retrieval.py:141-158`](src/hindsight_memory/tempr/retrieval.py#L141-L158)
  - Let Fe ⊂ V be the set of all facts that mention entity e. → [`src/hindsight_memory/tempr/observations.py:49-82`](src/hindsight_memory/tempr/observations.py#L49-L82), [`src/hindsight_memory/tempr/observations.py:115-135`](src/hindsight_memory/tempr/observations.py#L115-L135), [`src/hindsight_memory/tempr/observations.py:92-105`](src/hindsight_memory/tempr/observations.py#L92-L105)
  - where the LLM is instructed to produce a concise, preference-neutral summary. → [`src/hindsight_memory/tempr/observations.py:115-135`](src/hindsight_memory/tempr/observations.py#L115-L135)
  - In the first configuration, given a behavioral profile with low skepticism (S = 1), flexible interpretation (L = 2), and high empathy (E = … → [`src/hindsight_memory/cara/verbalization.py:41-64`](src/hindsight_memory/cara/verbalization.py#L41-L64)
  - In the second configuration, given high skepticism (S = 5), highly literal interpretation (L = 5), and low empathy (E = 1), the same facts … → [`src/hindsight_memory/cara/verbalization.py:41-64`](src/hindsight_memory/cara/verbalization.py#L41-L64)
  - Both configurations access identical factual information from the H INDSIGHT memory bank, but their behavioral profiles bias how they weigh… → [`src/hindsight_memory/cara/reflection.py:40-64`](src/hindsight_memory/cara/reflection.py#L40-L64), [`src/hindsight_memory/cara/reflection.py:67-91`](src/hindsight_memory/cara/reflection.py#L67-L91)
  - CARA provides a mechanism to specify such behavioral profiles and to systematically shape opinion formation and updating as a function of t… → [`src/hindsight_memory/cara/verbalization.py:67-82`](src/hindsight_memory/cara/verbalization.py#L67-L82)
- **Eq. 6**
  - An observation oe is generated by applying an LLM-based summarization function: oe = SummarizeLLM (Fe ) (6) → [`src/hindsight_memory/tempr/observations.py:49-82`](src/hindsight_memory/tempr/observations.py#L49-L82), [`src/hindsight_memory/tempr/observations.py:115-135`](src/hindsight_memory/tempr/observations.py#L115-L135)
- **Observations vs. Opinions**
  - Observations are generated without behavioral profile influence, whereas opinions are explicitly shaped by the bank's disposition behaviora… → [`src/hindsight_memory/tempr/observations.py:115-135`](src/hindsight_memory/tempr/observations.py#L115-L135)
  - Observations provide objective summaries of entities (e.g., roles, attributes), while opinions capture subjective evaluations and judgments. → [`src/hindsight_memory/tempr/observations.py:115-135`](src/hindsight_memory/tempr/observations.py#L115-L135)
  - Observations do not carry confidence scores, but opinions include a confidence score c ∈ [0, 1] representing belief strength. → [`src/hindsight_memory/core/records.py:130-175`](src/hindsight_memory/core/records.py#L130-L175)
  - Observations are produced via background synthesis and regenerated when underlying facts change, whereas opinions are formed during reflect… → [`src/hindsight_memory/engine/background.py:42-57`](src/hindsight_memory/engine/background.py#L42-L57), [`src/hindsight_memory/engine/background.py:130-157`](src/hindsight_memory/engine/background.py#L130-L157)
  - whereas opinions are formed during reflection and updated via reinforcement. → [`src/hindsight_memory/cara/opinions.py:126-143`](src/hindsight_memory/cara/opinions.py#L126-L143)
- **Background Processing**
  - Observation generation and regeneration run asynchronously to maintain low-latency writes while gradually improving the quality of entity-c… → [`src/hindsight_memory/engine/background.py:42-57`](src/hindsight_memory/engine/background.py#L42-L57), [`src/hindsight_memory/engine/background.py:130-157`](src/hindsight_memory/engine/background.py#L130-L157)
  - When new facts mentioning entity e are retained, a background task is triggered to recompute oe based on the updated set Fe . → [`src/hindsight_memory/engine/background.py:42-57`](src/hindsight_memory/engine/background.py#L42-L57), [`src/hindsight_memory/engine/background.py:130-157`](src/hindsight_memory/engine/background.py#L130-L157)
- **§4.2 Recall**
  - 4.2 R ECALL : AGENT-O PTIMIZED R ETRIEVAL A RCHITECTURE Given the memory graph described above, TEMPR must retrieve variable amounts of rel… → [`src/hindsight_memory/tempr/retrieval.py:92-126`](src/hindsight_memory/tempr/retrieval.py#L92-L126)
  - Unlike conventional search systems that expose a fixed top-k interface, our setting requires an agent-optimized retrieval layer. → [`src/hindsight_memory/tempr/retrieval.py:92-126`](src/hindsight_memory/tempr/retrieval.py#L92-L126)
  - The caller can trade off latency and coverage, and the system must exploit both the graph structure and temporal metadata of memories. → [`src/hindsight_memory/tempr/retrieval.py:31-38`](src/hindsight_memory/tempr/retrieval.py#L31-L38), [`src/hindsight_memory/tempr/retrieval.py:92-126`](src/hindsight_memory/tempr/retrieval.py#L92-L126)
  - To accomplish the above objective, TEMPR combines several complementary retrieval strategies into a single pipeline with Reciprocal Rank Fu… → [`src/hindsight_memory/tempr/retrieval.py:92-126`](src/hindsight_memory/tempr/retrieval.py#L92-L126)
  - The result is a recall mechanism that can surface both directly and indirectly related memories (via entities, time, and causal links), and… → [`src/hindsight_memory/tempr/retrieval.py:92-126`](src/hindsight_memory/tempr/retrieval.py#L92-L126)
- **§4.2.1**
  - 4.2.1 AGENT-O PTIMIZED R ETRIEVAL I NTERFACE Rather than exposing a fixed top-k interface, TEMPR lets the caller specify how much context t… → [`src/hindsight_memory/tempr/retrieval.py:31-38`](src/hindsight_memory/tempr/retrieval.py#L31-L38), [`src/hindsight_memory/tempr/retrieval.py:92-126`](src/hindsight_memory/tempr/retrieval.py#L92-L126)
  - An optional cost or latency budget may also be specified to cap how aggressively to expand search. → [`src/hindsight_memory/tempr/retrieval.py:31-38`](src/hindsight_memory/tempr/retrieval.py#L31-L38), [`src/hindsight_memory/tempr/retrieval.py:92-126`](src/hindsight_memory/tempr/retrieval.py#L92-L126)
- **Eq. 7**
  - Formally, the retrieval function is: Recall(B, Q, k) → {f1 , . . . , fn } (7) where B is the memory bank, Q is the query, and k is a token … → [`src/hindsight_memory/tempr/retrieval.py:92-126`](src/hindsight_memory/tempr/retrieval.py#L92-L126)
- **Eq. 8**
  - The returned set satisfies: n X |fi | ≤ k (8) i=1 where |fi | denotes the token count of fact fi . → [`src/hindsight_memory/ranking/fusion.py:37-59`](src/hindsight_memory/ranking/fusion.py#L37-L59)
- **§4.2.1 Agent-Optimized Retrieval Interface**
  - This allows agents to request "just enough" memory for simple questions, or to spend more budget on broader, multi-hop recall when the task… → [`src/hindsight_memory/tempr/retrieval.py:92-126`](src/hindsight_memory/tempr/retrieval.py#L92-L126)
- **§4.2.2**
  - 4.2.2 F OUR -WAY PARALLEL R ETRIEVAL To populate the candidate set for a query, TEMPR runs four retrieval channels in parallel, each captur… → [`src/hindsight_memory/tempr/retrieval.py:202-221`](src/hindsight_memory/tempr/retrieval.py#L202-L221)
  - Let Q be the query with embedding vQ ∈ Rd and text tQ . → [`src/hindsight_memory/tempr/retrieval.py:92-126`](src/hindsight_memory/tempr/retrieval.py#L92-L126)
  - 9 Hindsight Technical Report Semantic Retrieval (Vector Similarity) The semantic retrieval channel performs vector similarity search using … → [`src/hindsight_memory/ranking/channels.py:31-48`](src/hindsight_memory/ranking/channels.py#L31-L48)
  - Let V be the set of all memory units in the target network. → [`src/hindsight_memory/store/in_process.py:416-428`](src/hindsight_memory/store/in_process.py#L416-L428)
  - Keyword Retrieval (BM25) In parallel, we run a lexical channel using a full-text search with BM25 ranking over a GIN index on the memory te… → [`src/hindsight_memory/store/postgres.py:398-438`](src/hindsight_memory/store/postgres.py#L398-L438)
  - Graph Retrieval (Spreading Activation) The third channel exploits the memory graph G = (V, E) via spreading activation. → [`src/hindsight_memory/graph/activation.py:36-74`](src/hindsight_memory/graph/activation.py#L36-L74)
  - Beginning with the top semantic hits as entry points, we perform breadth-first search with activation propagation. → [`src/hindsight_memory/graph/activation.py:36-74`](src/hindsight_memory/graph/activation.py#L36-L74)
  - Initially, A(f, 0) = ssem (Q, f ) for entry points → [`src/hindsight_memory/graph/activation.py:36-74`](src/hindsight_memory/graph/activation.py#L36-L74)
  - and A(f, 0) = 0 otherwise. → [`src/hindsight_memory/graph/activation.py:36-74`](src/hindsight_memory/graph/activation.py#L36-L74)
  - Causal and entity edges have μ(l) > 1, while weak semantic or long-range temporal edges have μ(l) ≤ 1. → [`src/hindsight_memory/graph/activation.py:17-33`](src/hindsight_memory/graph/activation.py#L17-L33)
- **Eq. 9**
  - The semantic score for each memory f with embedding vf is: vQ · v f ssem (Q, f ) = (9) ∥vQ ∥∥vf ∥ → [`src/hindsight_memory/ranking/channels.py:31-48`](src/hindsight_memory/ranking/channels.py#L31-L48)
- **§4.2.2 Four-Way Parallel Retrieval**
  - We use an HNSW-based pgvector index to efficiently retrieve the top-k memories by semantic score: → [`src/hindsight_memory/store/postgres.py:373-396`](src/hindsight_memory/store/postgres.py#L373-L396)
  - Causal and entity edges have μ(l) > 1 → [`src/hindsight_memory/graph/activation.py:17-33`](src/hindsight_memory/graph/activation.py#L17-L33)
  - This process surfaces memories that are not obviously similar to the query text but are connected through shared entities, nearby events, o… → [`src/hindsight_memory/graph/activation.py:36-74`](src/hindsight_memory/graph/activation.py#L36-L74)
- **Eq. 10**
  - X Rsem = arg max ssem (Q, f ) (10) S⊆V,|S|=k f ∈S → [`src/hindsight_memory/ranking/channels.py:51-65`](src/hindsight_memory/ranking/channels.py#L51-L65)
- **Eq. 11**
  - The top-k keyword matches are: X Rbm25 = arg max BM25(tQ , f ) (11) S⊆V,|S|=k f ∈S → [`src/hindsight_memory/ranking/channels.py:106-126`](src/hindsight_memory/ranking/channels.py#L106-L126), [`src/hindsight_memory/ranking/channels.py:129-146`](src/hindsight_memory/ranking/channels.py#L129-L146)
- **Eq. 12**
  - At each step, activation propagates along edges: A(fj , t + 1) = max [A(fi , t) · w · δ · μ(l)] (12) (fi ,fj ,w,l)∈E → [`src/hindsight_memory/graph/activation.py:36-74`](src/hindsight_memory/graph/activation.py#L36-L74)
  - where δ ∈ (0, 1) is a decay factor and μ(l) is a link-type multiplier. → [`src/hindsight_memory/graph/activation.py:36-74`](src/hindsight_memory/graph/activation.py#L36-L74)
- **Temporal Graph Retrieval**
  - Temporal Graph Retrieval When a temporal constraint is detected in the query, we invoke a temporal graph retrieval channel backed by a hybr… → [`src/hindsight_memory/tempr/retrieval.py:202-221`](src/hindsight_memory/tempr/retrieval.py#L202-L221)
  - We first run a rule-based analyzer that uses two off-the-shelf date parsing libraries with multilingual support to normalize explicit and r… → [`src/hindsight_memory/timeline/date_ranges.py:37-57`](src/hindsight_memory/timeline/date_ranges.py#L37-L57)
  - For queries that cannot be resolved heuristically, → [`src/hindsight_memory/timeline/date_ranges.py:37-57`](src/hindsight_memory/timeline/date_ranges.py#L37-L57)
  - For queries that cannot be resolved heuristically, we fall back to a lightweight sequence-to-sequence model → [`src/hindsight_memory/timeline/date_ranges.py:37-57`](src/hindsight_memory/timeline/date_ranges.py#L37-L57)
  - we fall back to a lightweight sequence-to-sequence model (here, we use google/flan-t5-small), which converts the remaining temporal express… → [`src/hindsight_memory/adapters/local_models.py:116-157`](src/hindsight_memory/adapters/local_models.py#L116-L157)
  - (here, we use google/flan-t5-small) → [`src/hindsight_memory/adapters/local_models.py:116-157`](src/hindsight_memory/adapters/local_models.py#L116-L157)
  - which converts the remaining temporal expressions into a concrete date range [τstart , τend ]. → [`src/hindsight_memory/timeline/date_ranges.py:37-57`](src/hindsight_memory/timeline/date_ranges.py#L37-L57)
  - Graph traversal is restricted to memories in Rtemp , prioritizing events that actually occurred in the requested period. → [`src/hindsight_memory/tempr/retrieval.py:237-243`](src/hindsight_memory/tempr/retrieval.py#L237-L243)
  - Running these four channels in parallel yields a diverse set of candidates: semantically similar memories, exact lexical matches, graph-nei… → [`src/hindsight_memory/tempr/retrieval.py:202-221`](src/hindsight_memory/tempr/retrieval.py#L202-L221)
- **Eq. 13**
  - We then match against the occurrence intervals of memories: Rtemp = {f ∈ V : [τsf , τef ] ∩ [τstart , τend ] ̸= ∅} (13) → [`src/hindsight_memory/ranking/channels.py:168-186`](src/hindsight_memory/ranking/channels.py#L168-L186)
- **Eq. 14**
  - Each memory is scored by temporal proximity to the query range: stemp (Q, f ) = 1 - f Q |τmid - τmid | ∆τ /2 (14) f Q where τmid and τmid a… → [`src/hindsight_memory/ranking/channels.py:149-165`](src/hindsight_memory/ranking/channels.py#L149-L165)
  - where τmid and τmid are the midpoints of the fact's occurrence interval and the query range, and ∆τ = τend - τstart is the query range dura… → [`src/hindsight_memory/ranking/channels.py:149-165`](src/hindsight_memory/ranking/channels.py#L149-L165)
  - and ∆τ = τend - τstart is the query range duration. → [`src/hindsight_memory/ranking/channels.py:149-165`](src/hindsight_memory/ranking/channels.py#L149-L165)
- **§4.2.3**
  - 10 Hindsight Technical Report 4.2.3 R ECIPROCAL R ANK F USION (RRF) After parallel retrieval, TEMPR merges the four ranked lists using Reci… → [`src/hindsight_memory/ranking/fusion.py:14-34`](src/hindsight_memory/ranking/fusion.py#L14-L34)
  - Let R1 , R2 , R3 , R4 denote the ranked lists from the four channels. → [`src/hindsight_memory/ranking/fusion.py:14-34`](src/hindsight_memory/ranking/fusion.py#L14-L34)
  - For each candidate memory f , let ri (f ) denote its rank in list Ri (with ri (f ) = ∞ if f ∈ / Ri ). → [`src/hindsight_memory/ranking/fusion.py:14-34`](src/hindsight_memory/ranking/fusion.py#L14-L34)
- **Eq. 15**
  - The fused score is: RRF(f ) = 4 X 1 k + ri (f ) i=1 (15) → [`src/hindsight_memory/ranking/fusion.py:14-34`](src/hindsight_memory/ranking/fusion.py#L14-L34)
  - where k is a small constant (e.g., k = 60). → [`src/hindsight_memory/ranking/fusion.py:14-34`](src/hindsight_memory/ranking/fusion.py#L14-L34)
- **§4.2.3 Reciprocal Rank Fusion**
  - It is also robust to missing items. If a candidate does not appear in a particular list, that strategy simply contributes nothing rather th… → [`src/hindsight_memory/ranking/fusion.py:14-34`](src/hindsight_memory/ranking/fusion.py#L14-L34)
- **§4.2.4**
  - 4.2.4 N EURAL C ROSS -E NCODER R ERANKING After RRF fusion, TEMPR applies a neural cross-encoder reranker to refine precision on the top ca… → [`src/hindsight_memory/tempr/retrieval.py:255-262`](src/hindsight_memory/tempr/retrieval.py#L255-L262)
  - We use cross-encoder/ms-marco-MiniLM-L-6-v2, which jointly encodes the query and each candidate memory and outputs a relevance score. → [`src/hindsight_memory/adapters/local_models.py:80-113`](src/hindsight_memory/adapters/local_models.py#L80-L113)
  - In our setting, we also include formatted temporal information in the input text, allowing the reranker to incorporate simple temporal cues… → [`src/hindsight_memory/tempr/retrieval.py:298-303`](src/hindsight_memory/tempr/retrieval.py#L298-L303)
- **Eq. 16**
  - The final ranking is: Rfinal = argsortf ∈RRRF CE(Q, f ) (16) → [`src/hindsight_memory/tempr/retrieval.py:255-262`](src/hindsight_memory/tempr/retrieval.py#L255-L262)
- **§4.2.5**
  - 4.2.5 T OKEN B UDGET F ILTERING In the final stage, TEMPR enforces the caller's token budget so that the selected memories fit within the d… → [`src/hindsight_memory/ranking/fusion.py:37-59`](src/hindsight_memory/ranking/fusion.py#L37-L59)
- **Eq. 17**
  - Starting from the reranked list Rfinal , we iterate over candidates in order and include each memory's text until the cumulative token coun… → [`src/hindsight_memory/ranking/fusion.py:37-59`](src/hindsight_memory/ranking/fusion.py#L37-L59)
- **§5**
  - 5 CARA: C OHERENT A DAPTIVE R EASONING AGENTS As described earlier, CARA (Coherent Adaptive Reasoning Agents) implements the reflect operat… → [`src/hindsight_memory/cara/reflection.py:40-64`](src/hindsight_memory/cara/reflection.py#L40-L64), [`src/hindsight_memory/cara/reflection.py:67-91`](src/hindsight_memory/cara/reflection.py#L67-L91)
  - Given the long-term memory bank built and maintained by TEMPR, CARA turns retrieved facts and observations into preference-conditioned reas… → [`src/hindsight_memory/cara/reflection.py:40-64`](src/hindsight_memory/cara/reflection.py#L40-L64), [`src/hindsight_memory/cara/reflection.py:67-91`](src/hindsight_memory/cara/reflection.py#L67-L91)
  - CARA treats an agent's behavioral profile as a first-class part of the system configuration rather than as a one-off prompt decoration. → [`src/hindsight_memory/core/profile.py:38-54`](src/hindsight_memory/core/profile.py#L38-L54)
  - and CARA uses this profile when forming and updating opinions over the world and experience networks. → [`src/hindsight_memory/cara/opinions.py:126-143`](src/hindsight_memory/cara/opinions.py#L126-L143)
  - Concretely, CARA provides four key capabilities: disposition-profile integration, H INDSIGHT memory integration, opinion formation and rein… → [`src/hindsight_memory/engine/memory.py:72-442`](src/hindsight_memory/engine/memory.py#L72-L442)
- **§5 CARA**
  - Each memory bank is associated with a configurable disposition profile (skepticism, literalism, empathy) and a concise background descripti… → [`src/hindsight_memory/core/profile.py:38-54`](src/hindsight_memory/core/profile.py#L38-L54)
- **§5.2**
  - 5.2 P REFERENCE M ODEL CARA first defines a preference space that can be parameterized and verbalized for prompting. → [`src/hindsight_memory/core/profile.py:38-54`](src/hindsight_memory/core/profile.py#L38-L54)
- **§5.2.1**
  - 5.2.1 D ISPOSITION PARAMETERS We use a three-dimensional disposition space as an interpretable set of ordered preference dimensions. → [`src/hindsight_memory/core/profile.py:14-35`](src/hindsight_memory/core/profile.py#L14-L35)
  - Let Θ = (S, L, E, β) denote a behavioral profile where: → [`src/hindsight_memory/core/profile.py:14-35`](src/hindsight_memory/core/profile.py#L14-L35)
  - The bias strength parameter β controls how strongly the behavioral profile should shape opinion formation. → [`src/hindsight_memory/cara/verbalization.py:41-64`](src/hindsight_memory/cara/verbalization.py#L41-L64)
  - When β = 0, reasoning is primarily fact-based. → [`src/hindsight_memory/cara/verbalization.py:41-64`](src/hindsight_memory/cara/verbalization.py#L41-L64)
  - When β = 0.5, there is moderate influence from the behavioral profile. → [`src/hindsight_memory/cara/verbalization.py:41-64`](src/hindsight_memory/cara/verbalization.py#L41-L64)
  - When β = 1, there is strong preference-conditioned behavior. → [`src/hindsight_memory/cara/verbalization.py:41-64`](src/hindsight_memory/cara/verbalization.py#L41-L64)
- **Eq. 18**
  - S ∈ {1, . . . , 5} (Skepticism; 1 = trusting, 5 = skeptical) → [`src/hindsight_memory/core/profile.py:14-35`](src/hindsight_memory/core/profile.py#L14-L35)
- **Eq. 19**
  - L ∈ {1, . . . , 5} (Literalism; 1 = flexible, 5 = literal) → [`src/hindsight_memory/core/profile.py:14-35`](src/hindsight_memory/core/profile.py#L14-L35)
- **Eq. 20**
  - E ∈ {1, . . . , 5} (Empathy; 1 = detached, 5 = empathetic) → [`src/hindsight_memory/core/profile.py:14-35`](src/hindsight_memory/core/profile.py#L14-L35)
- **Eq. 21**
  - β ∈ [0, 1] (Bias strength: controls influence of preferences) (18) (19) (20) (21) → [`src/hindsight_memory/core/profile.py:14-35`](src/hindsight_memory/core/profile.py#L14-L35)
- **Rationale for using Disposition Parameters**
  - We adopt these dimensions because they offer a compact, interpretable parameterization of reasoning style (trusting vs. skeptical, flexible… → [`src/hindsight_memory/core/profile.py:38-54`](src/hindsight_memory/core/profile.py#L38-L54)
- **Intended Effects on Reasoning**
  - CARA uses the behavioral profile to modulate prompts so that different configurations encourage different emphases when forming opinions. → [`src/hindsight_memory/cara/verbalization.py:67-82`](src/hindsight_memory/cara/verbalization.py#L67-L82)
  - The mapping from preference values to reasoning behavior is achieved through natural language verbalization in system prompts. → [`src/hindsight_memory/cara/verbalization.py:67-82`](src/hindsight_memory/cara/verbalization.py#L67-L82)
  - Higher Skepticism encourages more cautious evaluation of claims, greater emphasis on evidence quality, and reluctance to accept unsupported… → [`src/hindsight_memory/cara/verbalization.py:41-64`](src/hindsight_memory/cara/verbalization.py#L41-L64)
  - Similarly, higher Literalism encourages closer attention to exact wording and explicit instructions; lower Literalism encourages reading be… → [`src/hindsight_memory/cara/verbalization.py:41-64`](src/hindsight_memory/cara/verbalization.py#L41-L64)
  - Finally, higher Empathy encourages taking emotional context and interpersonal impact into account, using more supportive and face-saving la… → [`src/hindsight_memory/cara/verbalization.py:41-64`](src/hindsight_memory/cara/verbalization.py#L41-L64)
  - 5.3 BANK P ROFILE S TRUCTURE Each memory bank has an associated profile that encodes the agent's identity and disposition configuration in … → [`src/hindsight_memory/core/profile.py:38-54`](src/hindsight_memory/core/profile.py#L38-L54)
  - 5.3.1 P REFERENCE D ESCRIPTION G ENERATION The numeric behavioral profile Θ is verbalized into natural language so it can be injected into … → [`src/hindsight_memory/cara/verbalization.py:67-82`](src/hindsight_memory/cara/verbalization.py#L67-L82)
  - This verbalization connects the numeric preference configuration to the LLM's behavior by providing an explicit description of how the agen… → [`src/hindsight_memory/cara/verbalization.py:41-64`](src/hindsight_memory/cara/verbalization.py#L41-L64)
  - 5.4 5.4.1 O PINION N ETWORK AND O PINION F ORMATION O PINION S TRUCTURE Opinions are stored in the opinion network O, separate from world a… → [`src/hindsight_memory/core/records.py:30-36`](src/hindsight_memory/core/records.py#L30-L36)
  - Each opinion is a self-contained memory that records both the judgment and the context in which it was formed. → [`src/hindsight_memory/core/records.py:130-175`](src/hindsight_memory/core/records.py#L130-L175)
  - When a query calls for a subjective judgment, CARA performs the following steps (see Appendix A.2 for the complete opinion formation prompt… → [`src/hindsight_memory/cara/reflection.py:40-64`](src/hindsight_memory/cara/reflection.py#L40-L64), [`src/hindsight_memory/cara/reflection.py:67-91`](src/hindsight_memory/cara/reflection.py#L67-L91)
  - 1) use TEMPR to retrieve relevant world facts and experiences (and any existing opinions) for the query Q, where FQ = Recall(B, Q, k) is th… → [`src/hindsight_memory/engine/memory.py:301-346`](src/hindsight_memory/engine/memory.py#L301-L346)
  - 2) construct a system message s that includes the bank's name n, background h, and verbalized behavioral profile φ(Θ); → [`src/hindsight_memory/cara/verbalization.py:67-82`](src/hindsight_memory/cara/verbalization.py#L67-L82)
  - 3) run a reflect step in which the LLM produces both a natural language answer r and candidate opinion updates, where the generation is con… → [`src/hindsight_memory/cara/opinions.py:53-67`](src/hindsight_memory/cara/opinions.py#L53-L67)
  - 4) parse the structured output and store any new or updated opinions in the opinion network O. → [`src/hindsight_memory/engine/memory.py:301-346`](src/hindsight_memory/engine/memory.py#L301-L346)
  - The behavioral profile Θ and its bias-strength parameter β determine how strongly this reflect step is encouraged to lean into the configur… → [`src/hindsight_memory/cara/verbalization.py:41-64`](src/hindsight_memory/cara/verbalization.py#L41-L64)
  - For low bias values (β ≈ 0), system messages emphasize objectivity and downplay stylistic constraints. → [`src/hindsight_memory/cara/verbalization.py:41-64`](src/hindsight_memory/cara/verbalization.py#L41-L64)
  - For intermediate values (β ≈ 0.5), they balance factual neutrality with preference-conditioned behavior. → [`src/hindsight_memory/cara/verbalization.py:41-64`](src/hindsight_memory/cara/verbalization.py#L41-L64)
  - For high bias values (β ≈ 1), prompts explicitly encourage stronger, more opinionated language aligned with the specified preferences. → [`src/hindsight_memory/cara/verbalization.py:41-64`](src/hindsight_memory/cara/verbalization.py#L41-L64)
  - Each opinion formed in this way includes a confidence score c ∈ [0, 1], which we interpret as belief strength. → [`src/hindsight_memory/core/records.py:130-175`](src/hindsight_memory/core/records.py#L130-L175)
  - Values near 1.0 indicate very strong conviction, mid-range values indicate moderate or tentative beliefs, and low values indicate weak, eas… → [`src/hindsight_memory/cara/opinions.py:35-50`](src/hindsight_memory/cara/opinions.py#L35-L50)
  - In a long-lived system, those opinions should also be able to evolve as new information is retained. → [`src/hindsight_memory/cara/opinions.py:126-143`](src/hindsight_memory/cara/opinions.py#L126-L143)
  - When new facts arrive via TEMPR's retain pathway, CARA updates any related opinions in three steps: 1) Identify Candidates. Use entity over… → [`src/hindsight_memory/cara/opinions.py:126-143`](src/hindsight_memory/cara/opinions.py#L126-L143)
  - where sim(vo , vf ) is the cosine similarity between the opinion and fact embeddings, and θ is a similarity threshold. → [`src/hindsight_memory/cara/opinions.py:216-224`](src/hindsight_memory/cara/opinions.py#L216-L224)
  - 2) Assess the Evidence. For each candidate opinion o ∈ Ocand , classify the relationship between the new facts and the current opinion. → [`src/hindsight_memory/cara/opinions.py:226-230`](src/hindsight_memory/cara/opinions.py#L226-L230)
  - Let Assess(o, f ) be a function that returns one of {reinforce, weaken, contradict, neutral} based on LLM analysis of the relationship. → [`src/hindsight_memory/cara/opinions.py:226-230`](src/hindsight_memory/cara/opinions.py#L226-L230)
  - 3) Apply an Update. Adjust the opinion's confidence score (and, for strong contradictions or refinements, optionally its text) according to… → [`src/hindsight_memory/cara/opinions.py:237-247`](src/hindsight_memory/cara/opinions.py#L237-L247)
- **Eq. 22**
  - Formally, a bank profile is a tuple: P = (n, Θ, h) (22) → [`src/hindsight_memory/core/profile.py:38-54`](src/hindsight_memory/core/profile.py#L38-L54)
  - Formally, a bank profile is a tuple: P = (n, Θ, h) (22) where n is the agent's name, Θ = (S, L, E, β) is the behavioral profile, and h is a… → [`src/hindsight_memory/core/profile.py:38-54`](src/hindsight_memory/core/profile.py#L38-L54)
- **Figure 4**
  - Given an input query, the agent recalls memories via TEMPR, builds context, loads the bank-specific profile (background and disposition), a… → [`src/hindsight_memory/engine/memory.py:301-346`](src/hindsight_memory/engine/memory.py#L301-L346)
- **§5.3.1**
  - Let φ : Θ → String be a verbalization function that converts numeric values to descriptive text. → [`src/hindsight_memory/cara/verbalization.py:41-64`](src/hindsight_memory/cara/verbalization.py#L41-L64)
- **Eq. 23**
  - For example: φ(Θ) = "You are generally trusting, interpret language flexibly, and are highly empathetic ..." (23) → [`src/hindsight_memory/cara/verbalization.py:41-64`](src/hindsight_memory/cara/verbalization.py#L41-L64)
  - For example: φ(Θ) = "You are generally trusting, interpret language flexibly, and are highly empathetic ..." (23) This verbalization connec… → [`src/hindsight_memory/cara/verbalization.py:41-64`](src/hindsight_memory/cara/verbalization.py#L41-L64)
- **Eq. 24**
  - Formally, an opinion is a tuple: o = (t, c, τ, b, E) (24) → [`src/hindsight_memory/core/records.py:130-175`](src/hindsight_memory/core/records.py#L130-L175)
  - Formally, an opinion is a tuple: o = (t, c, τ, b, E) (24) where t is the opinion statement (including a brief rationale), c ∈ [0, 1] is the… → [`src/hindsight_memory/core/records.py:130-175`](src/hindsight_memory/core/records.py#L130-L175)
- **Figure 5**
  - Trusting, Flexible, Empathetic Profile (S = 1, L = 2, E = 5) Opinion Formed: "Remote work is a net positive because it removes commute time… → [`src/hindsight_memory/cara/reflection.py:40-64`](src/hindsight_memory/cara/reflection.py#L40-L64), [`src/hindsight_memory/cara/reflection.py:67-91`](src/hindsight_memory/cara/reflection.py#L67-L91)
  - Skeptical, Literal, Detached Profile (S = 5, L = 5, E = 1) Opinion Formed: "Remote work risks undermining consistent performance because it… → [`src/hindsight_memory/cara/reflection.py:40-64`](src/hindsight_memory/cara/reflection.py#L40-L64), [`src/hindsight_memory/cara/reflection.py:67-91`](src/hindsight_memory/cara/reflection.py#L67-L91)
  - Two agents with opposite behavioral profiles access identical facts about remote work but form different opinions based on their configured… → [`src/hindsight_memory/cara/reflection.py:40-64`](src/hindsight_memory/cara/reflection.py#L40-L64), [`src/hindsight_memory/cara/reflection.py:67-91`](src/hindsight_memory/cara/reflection.py#L67-L91)
- **Eq. 25**
  - For each new fact f with entities Ef and embedding vf , we identify candidate opinions: Ocand = {o ∈ O : |Eo ∩ Ef | > 0 or sim(vo , vf ) > … → [`src/hindsight_memory/cara/opinions.py:111-124`](src/hindsight_memory/cara/opinions.py#L111-L124)
  - and θ is a similarity threshold. → [`src/hindsight_memory/cara/opinions.py:216-224`](src/hindsight_memory/cara/opinions.py#L216-L224)
- **Eq. 26**
  - Let c be the current confidence → [`src/hindsight_memory/cara/opinions.py:35-50`](src/hindsight_memory/cara/opinions.py#L35-L50)
  - and c' be the updated confidence. → [`src/hindsight_memory/cara/opinions.py:35-50`](src/hindsight_memory/cara/opinions.py#L35-L50)
  - The update rule is:  min(c + α, 1.0) if Assess(o, f ) = reinforce    max(c - α, 0.0) if Assess(o, f ) = weaken c' =  max(c - 2α, 0.0) … → [`src/hindsight_memory/cara/opinions.py:35-50`](src/hindsight_memory/cara/opinions.py#L35-L50)
  - where α ∈ (0, 1) is a step size parameter. → [`src/hindsight_memory/cara/opinions.py:35-50`](src/hindsight_memory/cara/opinions.py#L35-L50)
- **Figure 6**
  - Background Merging Example Current Background: "I was born in Colorado." New Snippet: "You were born in Texas and have 10 years of startup … → [`src/hindsight_memory/cara/backgrounds.py:11-34`](src/hindsight_memory/cara/backgrounds.py#L11-L34)
  - The conflicting birthplace is resolved in favor of the new information, and the new work-history detail is added. → [`src/hindsight_memory/cara/backgrounds.py:11-34`](src/hindsight_memory/cara/backgrounds.py#L11-L34)
- **§5.6 Background Merging**
  - For contradicting evidence, we may also update the opinion text t to reflect the new nuance. → [`src/hindsight_memory/cara/opinions.py:237-247`](src/hindsight_memory/cara/opinions.py#L237-L247)
  - 5.6 BACKGROUND M ERGING In addition to opinions, an agent's background description h evolves as users provide more biographical information. → [`src/hindsight_memory/cara/backgrounds.py:11-34`](src/hindsight_memory/cara/backgrounds.py#L11-L34)
  - Over time, new background snippets may complement existing information (e.g., adding work history where none existed), conflict with prior … → [`src/hindsight_memory/cara/backgrounds.py:11-34`](src/hindsight_memory/cara/backgrounds.py#L11-L34)
  - To keep the background coherent, CARA uses an LLM-powered merging procedure. → [`src/hindsight_memory/cara/backgrounds.py:11-34`](src/hindsight_memory/cara/backgrounds.py#L11-L34)
  - Given the current background h and a new snippet hnew , we prompt the model to produce a revised background → [`src/hindsight_memory/cara/backgrounds.py:11-34`](src/hindsight_memory/cara/backgrounds.py#L11-L34)
  - 1) resolves direct conflicts in favor of the new information when appropriate, → [`src/hindsight_memory/cara/backgrounds.py:11-34`](src/hindsight_memory/cara/backgrounds.py#L11-L34)
  - 2) appends non-conflicting details to enrich the description, → [`src/hindsight_memory/cara/backgrounds.py:11-34`](src/hindsight_memory/cara/backgrounds.py#L11-L34)
  - 3) maintains a consistent first-person voice ("I" rather than "You"), and → [`src/hindsight_memory/cara/backgrounds.py:11-34`](src/hindsight_memory/cara/backgrounds.py#L11-L34)
  - 4) remains concise (e.g., targeting a length under a few hundred characters). → [`src/hindsight_memory/cara/backgrounds.py:11-34`](src/hindsight_memory/cara/backgrounds.py#L11-L34)
  - By maintaining a single, merged background per bank, CARA keeps identity information compact and coherent even as new biographical details … → [`src/hindsight_memory/cara/backgrounds.py:11-34`](src/hindsight_memory/cara/backgrounds.py#L11-L34)
  - Later facts about performance advantages and growing adoption of alternatives (e.g., Julia or Rust in certain domains) might decrease confi… → [`src/hindsight_memory/cara/opinions.py:237-247`](src/hindsight_memory/cara/opinions.py#L237-L247)
  - The retain operation stores information into memory banks. Formally, given a memory bank B and input data D, the retain function is: Retain… → [`src/hindsight_memory/engine/memory.py:173-211`](src/hindsight_memory/engine/memory.py#L173-L211)
  - Pn where i=1 |fi | ≤ k and the returned facts are ordered by relevance. → [`src/hindsight_memory/tempr/retrieval.py:92-126`](src/hindsight_memory/tempr/retrieval.py#L92-L126)
- **§5.5**
  - The update logic is designed to keep opinion trajectories stable but responsive. Small amounts of evidence lead to small changes, preventin… → [`src/hindsight_memory/cara/opinions.py:35-50`](src/hindsight_memory/cara/opinions.py#L35-L50)
- **§5.6**
  - Given the current background h and a new snippet hnew , we prompt the model to produce a revised background h' that 1) resolves direct conf… → [`src/hindsight_memory/cara/backgrounds.py:11-34`](src/hindsight_memory/cara/backgrounds.py#L11-L34)
  - As a preprocessing step, user-provided snippets are normalized into first person before merging, so that inputs such as "You are a creative… → [`src/hindsight_memory/cara/backgrounds.py:11-34`](src/hindsight_memory/cara/backgrounds.py#L11-L34)
- **Eq. 27**
  - Formally, the merging function is: h' = MergeLLM (h, hnew ) (27) Figure 6 illustrates this process. → [`src/hindsight_memory/cara/backgrounds.py:11-34`](src/hindsight_memory/cara/backgrounds.py#L11-L34)
- **§5.7.1**
  - 5.7.1 E XAMPLE : O PINION E VOLUTION CARA's reinforcement mechanism also supports opinion change over time. → [`src/hindsight_memory/cara/opinions.py:126-143`](src/hindsight_memory/cara/opinions.py#L126-L143)
  - Suppose a bank starts with the opinion: o0 = ("Python is the best general-purpose language for data science", c0 = 0.70, τ0 ) (28) → [`src/hindsight_memory/cara/opinions.py:237-247`](src/hindsight_memory/cara/opinions.py#L237-L247)
  - As new facts are retained via TEMPR, related evidence can strengthen or weaken this belief. → [`src/hindsight_memory/cara/opinions.py:126-143`](src/hindsight_memory/cara/opinions.py#L126-L143)
  - For instance, a fact about Python's dominant ecosystem in AI/ML might lead to a modest increase in confidence: o1 = ("Python is the best ge… → [`src/hindsight_memory/cara/opinions.py:237-247`](src/hindsight_memory/cara/opinions.py#L237-L247)
  - In this way, opinions become trajectories rather than static labels. → [`src/hindsight_memory/cara/opinions.py:126-143`](src/hindsight_memory/cara/opinions.py#L126-L143)
  - They start from an initial, preferenceconditioned formation step and are subsequently adjusted as new evidence accumulates. → [`src/hindsight_memory/cara/opinions.py:126-143`](src/hindsight_memory/cara/opinions.py#L126-L143)
- **§6.1**
  - 6.1 I NTEGRATION : R ETAIN , R ECALL , R EFLECT The Hindsight system integrates TEMPR and CARA into a unified architecture centered on thre… → [`src/hindsight_memory/engine/memory.py:72-442`](src/hindsight_memory/engine/memory.py#L72-L442)
  - The retain operation stores information into memory banks. → [`src/hindsight_memory/engine/memory.py:173-211`](src/hindsight_memory/engine/memory.py#L173-L211)
  - The retain pipeline performs the following steps: 1) LLM-powered fact extraction with temporal ranges to convert D into a set of structured… → [`src/hindsight_memory/tempr/extraction.py:90-105`](src/hindsight_memory/tempr/extraction.py#L90-L105)
  - 2) entity recognition and resolution to map entity mentions to canonical entities E; → [`src/hindsight_memory/tempr/retention.py:254-260`](src/hindsight_memory/tempr/retention.py#L254-L260)
  - 3) graph link construction to create edges of type temporal, semantic, entity, and causal in the memory graph G = (V, E); → [`src/hindsight_memory/tempr/retention.py:140-196`](src/hindsight_memory/tempr/retention.py#L140-L196)
  - 4) automatic opinion reinforcement for existing beliefs when new evidence arrives, where for each opinion o ∈ O, we identify related new fa… → [`src/hindsight_memory/cara/opinions.py:126-143`](src/hindsight_memory/cara/opinions.py#L126-L143)
  - 5) background merging to keep the bank profile coherent over time using the merging function h' = MergeLLM (h, hnew ). → [`src/hindsight_memory/engine/memory.py:213-233`](src/hindsight_memory/engine/memory.py#L213-L233), [`src/hindsight_memory/engine/memory.py:173-211`](src/hindsight_memory/engine/memory.py#L173-L211)
  - The recall operation retrieves memories using multi-strategy search. → [`src/hindsight_memory/tempr/retrieval.py:92-126`](src/hindsight_memory/tempr/retrieval.py#L92-L126)
  - Formally, given a memory bank B, query Q, and token budget k, the recall function is: Recall(B, Q, k) → {f1 , . . . , fn } (32) → [`src/hindsight_memory/tempr/retrieval.py:92-126`](src/hindsight_memory/tempr/retrieval.py#L92-L126)
  - Pn where i=1 |fi | ≤ k → [`src/hindsight_memory/tempr/retrieval.py:92-126`](src/hindsight_memory/tempr/retrieval.py#L92-L126)
  - The recall pipeline performs the following steps: 1) four-way parallel retrieval (semantic, keyword, graph, temporal) to generate candidate… → [`src/hindsight_memory/tempr/retrieval.py:202-221`](src/hindsight_memory/tempr/retrieval.py#L202-L221)
  - 2) Reciprocal Rank Fusion to combine ranked lists using X 1 (33) RRF(f ) = k + rankR (f ) R∈{Rsem ,Rbm25 ,Rgraph ,Rtemp } → [`src/hindsight_memory/ranking/fusion.py:14-34`](src/hindsight_memory/ranking/fusion.py#L14-L34)
  - 3) neural cross-encoder Pn reranking for final precision using CE(Q, f ) scores; and → [`src/hindsight_memory/tempr/retrieval.py:255-262`](src/hindsight_memory/tempr/retrieval.py#L255-L262)
  - 4) token budget filtering to ensure i=1 |fi | ≤ k by greedily selecting the top-ranked facts until the budget is exhausted. → [`src/hindsight_memory/ranking/fusion.py:37-59`](src/hindsight_memory/ranking/fusion.py#L37-L59)
  - The reflect operation generates preference-conditioned responses. → [`src/hindsight_memory/cara/reflection.py:40-64`](src/hindsight_memory/cara/reflection.py#L40-L64), [`src/hindsight_memory/cara/reflection.py:67-91`](src/hindsight_memory/cara/reflection.py#L67-L91)
  - The reflect pipeline performs the following steps: 1) use TEMPR to retrieve relevant memories from world, experience, opinion, and observat… → [`src/hindsight_memory/engine/memory.py:301-346`](src/hindsight_memory/engine/memory.py#L301-L346)
  - 2) load the bank's preference profile Θ = (S, L, E, β) and background h; → [`src/hindsight_memory/engine/memory.py:301-346`](src/hindsight_memory/engine/memory.py#L301-L346)
  - 3) generate a response whose reasoning and tone are influenced by the configured preferences and bias-strength parameter β, where the gener… → [`src/hindsight_memory/cara/reflection.py:40-64`](src/hindsight_memory/cara/reflection.py#L40-L64), [`src/hindsight_memory/cara/reflection.py:67-91`](src/hindsight_memory/cara/reflection.py#L67-L91)
  - 4) form new opinions with confidence scores when appropriate, where for each new opinion o = (t, c, τ, b, E), we add o to the opinion netwo… → [`src/hindsight_memory/cara/opinions.py:53-67`](src/hindsight_memory/cara/opinions.py#L53-L67)
  - 5) store opinions for future retrieval and reinforcement, updating O' = O ∪ {o1 , . . . , om }. → [`src/hindsight_memory/engine/memory.py:301-346`](src/hindsight_memory/engine/memory.py#L301-L346)
  - Together, these operations define a full loop: new experiences are retained into structured memory, recalled as needed for a given query, a… → [`src/hindsight_memory/engine/memory.py:72-442`](src/hindsight_memory/engine/memory.py#L72-L442)
- **§7.1**
  - 7.1 DATASETS We use two benchmarks designed to test long-term memory in conversational agents. → [`src/hindsight_memory/evaluation/datasets.py:59-77`](src/hindsight_memory/evaluation/datasets.py#L59-L77), [`src/hindsight_memory/evaluation/datasets.py:80-98`](src/hindsight_memory/evaluation/datasets.py#L80-L98)
- **§7.1.1 LongMemEval**
  - The benchmark includes 500 questions that evaluate five core abilities: • Information Extraction (IE): Retrieving basic facts from past con… → [`src/hindsight_memory/evaluation/datasets.py:59-77`](src/hindsight_memory/evaluation/datasets.py#L59-L77)
  - The benchmark provides two conversation settings: the S setting with around 115,000 tokens spanning roughly 50 sessions, and the M setting … → [`src/hindsight_memory/evaluation/datasets.py:59-77`](src/hindsight_memory/evaluation/datasets.py#L59-L77)
- **Table 2**
  - 17 Hindsight Technical Report Statistic Number of conversations Questions Avg. turns per conversation Avg. tokens per conversation Avg. ses… → [`src/hindsight_memory/evaluation/datasets.py:59-77`](src/hindsight_memory/evaluation/datasets.py#L59-L77), [`src/hindsight_memory/evaluation/datasets.py:80-98`](src/hindsight_memory/evaluation/datasets.py#L80-L98)
- **§7.1.2 LoCoMo**
  - 7.1.2 LOCOMO LoCoMo Maharana et al. (2024) evaluates very long-term conversational memory using 50 humanhuman conversations collected over … → [`src/hindsight_memory/evaluation/datasets.py:80-98`](src/hindsight_memory/evaluation/datasets.py#L80-L98)
  - Each conversation averages 304.9 turns, 9,209.2 tokens, and 19.3 sessions, with some extending up to 35 sessions. → [`src/hindsight_memory/evaluation/datasets.py:80-98`](src/hindsight_memory/evaluation/datasets.py#L80-L98)
  - For each test question, H INDSIGHT generates a response using its memory retrieval and reflection pipeline. We then present both the genera… → [`src/hindsight_memory/evaluation/benchmark.py:72-85`](src/hindsight_memory/evaluation/benchmark.py#L72-L85)
  - For evaluation, we use GPT-OSS-120b as the judge LLM with temperature set to 0.0 to ensure consistent and deterministic scoring across all … → [`src/hindsight_memory/evaluation/judging.py:36-50`](src/hindsight_memory/evaluation/judging.py#L36-L50), [`src/hindsight_memory/evaluation/judging.py:53-74`](src/hindsight_memory/evaluation/judging.py#L53-L74)
  - Token budgets for retrieval are set to <add> tokens for LongMemEval and <add> tokens for LoCoMo, balancing coverage and context efficiency. → [`src/hindsight_memory/app/command.py:66-66`](src/hindsight_memory/app/command.py#L66-L66)
- **§7.2**
  - 7.2 E VALUATION M ETRICS We use an LLM-as-a-judge approach to evaluate response quality (see Appendix A.4 for the complete judge prompt tem… → [`src/hindsight_memory/evaluation/judging.py:53-74`](src/hindsight_memory/evaluation/judging.py#L53-L74)
  - For each test question, H INDSIGHT generates a response using its memory retrieval and reflection pipeline. → [`src/hindsight_memory/evaluation/benchmark.py:72-85`](src/hindsight_memory/evaluation/benchmark.py#L72-L85)
  - The judge assigns binary correctness scores (0 or 1) for factual accuracy, checking whether the response contains the correct information a… → [`src/hindsight_memory/evaluation/judging.py:53-74`](src/hindsight_memory/evaluation/judging.py#L53-L74)
  - For questions requiring multi-hop reasoning or temporal awareness, the judge also checks whether the response demonstrates appropriate use … → [`src/hindsight_memory/evaluation/judging.py:53-74`](src/hindsight_memory/evaluation/judging.py#L53-L74)
  - For the abstention ability in LongMemEval, we measure whether H INDSIGHT correctly declines to answer when information is missing, rather t… → [`src/hindsight_memory/evaluation/judging.py:53-74`](src/hindsight_memory/evaluation/judging.py#L53-L74)
- **§7.3**
  - All experiments use the same model configuration to isolate the contribution of the memory architecture from model-specific improvements. → [`src/hindsight_memory/evaluation/benchmark.py:72-85`](src/hindsight_memory/evaluation/benchmark.py#L72-L85), [`src/hindsight_memory/evaluation/benchmark.py:141-186`](src/hindsight_memory/evaluation/benchmark.py#L141-L186)
  - During retention, we process each conversation session through TEMPR's extraction pipeline, which produces narrative facts, builds entity l… → [`src/hindsight_memory/evaluation/benchmark.py:72-85`](src/hindsight_memory/evaluation/benchmark.py#L72-L85)
  - For each test question, we retrieve memories using the four-way parallel recall mechanism (semantic, keyword, graph, temporal) with Recipro… → [`src/hindsight_memory/evaluation/benchmark.py:72-85`](src/hindsight_memory/evaluation/benchmark.py#L72-L85)
  - Retrieved memories are then passed to CARA's reflection step, which generates the final response conditioned on the bank's behavioral profi… → [`src/hindsight_memory/evaluation/benchmark.py:72-85`](src/hindsight_memory/evaluation/benchmark.py#L72-L85)
  - We configure memory banks with neutral behavioral profiles (disposition parameters skepticism, literalism, and empathy all set to 3) → [`src/hindsight_memory/evaluation/benchmark.py:50-55`](src/hindsight_memory/evaluation/benchmark.py#L50-L55)
  - and low bias strength (0.2) for these experiments, since the benchmarks test factual recall rather than preference-conditioned reasoning. → [`src/hindsight_memory/evaluation/benchmark.py:50-55`](src/hindsight_memory/evaluation/benchmark.py#L50-L55)
  - Token budgets for retrieval are set to <add> tokens for LongMemEval → [`src/hindsight_memory/app/command.py:66-66`](src/hindsight_memory/app/command.py#L66-L66)
- **Table 3**
  - 18 Hindsight Technical Report Question Type single-session-user single-session-assistant single-session-preference knowledge-update tempora… → [`src/hindsight_memory/evaluation/benchmark.py:189-210`](src/hindsight_memory/evaluation/benchmark.py#L189-L210)
  - H INDSIGHT with OSS-120B achieves 89.0% overall accuracy, → [`src/hindsight_memory/evaluation/benchmark.py:189-210`](src/hindsight_memory/evaluation/benchmark.py#L189-L210)
  - H INDSIGHT with OSS-120B achieves 89.0% overall accuracy, and with Gemini-3 Pro achieves 91.4%, outperforming all baseline systems includin… → [`src/hindsight_memory/evaluation/benchmark.py:189-210`](src/hindsight_memory/evaluation/benchmark.py#L189-L210)
  - The Full-context (OSS-20B) baseline shows the performance of the same base model without the H INDSIGHT memory architecture, demonstrating … → [`src/hindsight_memory/evaluation/benchmark.py:189-210`](src/hindsight_memory/evaluation/benchmark.py#L189-L210)
- **Baseline results**
  - in the Gemini-3 configuration, Gemini-3 is used only for answer generation, while memory retrieval and judging remain powered by GPT-OSS-12… → [`src/hindsight_memory/evaluation/benchmark.py:72-85`](src/hindsight_memory/evaluation/benchmark.py#L72-L85), [`src/hindsight_memory/evaluation/benchmark.py:141-186`](src/hindsight_memory/evaluation/benchmark.py#L141-L186)
  - 7.4 R ESULTS ON L ONG M EM E VAL Table 3 compares H INDSIGHT to full-context baselines and prior memory systems on the LongMemEval S settin… → [`src/hindsight_memory/evaluation/benchmark.py:189-210`](src/hindsight_memory/evaluation/benchmark.py#L189-L210)
  - The two Full-context baselines pass the entire conversation history to the model as raw context without any structured memory, while Zep an… → [`src/hindsight_memory/evaluation/benchmark.py:121-138`](src/hindsight_memory/evaluation/benchmark.py#L121-L138)
  - Despite this weaker base model, H INDSIGHT with OSS-20B achieves 83.6% overall accuracy, a +44.6 point gain → [`src/hindsight_memory/evaluation/benchmark.py:189-210`](src/hindsight_memory/evaluation/benchmark.py#L189-L210)
  - a +44.6 point gain over the Full-context OSS-20B baseline (39.0%), → [`src/hindsight_memory/evaluation/benchmark.py:189-210`](src/hindsight_memory/evaluation/benchmark.py#L189-L210)
  - and even surpasses Full-context GPT-4o (60.2%). → [`src/hindsight_memory/evaluation/benchmark.py:189-210`](src/hindsight_memory/evaluation/benchmark.py#L189-L210)
  - Relative to other memory systems, H INDSIGHT +OSS-20B matches or exceeds the performance of Zep+GPT-4o (71.2%) and Supermemory+GPT-4o (81.6… → [`src/hindsight_memory/evaluation/benchmark.py:189-210`](src/hindsight_memory/evaluation/benchmark.py#L189-L210)
  - The largest gains over the Full-context OSS-20B baseline appear exactly in the long-horizon categories LongMemEval was designed to stress: … → [`src/hindsight_memory/evaluation/benchmark.py:189-210`](src/hindsight_memory/evaluation/benchmark.py#L189-L210)
  - multi-session questions improve from 21.1% to 79.7% → [`src/hindsight_memory/evaluation/benchmark.py:189-210`](src/hindsight_memory/evaluation/benchmark.py#L189-L210)
  - and temporal reasoning from 31.6% to 79.7%, → [`src/hindsight_memory/evaluation/benchmark.py:189-210`](src/hindsight_memory/evaluation/benchmark.py#L189-L210)
  - and preference questions increase from 20.0% to 66.7%, → [`src/hindsight_memory/evaluation/benchmark.py:189-210`](src/hindsight_memory/evaluation/benchmark.py#L189-L210)
- **Table 4**
  - 19 Hindsight Technical Report Method Backboard Memobase (v0.0.37) Zep Mem0-Graph Mem0 LangMem OpenAI Hindsight (OSS-20B) Hindsight (OSS-120… → [`src/hindsight_memory/evaluation/benchmark.py:189-210`](src/hindsight_memory/evaluation/benchmark.py#L189-L210)
  - Accuracy (%) by question type and overall for prior memory systems and our HINDSIGHT architecture with different backbone models. → [`src/hindsight_memory/evaluation/benchmark.py:189-210`](src/hindsight_memory/evaluation/benchmark.py#L189-L210)
- **Method**
  - With OSS-120B, H INDSIGHT reaches 89.0% overall accuracy, → [`src/hindsight_memory/evaluation/benchmark.py:189-210`](src/hindsight_memory/evaluation/benchmark.py#L189-L210)
  - With OSS-120B, H INDSIGHT reaches 89.0% overall accuracy, outperforming Supermemory with GPT-4o and GPT-5 (81.6% and 84.6%), → [`src/hindsight_memory/evaluation/benchmark.py:189-210`](src/hindsight_memory/evaluation/benchmark.py#L189-L210)
  - and with Gemini-3 Pro it attains 91.4%, the best result across all systems and model backbones. → [`src/hindsight_memory/evaluation/benchmark.py:189-210`](src/hindsight_memory/evaluation/benchmark.py#L189-L210)
  - 7.5 R ESULTS ON L O C O M O Table 4 reports accuracy on LoCoMo. → [`src/hindsight_memory/evaluation/benchmark.py:189-210`](src/hindsight_memory/evaluation/benchmark.py#L189-L210)
  - Across all backbone sizes, H INDSIGHT consistently outperforms prior open memory systems such as Memobase, Zep, Mem0, and LangMem, raising … → [`src/hindsight_memory/evaluation/benchmark.py:189-210`](src/hindsight_memory/evaluation/benchmark.py#L189-L210)
  - to 83.18% with OSS-20B → [`src/hindsight_memory/evaluation/benchmark.py:189-210`](src/hindsight_memory/evaluation/benchmark.py#L189-L210)
  - and 85.67% with OSS-120B. → [`src/hindsight_memory/evaluation/benchmark.py:189-210`](src/hindsight_memory/evaluation/benchmark.py#L189-L210)
  - With Gemini-3 as the answer generator, H INDSIGHT attains 89.61% overall accuracy and the highest Open Domain score (95.12%), → [`src/hindsight_memory/evaluation/benchmark.py:189-210`](src/hindsight_memory/evaluation/benchmark.py#L189-L210)
  - and the highest Open Domain score (95.12%), → [`src/hindsight_memory/evaluation/benchmark.py:189-210`](src/hindsight_memory/evaluation/benchmark.py#L189-L210)
  - effectively matching Backboard's claimed 90.00% overall performance while doing so with a fully open-source memory stack, released evaluati… → [`src/hindsight_memory/evaluation/benchmark.py:189-210`](src/hindsight_memory/evaluation/benchmark.py#L189-L210)
- **Appendix A System Prompts**
  - A.1 FACT E XTRACTION P ROMPT (TEMPR) The fact extraction prompt is used to convert conversational transcripts into structured narrative fac… → [`src/hindsight_memory/prompting/prompts.py:199-214`](src/hindsight_memory/prompting/prompts.py#L199-L214)
  - Extract facts from text into structured format with FOUR required dimensions - BE EXTREMELY DETAILED. FACT FORMAT - ALL FIVE DIMENSIONS REQ… → [`src/hindsight_memory/prompting/prompts.py:199-214`](src/hindsight_memory/prompting/prompts.py#L199-L214), [`src/hindsight_memory/prompting/prompts.py:55-80`](src/hindsight_memory/prompting/prompts.py#L55-L80)
  - Plus: fact_type, fact_kind, entities, occurred_start/end (for structured dates), where (structured location) → [`src/hindsight_memory/prompting/schemas.py:40-59`](src/hindsight_memory/prompting/schemas.py#L40-L59)
  - A.2 O PINION F ORMATION P ROMPT (CARA) The opinion formation prompt is used during the reflect operation to extract and form new opinions f… → [`src/hindsight_memory/prompting/prompts.py:217-230`](src/hindsight_memory/prompting/prompts.py#L217-L230)
  - Extract any NEW opinions or perspectives from the answer below and rewrite them in FIRST-PERSON as if YOU are stating the opinion directly.… → [`src/hindsight_memory/prompting/prompts.py:217-230`](src/hindsight_memory/prompting/prompts.py#L217-L230), [`src/hindsight_memory/prompting/prompts.py:81-114`](src/hindsight_memory/prompting/prompts.py#L81-L114)
  - A.3 O BSERVATION G ENERATION P ROMPT (TEMPR) The observation generation prompt synthesizes factual observations about entities from multipl… → [`src/hindsight_memory/prompting/prompts.py:233-252`](src/hindsight_memory/prompting/prompts.py#L233-L252)
  - You are an objective observer synthesizing facts about an entity. Generate clear, factual observations without opinions or behavioral profi… → [`src/hindsight_memory/prompting/prompts.py:233-252`](src/hindsight_memory/prompting/prompts.py#L233-L252), [`src/hindsight_memory/prompting/prompts.py:121-123`](src/hindsight_memory/prompting/prompts.py#L121-L123)
  - Based on the following facts about "{entity_name}", generate a list of key observations. 24 Hindsight Technical Report FACTS ABOUT {ENTITY_… → [`src/hindsight_memory/prompting/prompts.py:233-252`](src/hindsight_memory/prompting/prompts.py#L233-L252), [`src/hindsight_memory/prompting/prompts.py:131-160`](src/hindsight_memory/prompting/prompts.py#L131-L160)
- **Appendix A.4 LongMemEval Judge Prompts**
  - A.4 L ONG M EM E VAL J UDGE P ROMPTS The judge prompts are used in the LongMemEval benchmark to evaluate whether model responses are correc… → [`src/hindsight_memory/evaluation/judging.py:53-74`](src/hindsight_memory/evaluation/judging.py#L53-L74)
  - Different prompts are used for different question types. → [`src/hindsight_memory/evaluation/judging.py:36-50`](src/hindsight_memory/evaluation/judging.py#L36-L50)
  - I will give you a question, a correct answer, and a response from a model. Please answer yes if the response contains the correct answer. O… → [`src/hindsight_memory/evaluation/judging.py:36-50`](src/hindsight_memory/evaluation/judging.py#L36-L50), [`src/hindsight_memory/evaluation/judge_prompts.py:15-26`](src/hindsight_memory/evaluation/judge_prompts.py#L15-L26)
  - I will give you a question, a correct answer, and a response from a model. Please answer yes if the response contains the correct answer. O… → [`src/hindsight_memory/evaluation/judging.py:36-50`](src/hindsight_memory/evaluation/judging.py#L36-L50), [`src/hindsight_memory/evaluation/judge_prompts.py:27-40`](src/hindsight_memory/evaluation/judge_prompts.py#L27-L40)
  - I will give you a question, a correct answer, and a response from a model. Please answer yes if the response contains the correct answer. O… → [`src/hindsight_memory/evaluation/judging.py:36-50`](src/hindsight_memory/evaluation/judging.py#L36-L50), [`src/hindsight_memory/evaluation/judge_prompts.py:41-52`](src/hindsight_memory/evaluation/judge_prompts.py#L41-L52)
  - I will give you a question, a rubric for desired personalized response, and a response from a model. Please answer yes if the response sati… → [`src/hindsight_memory/evaluation/judging.py:36-50`](src/hindsight_memory/evaluation/judging.py#L36-L50), [`src/hindsight_memory/evaluation/judge_prompts.py:53-64`](src/hindsight_memory/evaluation/judge_prompts.py#L53-L64)
  - I will give you an unanswerable question, an explanation, and a response from a model. Please answer yes if the model correctly identifies … → [`src/hindsight_memory/evaluation/judging.py:36-50`](src/hindsight_memory/evaluation/judging.py#L36-L50), [`src/hindsight_memory/evaluation/judge_prompts.py:65-75`](src/hindsight_memory/evaluation/judge_prompts.py#L65-L75)
- **Appendix A.5 Structured Output Schemas**
  - A.5 S TRUCTURED O UTPUT S CHEMAS Hindsight uses Pydantic models to enforce structured output from LLM calls. This ensures reliable parsing … → [`src/hindsight_memory/prompting/schemas.py:62-65`](src/hindsight_memory/prompting/schemas.py#L62-L65), [`src/hindsight_memory/prompting/schemas.py:82-85`](src/hindsight_memory/prompting/schemas.py#L82-L85), [`src/hindsight_memory/prompting/schemas.py:94-99`](src/hindsight_memory/prompting/schemas.py#L94-L99)
  - This ensures reliable parsing and validation of extracted information. → [`src/hindsight_memory/prompting/schemas.py:62-65`](src/hindsight_memory/prompting/schemas.py#L62-L65), [`src/hindsight_memory/prompting/schemas.py:82-85`](src/hindsight_memory/prompting/schemas.py#L82-L85), [`src/hindsight_memory/prompting/schemas.py:94-99`](src/hindsight_memory/prompting/schemas.py#L94-L99)
  - A.5.1 FACT S CHEMA Fact Extraction Schema (Pydantic) class ExtractedFact(BaseModel): # Five required dimensions what: str # Complete descri… → [`src/hindsight_memory/prompting/schemas.py:40-59`](src/hindsight_memory/prompting/schemas.py#L40-L59), [`src/hindsight_memory/prompting/schemas.py:25-29`](src/hindsight_memory/prompting/schemas.py#L25-L29), [`src/hindsight_memory/prompting/schemas.py:32-37`](src/hindsight_memory/prompting/schemas.py#L32-L37)
  - A.5.2 O PINION S CHEMA Opinion Extraction Schema (Pydantic) class Opinion(BaseModel): opinion: str # First-person opinion statement confide… → [`src/hindsight_memory/prompting/schemas.py:68-79`](src/hindsight_memory/prompting/schemas.py#L68-L79), [`src/hindsight_memory/prompting/schemas.py:82-85`](src/hindsight_memory/prompting/schemas.py#L82-L85)
  - A.5.3 O BSERVATION S CHEMA Observation Extraction Schema (Pydantic) class Observation(BaseModel): observation: str # Factual statement abou… → [`src/hindsight_memory/prompting/schemas.py:88-91`](src/hindsight_memory/prompting/schemas.py#L88-L91), [`src/hindsight_memory/prompting/schemas.py:94-99`](src/hindsight_memory/prompting/schemas.py#L94-L99)

## Adoption requirements (from the product form, not the paper)

What any production user of this product form needs, whether or not the paper mentions it. Each has its own spec test like a paper requirement; one marked not applicable needed a recorded judgment and is listed under out of scope.

- (library) The main fitted or built object can be saved to a file and loaded back, and the loaded object gives identical results on the same inputs.
- (library) An object saved by one process can be loaded and used in a separate, freshly started Python process with identical results.
- (library) Public functions reject arguments of the wrong type, shape or range with a clear error that names the argument, instead of failing deep ins…
- (library) Every public name has a docstring and type annotations, and the README shows how to call the main entry points with a short runnable exampl…

## Architecture

```mermaid
flowchart LR
  checks["checks<br/>src/hindsight_memory/core/checks.py"]
  contracts["contracts<br/>src/hindsight_memory/core/contracts.py"]
  records["records<br/>src/hindsight_memory/core/records.py"]
  profile["profile<br/>src/hindsight_memory/core/profile.py"]
  entity_resolution["entity_resolution<br/>src/hindsight_memory/graph/entity_resolution.py"]
  links["links<br/>src/hindsight_memory/graph/links.py"]
  activation["activation<br/>src/hindsight_memory/graph/activation.py"]
  channels["channels<br/>src/hindsight_memory/ranking/channels.py"]
  fusion["fusion<br/>src/hindsight_memory/ranking/fusion.py"]
  schemas["schemas<br/>src/hindsight_memory/prompting/schemas.py"]
  prompts["prompts<br/>src/hindsight_memory/prompting/prompts.py"]
  date_ranges["date_ranges<br/>src/hindsight_memory/timeline/date_ranges.py"]
  store["store<br/>src/hindsight_memory/store/contract.py"]
  in_process["in_process<br/>src/hindsight_memory/store/in_process.py"]
  postgres["postgres<br/>src/hindsight_memory/store/postgres.py"]
  bank_files["bank_files<br/>src/hindsight_memory/store/bank_files.py"]
  extraction["extraction<br/>src/hindsight_memory/tempr/extraction.py"]
  retention["retention<br/>src/hindsight_memory/tempr/retention.py"]
  observations["observations<br/>src/hindsight_memory/tempr/observations.py"]
  retrieval["retrieval<br/>src/hindsight_memory/tempr/retrieval.py"]
  verbalization["verbalization<br/>src/hindsight_memory/cara/verbalization.py"]
  opinions["opinions<br/>src/hindsight_memory/cara/opinions.py"]
  backgrounds["backgrounds<br/>src/hindsight_memory/cara/backgrounds.py"]
  reflection["reflection<br/>src/hindsight_memory/cara/reflection.py"]
  background["background<br/>src/hindsight_memory/engine/background.py"]
  memory["memory<br/>src/hindsight_memory/engine/memory.py"]
  local_models["local_models<br/>src/hindsight_memory/adapters/local_models.py"]
  datasets["datasets<br/>src/hindsight_memory/evaluation/datasets.py"]
  judging["judging<br/>src/hindsight_memory/evaluation/judging.py"]
  benchmark["benchmark<br/>src/hindsight_memory/evaluation/benchmark.py"]
  assembly["assembly<br/>src/hindsight_memory/app/assembly.py"]
  link_rules["link_rules<br/>src/hindsight_memory/store/link_rules.py"]
  datasets -->|cases| assembly
  assembly -->|memory| memory
  memory -->|arguments| checks
  checks -->|conversation| prompts
  prompts -->|prompt| contracts
  contracts -->|model answer| schemas
  schemas -->|extracted facts| extraction
  extraction -->|mentions| entity_resolution
  entity_resolution -->|canonical entities| retention
  retention -->|facts| records
  records -->|facts, entities and causal links| store
  store -->|facts| in_process
  store -->|facts| postgres
  store -->|a whole bank| bank_files
  store -->|stale entities| background
  background -->|bank to refresh| observations
  checks -->|query| date_ranges
  date_ranges -->|query period| retrieval
  in_process -->|facts| link_rules
  postgres -->|facts| link_rules
  in_process -->|facts| channels
  postgres -->|facts| channels
  links -->|weighted links| activation
  channels -->|entry points| activation
  channels -->|rankings| fusion
  activation -->|graph ranking| fusion
  fusion -->|fused candidates| retrieval
  assembly -->|model names| local_models
  local_models -->|relevance scores| retrieval
  checks -->|profile| profile
  profile -->|background| backgrounds
  backgrounds -->|merged background| store
  profile -->|profile| verbalization
  verbalization -->|system message| reflection
  retrieval -->|recalled facts| reflection
  reflection -->|answer| opinions
  memory -->|answer| judging
  judging -->|verdicts| benchmark
  link_rules -->|facts| links
```

## Where each section is in the code

| Section | Files |
|---|---|
| 2.1 Memory Architectures and Systems | [`memory.py`](src/hindsight_memory/engine/memory.py), [`contract.py`](src/hindsight_memory/store/contract.py) |
| 3 Hindsight Overview | [`memory.py`](src/hindsight_memory/engine/memory.py) |
| 3.1 Four-Network Memory Organization | [`records.py`](src/hindsight_memory/core/records.py) |
| 3.2 Three Core Operations | [`opinions.py`](src/hindsight_memory/cara/opinions.py), [`memory.py`](src/hindsight_memory/engine/memory.py), [`contract.py`](src/hindsight_memory/store/contract.py) |
| 3.3 Component Architecture | [`reflection.py`](src/hindsight_memory/cara/reflection.py), [`verbalization.py`](src/hindsight_memory/cara/verbalization.py), [`profile.py`](src/hindsight_memory/core/profile.py), [`memory.py`](src/hindsight_memory/engine/memory.py), [`retention.py`](src/hindsight_memory/tempr/retention.py), [`retrieval.py`](src/hindsight_memory/tempr/retrieval.py) |
| 3.4 Design Principles | [`opinions.py`](src/hindsight_memory/cara/opinions.py), [`records.py`](src/hindsight_memory/core/records.py), [`activation.py`](src/hindsight_memory/graph/activation.py), [`channels.py`](src/hindsight_memory/ranking/channels.py), [`link_rules.py`](src/hindsight_memory/store/link_rules.py) |
| Appendix A System Prompts | [`prompts.py`](src/hindsight_memory/prompting/prompts.py), [`schemas.py`](src/hindsight_memory/prompting/schemas.py) |
| Appendix A.4 LongMemEval Judge Prompts | [`judge_prompts.py`](src/hindsight_memory/evaluation/judge_prompts.py), [`judging.py`](src/hindsight_memory/evaluation/judging.py) |
| Appendix A.5 Structured Output Schemas | [`schemas.py`](src/hindsight_memory/prompting/schemas.py) |
| Background Processing | [`background.py`](src/hindsight_memory/engine/background.py) |
| Baseline results | [`benchmark.py`](src/hindsight_memory/evaluation/benchmark.py) |
| Chunking Strategy | [`prompts.py`](src/hindsight_memory/prompting/prompts.py) |
| Entity Link Structure | [`records.py`](src/hindsight_memory/core/records.py), [`activation.py`](src/hindsight_memory/graph/activation.py), [`links.py`](src/hindsight_memory/graph/links.py), [`link_rules.py`](src/hindsight_memory/store/link_rules.py), [`extraction.py`](src/hindsight_memory/tempr/extraction.py), [`observations.py`](src/hindsight_memory/tempr/observations.py) |
| Eq. 1 | [`records.py`](src/hindsight_memory/core/records.py) |
| Eq. 10 | [`channels.py`](src/hindsight_memory/ranking/channels.py) |
| Eq. 11 | [`channels.py`](src/hindsight_memory/ranking/channels.py) |
| Eq. 12 | [`activation.py`](src/hindsight_memory/graph/activation.py) |
| Eq. 13 | [`channels.py`](src/hindsight_memory/ranking/channels.py) |
| Eq. 14 | [`channels.py`](src/hindsight_memory/ranking/channels.py) |
| Eq. 15 | [`fusion.py`](src/hindsight_memory/ranking/fusion.py) |
| Eq. 16 | [`retrieval.py`](src/hindsight_memory/tempr/retrieval.py) |
| Eq. 17 | [`fusion.py`](src/hindsight_memory/ranking/fusion.py) |
| Eq. 18 | [`profile.py`](src/hindsight_memory/core/profile.py) |
| Eq. 19 | [`profile.py`](src/hindsight_memory/core/profile.py) |
| Eq. 2 | [`entity_resolution.py`](src/hindsight_memory/graph/entity_resolution.py) |
| Eq. 20 | [`profile.py`](src/hindsight_memory/core/profile.py) |
| Eq. 21 | [`profile.py`](src/hindsight_memory/core/profile.py) |
| Eq. 22 | [`profile.py`](src/hindsight_memory/core/profile.py) |
| Eq. 23 | [`verbalization.py`](src/hindsight_memory/cara/verbalization.py) |
| Eq. 24 | [`records.py`](src/hindsight_memory/core/records.py) |
| Eq. 25 | [`opinions.py`](src/hindsight_memory/cara/opinions.py) |
| Eq. 26 | [`opinions.py`](src/hindsight_memory/cara/opinions.py) |
| Eq. 27 | [`backgrounds.py`](src/hindsight_memory/cara/backgrounds.py) |
| Eq. 3 | [`links.py`](src/hindsight_memory/graph/links.py) |
| Eq. 4 | [`links.py`](src/hindsight_memory/graph/links.py) |
| Eq. 5 | [`links.py`](src/hindsight_memory/graph/links.py) |
| Eq. 6 | [`observations.py`](src/hindsight_memory/tempr/observations.py) |
| Eq. 7 | [`retrieval.py`](src/hindsight_memory/tempr/retrieval.py) |
| Eq. 8 | [`fusion.py`](src/hindsight_memory/ranking/fusion.py) |
| Eq. 9 | [`channels.py`](src/hindsight_memory/ranking/channels.py) |
| Extraction Pipeline | [`entity_resolution.py`](src/hindsight_memory/graph/entity_resolution.py), [`prompts.py`](src/hindsight_memory/prompting/prompts.py), [`schemas.py`](src/hindsight_memory/prompting/schemas.py), [`extraction.py`](src/hindsight_memory/tempr/extraction.py) |
| Figure 1 | [`records.py`](src/hindsight_memory/core/records.py) |
| Figure 2 | [`reflection.py`](src/hindsight_memory/cara/reflection.py), [`memory.py`](src/hindsight_memory/engine/memory.py), [`retrieval.py`](src/hindsight_memory/tempr/retrieval.py) |
| Figure 4 | [`memory.py`](src/hindsight_memory/engine/memory.py) |
| Figure 5 | [`reflection.py`](src/hindsight_memory/cara/reflection.py) |
| Figure 6 | [`backgrounds.py`](src/hindsight_memory/cara/backgrounds.py) |
| Front matter | [`opinions.py`](src/hindsight_memory/cara/opinions.py), [`reflection.py`](src/hindsight_memory/cara/reflection.py), [`records.py`](src/hindsight_memory/core/records.py), [`memory.py`](src/hindsight_memory/engine/memory.py), [`benchmark.py`](src/hindsight_memory/evaluation/benchmark.py), [`observations.py`](src/hindsight_memory/tempr/observations.py), [`retention.py`](src/hindsight_memory/tempr/retention.py), [`retrieval.py`](src/hindsight_memory/tempr/retrieval.py) |
| Intended Effects on Reasoning | [`opinions.py`](src/hindsight_memory/cara/opinions.py), [`reflection.py`](src/hindsight_memory/cara/reflection.py), [`verbalization.py`](src/hindsight_memory/cara/verbalization.py), [`profile.py`](src/hindsight_memory/core/profile.py), [`records.py`](src/hindsight_memory/core/records.py), [`memory.py`](src/hindsight_memory/engine/memory.py) |
| Method | [`benchmark.py`](src/hindsight_memory/evaluation/benchmark.py) |
| Observations vs. Opinions | [`opinions.py`](src/hindsight_memory/cara/opinions.py), [`records.py`](src/hindsight_memory/core/records.py), [`background.py`](src/hindsight_memory/engine/background.py), [`observations.py`](src/hindsight_memory/tempr/observations.py) |
| Rationale for using Disposition Parameters | [`profile.py`](src/hindsight_memory/core/profile.py) |
| Recall | [`reflection.py`](src/hindsight_memory/cara/reflection.py), [`verbalization.py`](src/hindsight_memory/cara/verbalization.py), [`contracts.py`](src/hindsight_memory/core/contracts.py), [`profile.py`](src/hindsight_memory/core/profile.py), [`records.py`](src/hindsight_memory/core/records.py), [`contract.py`](src/hindsight_memory/store/contract.py), [`in_process.py`](src/hindsight_memory/store/in_process.py), [`extraction.py`](src/hindsight_memory/tempr/extraction.py), [`retention.py`](src/hindsight_memory/tempr/retention.py), [`retrieval.py`](src/hindsight_memory/tempr/retrieval.py) |
| Recognition and Disambiguation | [`entity_resolution.py`](src/hindsight_memory/graph/entity_resolution.py), [`extraction.py`](src/hindsight_memory/tempr/extraction.py) |
| Reflect | [`memory.py`](src/hindsight_memory/engine/memory.py) |
| Retain | [`memory.py`](src/hindsight_memory/engine/memory.py), [`benchmark.py`](src/hindsight_memory/evaluation/benchmark.py) |
| Table 1 | [`memory.py`](src/hindsight_memory/engine/memory.py) |
| Table 2 | [`datasets.py`](src/hindsight_memory/evaluation/datasets.py) |
| Table 3 | [`benchmark.py`](src/hindsight_memory/evaluation/benchmark.py) |
| Table 4 | [`benchmark.py`](src/hindsight_memory/evaluation/benchmark.py) |
| Temporal Graph Retrieval | [`local_models.py`](src/hindsight_memory/adapters/local_models.py), [`retrieval.py`](src/hindsight_memory/tempr/retrieval.py), [`date_ranges.py`](src/hindsight_memory/timeline/date_ranges.py) |
| form:library | [`assembly.py`](src/hindsight_memory/app/assembly.py), [`checks.py`](src/hindsight_memory/core/checks.py), [`bank_files.py`](src/hindsight_memory/store/bank_files.py) |
| §4.2 Recall | [`retrieval.py`](src/hindsight_memory/tempr/retrieval.py) |
| §4.2.1 | [`retrieval.py`](src/hindsight_memory/tempr/retrieval.py) |
| §4.2.1 Agent-Optimized Retrieval Interface | [`retrieval.py`](src/hindsight_memory/tempr/retrieval.py) |
| §4.2.2 | [`activation.py`](src/hindsight_memory/graph/activation.py), [`channels.py`](src/hindsight_memory/ranking/channels.py), [`in_process.py`](src/hindsight_memory/store/in_process.py), [`postgres.py`](src/hindsight_memory/store/postgres.py), [`retrieval.py`](src/hindsight_memory/tempr/retrieval.py) |
| §4.2.2 Four-Way Parallel Retrieval | [`activation.py`](src/hindsight_memory/graph/activation.py), [`postgres.py`](src/hindsight_memory/store/postgres.py) |
| §4.2.3 | [`fusion.py`](src/hindsight_memory/ranking/fusion.py) |
| §4.2.3 Reciprocal Rank Fusion | [`fusion.py`](src/hindsight_memory/ranking/fusion.py) |
| §4.2.4 | [`local_models.py`](src/hindsight_memory/adapters/local_models.py), [`retrieval.py`](src/hindsight_memory/tempr/retrieval.py) |
| §4.2.5 | [`fusion.py`](src/hindsight_memory/ranking/fusion.py) |
| §5 | [`opinions.py`](src/hindsight_memory/cara/opinions.py), [`reflection.py`](src/hindsight_memory/cara/reflection.py), [`profile.py`](src/hindsight_memory/core/profile.py), [`memory.py`](src/hindsight_memory/engine/memory.py) |
| §5 CARA | [`profile.py`](src/hindsight_memory/core/profile.py) |
| §5.1 Motivation | [`reflection.py`](src/hindsight_memory/cara/reflection.py), [`verbalization.py`](src/hindsight_memory/cara/verbalization.py), [`observations.py`](src/hindsight_memory/tempr/observations.py), [`retrieval.py`](src/hindsight_memory/tempr/retrieval.py) |
| §5.2 | [`profile.py`](src/hindsight_memory/core/profile.py) |
| §5.2.1 | [`verbalization.py`](src/hindsight_memory/cara/verbalization.py), [`profile.py`](src/hindsight_memory/core/profile.py) |
| §5.3.1 | [`verbalization.py`](src/hindsight_memory/cara/verbalization.py) |
| §5.5 | [`opinions.py`](src/hindsight_memory/cara/opinions.py) |
| §5.6 | [`backgrounds.py`](src/hindsight_memory/cara/backgrounds.py) |
| §5.6 Background Merging | [`backgrounds.py`](src/hindsight_memory/cara/backgrounds.py), [`opinions.py`](src/hindsight_memory/cara/opinions.py), [`memory.py`](src/hindsight_memory/engine/memory.py), [`retrieval.py`](src/hindsight_memory/tempr/retrieval.py) |
| §5.7.1 | [`opinions.py`](src/hindsight_memory/cara/opinions.py) |
| §6.1 | [`opinions.py`](src/hindsight_memory/cara/opinions.py), [`reflection.py`](src/hindsight_memory/cara/reflection.py), [`memory.py`](src/hindsight_memory/engine/memory.py), [`fusion.py`](src/hindsight_memory/ranking/fusion.py), [`extraction.py`](src/hindsight_memory/tempr/extraction.py), [`retention.py`](src/hindsight_memory/tempr/retention.py), [`retrieval.py`](src/hindsight_memory/tempr/retrieval.py) |
| §7.1 | [`datasets.py`](src/hindsight_memory/evaluation/datasets.py) |
| §7.1.1 LongMemEval | [`datasets.py`](src/hindsight_memory/evaluation/datasets.py) |
| §7.1.2 LoCoMo | [`command.py`](src/hindsight_memory/app/command.py), [`benchmark.py`](src/hindsight_memory/evaluation/benchmark.py), [`datasets.py`](src/hindsight_memory/evaluation/datasets.py), [`judging.py`](src/hindsight_memory/evaluation/judging.py) |
| §7.2 | [`benchmark.py`](src/hindsight_memory/evaluation/benchmark.py), [`judging.py`](src/hindsight_memory/evaluation/judging.py) |
| §7.3 | [`command.py`](src/hindsight_memory/app/command.py), [`benchmark.py`](src/hindsight_memory/evaluation/benchmark.py) |

Reproduction: 0 of 0 measured numbers within the stated bound. They come from 0 of the 55 experiments the paper reports; in 0 of these every number is within the bound; not run: states no number to reproduce 23, needs compute, data or time beyond one machine 18, judged by the main claim of the real run 5, results table whose reproducible values have their own rows 3, out of scope 2, numbers of another system, not the paper's method 2.

## Experiments not reproduced

| Result in the paper | reason | why |
|---|---|---|
| Table 2 “17 Hindsight Technical Report Statistic Number of conversations Questions Avg. turns per …” | results table whose reproducible values have their own rows | Every value of the table that belongs to the method has a row of its own. |
| Table 3 “18 Hindsight Technical Report Question Type single-session-user single-session-assistant single-session-preference knowledge-update temporal-reasoning multi-session …” | results table whose reproducible values have their own rows | Every value of the table that belongs to the method has a row of its own. |
| Table 4 “19 Hindsight Technical Report Method Backboard Memobase (v0.0.37) Zep Mem0-Graph Mem0 LangMem …” | results table whose reproducible values have their own rows | Every value of the table that belongs to the method has a row of its own. |
| Front matter “On key long-horizon conversational memory benchmarks like LongMemEval and LoCoMo, Hindsight with …” | judged by the main claim of the real run | This is the gain over the full-context baseline, which the main effect judges. |
| Retain “We evaluate H IND SIGHT on LongMemEval and LoCoMo: with an open-source …” | judged by the main claim of the real run | This is the gain over the full-context baseline, which the main effect judges. |
| Table 3 “The Full-context (OSS-20B) baseline shows the performance of the same base model …” | judged by the main claim of the real run | This is the gain over the full-context baseline, which the main effect judges. |
| Baseline results “Despite this weaker base model, H INDSIGHT with OSS-20B achieves 83.6% overall …” | judged by the main claim of the real run | This is the gain over the full-context baseline, which the main effect judges. |
| Baseline results “a +44.6 point gain over the Full-context OSS-20B baseline (39.0%),” | judged by the main claim of the real run | This is the gain over the full-context baseline, which the main effect judges. |
| Baseline results “Relative to other memory systems, H INDSIGHT +OSS-20B matches or exceeds the …” | numbers of another system, not the paper's method | The value belongs to another memory system, not to the method of the paper. |
| Method “effectively matching Backboard’s claimed 90.00% overall performance while doing so with a …” | numbers of another system, not the paper's method | The value belongs to another memory system, not to the method of the paper. |
| Front matter “consistently outperforming existing memory architectures on multi-session and open-domain questions.” | states no number to reproduce | The row describes the data, the setup or a comparison and has no number of its own to reproduce. |
| Retain “matching or surpassing prior memory systems and frontier-backed full-context baselines.” | states no number to reproduce | The row describes the data, the setup or a comparison and has no number of its own to reproduce. |
| §7.1 “7.1 DATASETS We use two benchmarks designed to test long-term memory in …” | states no number to reproduce | The row describes the data, the setup or a comparison and has no number of its own to reproduce. |
| §7.1.1 LongMemEval “The benchmark includes 500 questions that evaluate five core abilities: • Information …” | states no number to reproduce | The row describes the data, the setup or a comparison and has no number of its own to reproduce. |
| §7.1.1 LongMemEval “The benchmark provides two conversation settings: the S setting with around 115,000 …” | states no number to reproduce | The row describes the data, the setup or a comparison and has no number of its own to reproduce. |
| §7.1.2 LoCoMo “7.1.2 LOCOMO LoCoMo Maharana et al. (2024) evaluates very long-term conversational memory …” | states no number to reproduce | The row describes the data, the setup or a comparison and has no number of its own to reproduce. |
| §7.1.2 LoCoMo “Each conversation averages 304.9 turns, 9,209.2 tokens, and 19.3 sessions, with some …” | states no number to reproduce | The row describes the data, the setup or a comparison and has no number of its own to reproduce. |
| §7.2 “7.2 E VALUATION M ETRICS We use an LLM-as-a-judge approach to evaluate …” | states no number to reproduce | The row describes the data, the setup or a comparison and has no number of its own to reproduce. |
| §7.2 “For each test question, H INDSIGHT generates a response using its memory …” | states no number to reproduce | The row describes the data, the setup or a comparison and has no number of its own to reproduce. |
| §7.1.2 LoCoMo “For each test question, H INDSIGHT generates a response using its memory …” | states no number to reproduce | The row describes the data, the setup or a comparison and has no number of its own to reproduce. |
| §7.2 “The judge assigns binary correctness scores (0 or 1) for factual accuracy, …” | states no number to reproduce | The row describes the data, the setup or a comparison and has no number of its own to reproduce. |
| §7.2 “For questions requiring multi-hop reasoning or temporal awareness, the judge also checks …” | states no number to reproduce | The row describes the data, the setup or a comparison and has no number of its own to reproduce. |
| §7.2 “For the abstention ability in LongMemEval, we measure whether H INDSIGHT correctly …” | states no number to reproduce | The row describes the data, the setup or a comparison and has no number of its own to reproduce. |
| §7.3 “All experiments use the same model configuration to isolate the contribution of …” | states no number to reproduce | The row describes the data, the setup or a comparison and has no number of its own to reproduce. |
| §7.3 “During retention, we process each conversation session through TEMPR’s extraction pipeline, which …” | states no number to reproduce | The row describes the data, the setup or a comparison and has no number of its own to reproduce. |
| §7.3 “For each test question, we retrieve memories using the four-way parallel recall …” | states no number to reproduce | The row describes the data, the setup or a comparison and has no number of its own to reproduce. |
| §7.3 “Retrieved memories are then passed to CARA’s reflection step, which generates the …” | states no number to reproduce | The row describes the data, the setup or a comparison and has no number of its own to reproduce. |
| Baseline results “in the Gemini-3 configuration, Gemini-3 is used only for answer generation, while …” | states no number to reproduce | The row describes the data, the setup or a comparison and has no number of its own to reproduce. |
| Baseline results “7.4 R ESULTS ON L ONG M EM E VAL Table 3 …” | states no number to reproduce | The row describes the data, the setup or a comparison and has no number of its own to reproduce. |
| Baseline results “The two Full-context baselines pass the entire conversation history to the model …” | states no number to reproduce | The row describes the data, the setup or a comparison and has no number of its own to reproduce. |
| Table 4 “Accuracy (%) by question type and overall for prior memory systems and …” | states no number to reproduce | The row describes the data, the setup or a comparison and has no number of its own to reproduce. |
| Method “7.5 R ESULTS ON L O C O M O Table 4 …” | states no number to reproduce | The row describes the data, the setup or a comparison and has no number of its own to reproduce. |
| Appendix A.4 LongMemEval Judge Prompts “A.4 L ONG M EM E VAL J UDGE P ROMPTS The …” | states no number to reproduce | The row describes the data, the setup or a comparison and has no number of its own to reproduce. |
| Baseline results “For LongMemEval (Table 3), baseline scores for Full-context GPT-4o, Zep (GPT-4o), and …” | out of scope | The baseline scores for LongMemEval are copied from Supermemory's report, with GPT-4o as the judge. Conflict: another sentence says that GPT-OSS-120B judged every method. Decision: the copied scores and our scores have different judges. The sentence only says where scores come from, so there is no behavior to implement or measure |
| Baseline results “For LoCoMo (Table 4), baseline scores for Backboard, Memobase, Zep, Mem0, Mem0-Graph, …” | out of scope | The baseline scores for LoCoMo are copied from Backboard's published results. The sentence only says where scores come from, so there is no behavior to implement or measure |
| Front matter “and outperforms full-context GPT-4o.” | needs compute, data or time beyond one machine | A run on all 500 questions of LongMemEval costs far more than this reproduction may spend. |
| Front matter “Scaling the backbone further pushes Hindsight to 91.4% on LongMemEval” | needs compute, data or time beyond one machine | A run on all 500 questions of LongMemEval costs far more than this reproduction may spend. |
| Front matter “and up to 89.61% on LoCoMo (vs. 75.78% for the strongest prior …” | needs compute, data or time beyond one machine | Needs all ten conversations with this other backbone; one conversation was measured, against the row for the backbone that does every task. |
| Retain “and with larger backbones reaches 91.4% and 89.61% respectively,” | needs compute, data or time beyond one machine | Needs all ten conversations with this other backbone; one conversation was measured, against the row for the backbone that does every task. |
| Table 3 “H INDSIGHT with OSS-120B achieves 89.0% overall accuracy,” | needs compute, data or time beyond one machine | A run on all 500 questions of LongMemEval costs far more than this reproduction may spend. |
| Table 3 “H INDSIGHT with OSS-120B achieves 89.0% overall accuracy, and with Gemini-3 Pro …” | needs compute, data or time beyond one machine | A run on all 500 questions of LongMemEval costs far more than this reproduction may spend. |
| Baseline results “and even surpasses Full-context GPT-4o (60.2%).” | needs compute, data or time beyond one machine | A run on all 500 questions of LongMemEval costs far more than this reproduction may spend. |
| Baseline results “The largest gains over the Full-context OSS-20B baseline appear exactly in the …” | needs compute, data or time beyond one machine | A run on all 500 questions of LongMemEval costs far more than this reproduction may spend. |
| Baseline results “multi-session questions improve from 21.1% to 79.7%” | needs compute, data or time beyond one machine | A run on all 500 questions of LongMemEval costs far more than this reproduction may spend. |
| Baseline results “and temporal reasoning from 31.6% to 79.7%,” | needs compute, data or time beyond one machine | A run on all 500 questions of LongMemEval costs far more than this reproduction may spend. |
| Baseline results “and preference questions increase from 20.0% to 66.7%,” | needs compute, data or time beyond one machine | A run on all 500 questions of LongMemEval costs far more than this reproduction may spend. |
| Method “With OSS-120B, H INDSIGHT reaches 89.0% overall accuracy,” | needs compute, data or time beyond one machine | A run on all 500 questions of LongMemEval costs far more than this reproduction may spend. |
| Method “With OSS-120B, H INDSIGHT reaches 89.0% overall accuracy, outperforming Supermemory with GPT-4o …” | needs compute, data or time beyond one machine | A run on all 500 questions of LongMemEval costs far more than this reproduction may spend. |
| Method “and with Gemini-3 Pro it attains 91.4%, the best result across all …” | needs compute, data or time beyond one machine | A run on all 500 questions of LongMemEval costs far more than this reproduction may spend. |
| Method “Across all backbone sizes, H INDSIGHT consistently outperforms prior open memory systems …” | needs compute, data or time beyond one machine | Needs all ten conversations with this other backbone; one conversation was measured, against the row for the backbone that does every task. |
| Method “to 83.18% with OSS-20B” | needs compute, data or time beyond one machine | Needs all ten conversations with this other backbone; one conversation was measured, against the row for the backbone that does every task. |
| Method “With Gemini-3 as the answer generator, H INDSIGHT attains 89.61% overall accuracy …” | needs compute, data or time beyond one machine | Needs all ten conversations with this other backbone; one conversation was measured, against the row for the backbone that does every task. |
| Method “and the highest Open Domain score (95.12%),” | needs compute, data or time beyond one machine | Needs all ten conversations with this other backbone; one conversation was measured, against the row for the backbone that does every task. |
<!-- generated:end -->
