# SOP: Find additional Flock misuse reports involving Novi sharing partners

Version: 1.0 · Prepared November 3, 2026

## 1. Objective and deliverables

Find public reports of specific Flock-related misuse involving agencies that Novi approved to receive its camera network data. Identify genuinely additional incidents, distinguish them from additional reporting on known incidents, and prepare evidence for human review in FlockData. Do not count articles as incidents or agency-name matches as evidence of wrongdoing.

This SOP is self-contained. A new agent should first confirm the inputs below exist, then follow the batch procedure. Default to execution within the authorized batch size. Do not change IJ data, decisions, notebook inputs, or published figures while doing research.

Required outputs for each batch:

1. A reproducible selection of eligible agencies and a search-coverage ledger.
2. Actual submitted queries and search outcomes, including unsuccessful searches.
3. Article metadata, agency-specific evidence, source-access status, and limitations.
4. An incident comparison against IJ and previous research, including existing cases with updates.
5. A TSV of additional incident candidates in the review-generator format defined below.
6. Separate supplementary-source, unresolved-lead, and exclusion files.
7. A manifest with validated counts and an honest completion status.

## 2. Inputs and authority

FlockData checkout on the original workstation:

- Root: `/Users/sgifford/Documents/FlockData`
- Sharing snapshot: `data/novi/SharedNetworks_2026_October_5.csv`
- Derived agency roster: `exports/novi-analysis/misuse_shared_agency_detail.tsv`
- Saved IJ source: `data/novi/ij/ij_alpr_abuse.csv`
- IJ agency list: `data/novi/ij/agencies.txt`
- IJ human decisions/corrections (the review file, shared by all projects): `data/ij/ij_review.csv`
- Existing review guidance: `code/MISUSE_ARTICLE_REVIEW.md`
- Existing generator: `code/scripts/generate_article_review_page.py`
- Agent recommendations: `data/novi/ij/ij_agent_results.csv`
- Commands: `poetry run poe ij prepare|import|export --data-dir data/<project>`

Each project keeps its own IJ export, agency list and agent results in an `ij/` subdirectory of its own data directory. The review file is the exception: all projects share `data/ij/ij_review.csv`, so an article reviewed once is not reviewed again (see MISUSE_ARTICLE_REVIEW.md, "Sharing decisions between projects"). For this Novi work use `data/novi/ij/`. For any other project, copy the IJ export into `data/<project>/ij/`, write its `agencies.txt` there, and pass `--data-dir data/<project>` to the `ij` commands. Do not point a project at another project's `ij/` directory, and do not keep other IJ files at the top of `data/`; the duplication of the export and agency list is intended.

Prior research workspace:

`/Users/sgifford/.codex/.chatgpt-projects/g-p-6a957bd267548191a8d36619119e4bec`

Relative to that workspace:

- `data/flock-report-pilot/`: first 50 agencies, seed 42.
- `data/flock-report-batch-100/`: next 100 agencies, seed 43, excluding the first 50.
- `data/ij-alpr-abuse/ij_alpr_abuse_all.csv`: original local IJ extraction used in the first comparison (no longer the live input; see `data/novi/ij/ij_alpr_abuse.csv`). To refresh the IJ data, save the IJ page as HTML and run `scripts/ij_database_to_csv.py --html FILE --out CSV`; see `MISUSE_ARTICLE_REVIEW.md`, "Refreshing the IJ source CSV".
- `data/agent-article-review/`: original 50-URL export and subsequent narrower review files.

Treat source files and prior research as read-only. Write new work into a new batch directory in an authorized writable location. Do not run the existing IJ importer against agent-discovered articles: it writes IJ overrides and notebook inputs. A separate review-page variation must keep its decisions separate.

If paths have moved, search for these filenames before asking the user. If the current roster, IJ baseline, or prior coverage cannot be located, explain the specific gap. Do not silently change the population or claim novelty without a baseline. Record exact input paths, modification dates and preferably file hashes in the manifest. When comparing with a newer IJ snapshot, record that version; previous novelty judgments may have changed.

## 3. Eligible agencies and identities

The raw sharing CSV has three fields:

- `Organization Name`
- `Networks Shared With Me`
- `Networks I'm Sharing`

Include an organization only if `Networks I'm Sharing` is nonempty. In the October 5 snapshot, all such rows contain `Novi MI PD`. The baseline contains 1,445 outbound recipients; 39 additional organizations are inbound-only and are excluded.

The derived roster represents the same allowlist using `outgoing=True`. Its identity is the composite:

`snapshot_state_code|snapshot_agency_key`

Use the exact `organization_name` as the display label. Copy keys from the roster; do not invent IDs or generate a new normalization system. Validate label-to-key uniqueness. Whitespace may be normalized for lookup, but preserve the exact source label in exported proposals. If no unambiguous key is available, preserve the proposed label and evidence with a blank key and an explicit unresolved flag.

An agency can be eligible even if it was not selected in the current batch. If an article names another eligible agency, retain that supported association. Do not claim that incidental discovery constitutes completion of that agency's two baseline searches.

Never substitute a sheriff for a municipal police department, a prosecutor for a sheriff, a township for a city, or a different state with the same place name. Specific failures to avoid:

- Berkeley, Illinois is not Berkeley, Missouri.
- Ashland, Ohio is not Ashland, Kentucky.
- Calhoun County, Florida is not Calhoun County, South Carolina.
- Riverside County Sheriff's Office is not its District Attorney.
- Wabash County Sheriff's Office is not Wabash Police Department.
- A report outside the sampled agencies is not necessarily outside Novi's full allowlist.

The sharing snapshot demonstrates approval at that point in time. It does not establish continuous access, actual searches of Novi, access during an earlier incident, or current sharing.

## 4. What qualifies as misuse

Include reports of specific alleged or established conduct, errors, or access failures such as:

- Personal searches, stalking, spying on romantic partners, coworkers, critics, or other people without a legitimate purpose.
- Searches after employment ended or through improperly retained/shared credentials.
- Unauthorized access, improper onward sharing, or sharing that continued contrary to stated restrictions.
- Wrongful stops, arrests, or detention caused by erroneous Flock data or its improper interpretation/use.
- A concrete disclosure/exposure incident affecting an identified agency's Flock information, when evidence supports the connection.

An allegation can qualify as a report without being proven. State whether the evidence is a complaint, investigation, agency finding, charge, plea, conviction, or unresolved dispute. Do not equate criminal charges with guilt. Illegal conduct is not the only qualifying category, but ordinary lawful use is not misuse merely because a critic objects to surveillance.

Exclude from the main queue:

- Deployment, contracts, purchases, annual reports, transparency portals, routine operational successes, and search volumes alone.
- General privacy debates, opposition to Flock, hypothetical vulnerabilities, or vendor controversy without a concrete agency-specific incident.
- Physical camera vandalism unless evidence establishes a qualifying data-access or misuse incident.
- Articles explicitly saying the proposed agency was not affected.
- Inadequate audit justifications alone when the actual searches have not been shown or specifically alleged to be improper. Retain uncertain cases in a separate borderline queue.

### User decisions already made

The user has explicitly verified that these three issues meet their misuse criteria:

1. **Auburn WA PD:** reported federal access to its Flock data; different from the wrongful-arrest incident in the saved IJ snapshot.
2. **Johnson City TN PD:** out-of-state sharing reportedly remained enabled after it was supposed to stop.
3. **Santa Ana CA PD:** reported searches on behalf of federal/out-of-state agencies through a fusion center.

The user explicitly excluded **Dayton ALPR Cameras Community FAQs** (`https://daytonohio.gov/1368/Dayton-ALPR-Cameras-Community-FAQs`) from this additional-article batch. Do not restore that URL on the strength of its generic sharing description. This exclusion does not invalidate separate IJ reporting about Dayton.

These are recorded scope decisions, not permission to fabricate supporting facts or a reviewer identity. Do not turn them into imported accepted decisions without the proper human-review workflow.

## 5. Selection and workload

At the close of the initial research, 150 distinct outbound agencies had received baseline searches, leaving 1,295 of the 1,445 unsearched. These figures describe the October 5 roster and should be recomputed from the coverage files before each new batch.

Default batch size: 100 agencies, unless the user specifies otherwise. Sort the remaining exact organization names, draw a seeded random sample, save the selected rows, and record the seed. Exclude agencies with completed baseline searches in earlier batches, but do not exclude an agency merely because IJ lists it: it can have additional incidents.

The original selections were Python `random.Random(42).sample(sorted_population, 50)`, followed by `random.Random(43).sample(sorted_remaining, 100)`, with each selected result sorted by organization name. The existing agency CSVs are the authoritative prior selections.

Use lower-powered `gpt-6-luna` agents to conserve capacity, with low reasoning where supported. Respect tool concurrency limits. The coordinator owns selection, coverage, consolidation, cross-batch deduplication and quality checks.

Use discovery agents for bounded agency groups. For a final article adjudication, follow the existing review guidance: a fresh low-reasoning `gpt-6-luna` agent for one URL, with its source context and eligible roster. Do not reuse that article-review agent for a different URL. This keeps independent review separate from bulk discovery. If the specified model is unavailable, disclose that and use an authorized alternative; never claim a model was used when it was not.

## 6. Search procedure

### A. Article-first discovery

Review existing incident collections and original investigative reporting to discover named agencies efficiently. Search themes include personal misuse, post-employment access, exposed information, unauthorized sharing, and wrongful stops. Prefer original reporting, official investigative statements and records-based research over aggregators.

Use broadly targeted queries such as:

- `"Flock" (misuse OR stalking OR "unauthorized searches")`
- `"Flock" ("former officer" OR credentials OR "after resigning")`
- `"Flock" (leak OR breach OR exposed OR "unauthorized sharing")`
- `"Flock" ("wrongful arrest" OR "wrongly detained" OR "misread plate")`

Add a state if results are too broad. Articles can identify multiple eligible agencies. Do not attribute nationwide vendor exposure to every customer without agency-specific evidence.

### B. Two baseline searches per selected agency

1. `"Flock" "{jurisdiction}" "{state}" (misuse OR stalking OR investigation)`
2. `"Flock" "{jurisdiction}" "{state}" (leak OR breach OR exposed OR unauthorized OR audit)`

Use readable jurisdiction/state names, not only the roster's abbreviations. Preserve the exact submitted query at the moment it is run. Batch independent queries within the tool's documented limits. Never invent or reconstruct query strings and label them as exact. If historical reconstruction is unavoidable, explicitly mark it as reconstructed.

Follow promising leads with focused queries using the officer, agency, incident or headline. Search `ALPR` or `"license plate reader"` when needed, then establish whether Flock was involved. A non-Flock or unknown-vendor incident must not be labelled Flock misuse without evidence.

Two searches define baseline coverage, not exhaustiveness. Record `no relevant report found in searches performed`, never `no incidents`. Failed searches remain incomplete until retried or documented as blocked.

### C. Evidence verification

Open the original article when accessible. Save title, publication/update date as displayed, original URL, concise summary, and a short agency-specific paraphrase of supporting evidence. Record whether the basis is full article, accessible excerpt, search snippet, official release, or secondary summary.

Do not claim an article was reviewed when only a search snippet or headline was available. Inaccessible original sources remain leads unless accessible independent evidence verifies the claim. Preserve a publisher's actual URL; do not rebuild a guessed slug. Record follow-up URLs separately and identify which source supports which claim.

Preserve denials, disputes, limitations and material outcomes. Check that later outcomes concern the same person/case. Avoid reproducing full articles; obey tool copyright/quotation limits.

## 7. Deduplicate at three levels

**URL:** Preserve the original source URL as the review key. Maintain a separate canonical form for recognizing tracking-parameter variants. Do not silently collapse distinct documents or change original URL fields. Reprints/aggregator versions normally become supplementary sources for an original report.

**Incident:** Compare agency, person, conduct, time period, investigation and case outcome against IJ and prior research. Different dates and URLs do not make a new incident. An indictment, resignation and later sentence can describe the same case. Conversely, one agency can have several different cases.

**Agency:** Multiple reports or incidents at one agency do not create multiple agencies in the final count. One article may support several distinct agency associations, and several officers can be involved in one investigation. Preserve those distinctions rather than forcing all counts to match.

Use one of these explicit comparison results:

- `existing_ij_incident_corroboration`
- `existing_ij_incident_update`
- `existing_prior_research_incident`
- `additional_incident_existing_ij_agency`
- `additional_incident_agency_not_in_ij_snapshot`
- `comparison_unresolved`

Search the entire saved IJ dataset, including unspecified vendors and incident summaries. Do not rely only on Flock-labelled records or exact agency headings. Cedartown's system-misuse case was already in IJ under Polk County, the officer's employer. James City County's case was labelled unspecified vendor. Capture IJ incident IDs and explain the comparison. A new article is not necessarily a new incident; a new incident is not necessarily a new agency.

Existing-case articles belong in a supplementary-source/update file, not the new-incident queue. Preserve useful later outcomes, but do not modify IJ records during research.

## 8. Minimum working records

Keep these logical tables as CSV/JSON (additional fields are permitted):

- **coverage:** exact agency label/key, sharing snapshot, batch, baseline search count, completion state, outcome, notes.
- **searches:** agency, exact query, run timestamp, query record type, tool/source, result/lead URLs, notes or failure.
- **articles:** original URL, canonical URL, title, publisher, publication date, summary, access basis, source limitations.
- **associations:** URL, exact agency label/key, evidence, relationship role, allegation/outcome status, limitations, proposal status.
- **incident comparison:** URL, agency, local incident identifier if assigned, IJ IDs, comparison result and reasoning, prior-research references.
- **exclusions/holds:** URL, proposed agency if any, reason, and whether excluded as background, wrong agency, duplicate, non-Flock, or unresolved evidence.

For cross-agency cases, explicitly state the person's employer and the owner/user of the affected system. Do not describe misconduct by a task-force member as misconduct by an agency's employee unless supported.

Confidence scores were not recorded in the first discovery batches. Do not invent retrospective scores. Leave confidence blank when no genuine score exists. All human fields remain blank and all proposals pending until a human uses the separate decision workflow.

## 9. Review TSV contract

Create `non_ij_misuse_article_review.tsv` inside the new batch directory, or at a user-designated path. This is a candidate input for a separate version of the existing review page, not an IJ override file.

Exactly one row per article URL, with these columns in this order:

```text
original_source_url
source_title
incident_ids
locations
candidate_names
summaries
candidate_incident_rows
reviewed_department
review_confidence
review_basis
review_candidate_check
agent_model
human_reviewer
human_confidence
review_status
verified_agency_name
review_note
```

Write with a real tab-delimited CSV writer, UTF-8 encoding and proper quoting for tabs/newlines. The original generator splits names on ` | `, so use that separator, including spaces.

Field rules:

- `original_source_url`, `source_title`: preserve the article's recorded URL/title.
- `incident_ids`: assigned source incident IDs only; blank if none. Never fabricate IJ IDs.
- `locations`: supported location text only; blank if not recorded.
- `candidate_names`: exact eligible roster names proposed for this article, joined by ` | `.
- `summaries`: the article summary, not a generic agency description.
- `candidate_incident_rows`: blank unless meaningful underlying incident-row counts are available. Do not substitute the number of articles or agencies.
- `reviewed_department`: exact roster names for proposed associations, joined by ` | `. It contains proposals, despite the field name.
- `review_confidence`, `human_reviewer`, `human_confidence`, `verified_agency_name`: blank unless genuinely supplied by the appropriate prior process. For discovery exports without human review, keep human fields blank.
- `review_basis`: accurately indicate `summary`, `article`, `article unavailable`, or `unresolved`. Use `summary` for format-only conversion of saved research, explaining prior source access in notes.
- `review_candidate_check`: state whether names were validated against the full outward-sharing roster; do not claim article support from roster membership alone.
- `agent_model`: actual model provenance, distinguishing discovery, verification and later consolidation when needed.
- `review_status`: `pending`. No automatic acceptance or invented human decisions.
- `review_note`: supporting evidence and limitations, separately labelled by agency for multi-agency articles; include source-specific access limitations, disputed facts, and comparison result.

If an in-scope article has no supported proposed agency, retain one row with blank agency fields and explain the unresolved match. Keep it out of accepted agency counts. Do not restore background articles merely to maintain a fixed row count. If the user explicitly requests a fixed historical set, preserve that set and distinguish its limitations.

The first 50-URL discovery export was too broad. Its later 18-article queue was reduced to 17 after Dayton's FAQ was excluded. Most of those articles duplicated IJ cases. Do not reuse that 17-article queue as if all were new incidents.

## 10. Completion and quality gates

Before saying a batch is complete:

1. Verify the exact selected population, no unintended overlap with completed batches, and two actual baseline searches per selected agency.
2. Check that all sub-agent outputs exist, parse successfully, and cover their assigned agencies. Agent completion alone does not mean coordinator validation completed.
3. Review every positive agency association against original evidence and the full allowlist. In particular, check geography, agency type, source access, and cross-agency roles.
4. Check dates, names, outcomes, URL validity and which evidence supports each claim. Keep inaccessible sources explicitly unresolved.
5. Remove background and unsupported affected-agency claims from the main queue; retain exclusions separately.
6. Perform incident-level comparison against IJ and all earlier batches. Separate updates from additional incidents.
7. Validate TSV header order, round-trip parsing, one row per URL, preserved source titles/URLs, exact roster labels, blank confidence/human fields as applicable, and pending status.
8. Count rows, distinct URLs, proposed agency associations, distinct agencies, and incident groups separately. List missing/ambiguous keys and unresolved novelty decisions.
9. Confirm original research, IJ source, IJ overrides and published figures are unchanged.
10. Save a manifest with input versions, sample selection, search coverage, model provenance, output counts, exclusions and review state.

Use explicit completion states: `discovery_in_progress`, `discovery_complete_review_pending`, or `review_ready`. Do not call discovery complete if an agent merely wrote placeholder queries. Do not call a batch review-ready when positive matches or novelty claims are still unverified; unresolved leads may be delivered separately with a clear label.

## 11. Sub-agent handoff templates

### Discovery agent

> Research only the agencies in the attached assignment. Scope: specific Flock misuse allegations, proven misuse, unauthorized access/sharing, or wrongful stops/detention; exclude deployment and general debate from incident proposals. Run and log two baseline searches per agency using the query patterns in this SOP, preserving exact submitted queries. Follow promising leads to original sources. Confirm exact state and agency type, and Flock involvement. Preserve actual names from the supplied roster. Record uncertainty and source access honestly. A result outside the assigned sample may be useful if it is in the full outward-sharing roster. Save structured searches, articles, associations, coverage and exclusions incrementally. Do not modify IJ files or accept human decisions. Do not use absence of results as evidence of absence. Use only your assigned output files. Return counts, strongest findings, and unresolved limitations.

### One-article verification agent

> Review this one URL using the supplied summary, evidence, exact Novi outward-sharing roster and keys, and candidate agencies. Fetch the article if needed and accessible; record your actual basis. For each supported agency, return the exact key/name, concise evidence, relationship role, allegation/outcome status, and limitations. Preserve disputes. Return no supported association if the article concerns a different or ineligible agency; never substitute a location candidate. Determine whether it reports concrete misuse or is background only. Compare with the supplied IJ/prior incident candidates and state corroboration, update, additional incident, or unresolved comparison, with reasons. Proposals remain pending. Do not invent confidence or human decisions. Save the result before reporting completion.

The coordinator must provide each agent this SOP or its full relevant instructions, input paths, dated roster, assigned work, output path, and applicable source/tool restrictions. Do not assume agents share conversation context.

## 12. Reporting and advocacy boundaries

Report discovery yield precisely. The first 150-agency search produced four articles about three additional issues relative to the saved IJ snapshot: Auburn (two articles), Johnson City, and Santa Ana. The user subsequently confirmed all three meet the requested misuse criteria. Auburn already had a different IJ incident; Johnson City and Santa Ana had no entries found in that snapshot. These are snapshot-specific findings, not a claim about the live database today.

The user's existing advocacy text says 46 IJ-listed sharing agencies performed 130,732 searches. Those are supplied IJ-based figures, not values established by this SOP. Do not add supplementary articles to those counts or describe new-source cases as IJ cases. Recompute agency-level figures only through the authorized analysis workflow after accepted associations and deduplication, with the source scope stated clearly.

Never claim that a recipient's misconduct involved Novi data without direct evidence. Do not multiply an agency's search count by its number of articles or incidents. When reporting remaining work, distinguish agencies unsearched from discovered leads awaiting review.

## 13. Questions that genuinely require clarification

Proceed with the defaults above unless these situations arise:

- The required snapshot or roster is unavailable or conflicts with the requested population.
- The user wants to change the sharing date, research population, batch size, time window or inclusion criteria.
- A materially different incident category cannot be classified using the criteria and explicit decisions above. Save it to the unresolved queue while continuing other work.
- Publishing, importing accepted decisions, or changing IJ/notebook outputs is requested without a clear destination or authorized scope.

A paywall, missing numeric confidence, absent source incident ID, or an uncertain match is not a reason to invent data or block the whole batch. Record the limitation and continue independent work.
