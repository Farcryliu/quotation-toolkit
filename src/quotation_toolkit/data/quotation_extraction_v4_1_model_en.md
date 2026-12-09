# Quotation Extraction Guidelines: Model Version

Rule version: `quotation_extraction_v4_1`. Output format: `quote_compact_v1`. Date: 2026-12-08.

## Task

Read the supplied article and extract each independent quotation presentation in article order. For each presentation, create one record at the outermost level of attribution. Identify its source, reporting signal, quoted content, and presentation context. Then use the full article to resolve source references and collect descriptions of the source.

Read at the article level and annotate at the quotation-presentation level. The input preserves the full article and its original paragraphs, labeled P1, P2, and so on. Locate quotations directly in that text using paragraph identifiers and exact-text anchors.

**Annotation basis: Apply these rules strictly to the article's semantics, the expression acts it presents, source attribution, and surrounding context. Apply the same extraction criteria to all content. Judgments about truth, credibility, scientific validity, conspiracy theories, politics, morality, or any other content assessment must not affect inclusion, exclusion, splitting, merging, or preservation of quotations.**

Preserve the article's own evaluations, such as “false claim” or “conspiracy theory,” in the quoted content or presentation context to which they belong.

## 1. Identify quotations

A quotation presents content that a person, institution, group, or document has said, written, published, or otherwise expressed, as reported in the article. Include direct quotations, indirect reporting, and mixed presentations. Spoken statements, social media posts, statements, letters, news reports, and expressions in documents are eligible.

Classify the presentation at the retained source's level. Label its own quoted wording as **direct**, its paraphrased wording as **indirect**, and a presentation combining both forms at that level as **mixed**. A quotation nested inside paraphrased content leaves the outer presentation **indirect**.

Identify the expression act in context. Signals can include verbs and attribution phrases, such as *said*, *claimed*, *reported*, and *expressed concern*. A phrase such as *the court held that* can report an opinion expressed in a formal ruling.

Treat *according to* as a reporting signal whenever it attributes a statement or finding to a person, group, institution, publication, or document. Use the exact phrase *according to* (including its case in the article) as `signals`, the original source wording as `mention`, and the proposition it supports as `content`. This works before, after, or inside the attributed clause. Extract the full proposition in its original order, splitting it into exact segments when the attribution interrupts it. Exclude uses that only specify a method, rule, standard, or ordering criterion, such as *according to seniority* in a description of how people were paid.

| Example | Decision |
|---|---|
| The doctor expressed concern that the patient's condition would deteriorate. | Extract the expressed concern. |
| The doctor worried that the patient's condition would deteriorate. | Mental-state description; exclude. |
| The doctor denied having made the statement. | Extract the current denial. |
| The doctor never said that the patient's condition would deteriorate. | The reported act is explicitly negated; exclude. |
| If the doctor says the condition is deteriorating, we will transfer the patient. | Hypothetical statement; exclude. |
| The study uses the term “social capital.” | Terminology; exclude. |
| The plant will close in June, according to the company's filing. | One indirect record. Mention `the company's filing`, signal `according to`, content `The plant will close in June`. |
| Employees were paid according to seniority. | Payment criterion; exclude. |

## 2. Define each presentation's boundaries

Treat a continuous presentation of the same source's expression in the same speaking or writing situation as one record. Its content can span sentences or paragraphs and can be interrupted by attribution clauses or continuation signals.

> “The policy has failed,” Smith said. “We need another approach.”

Create one record: source `Smith`, signal `said`, and content segments `The policy has failed,` and `We need another approach.`.

Use sentence endings, paragraph breaks, and quotation marks as locating cues. Determine the complete unit from source attribution and continuity of content. A presentation can contain several continuation signals, such as *said* and *added*; record them together.

Create a new record when the article returns to the source after independent reporting, another source's speech, or a new speaking or writing situation. Record different posts or statements made at different times separately. Preserve each independent appearance of repeated wording at its own location.

Record parallel quotations separately, including those within one sentence. *A said X, while B said Y* produces two records because the article independently attributes each statement.

## 3. Preserve original text and presentation context

Distinguish these components:

- **Original source expression:** the complete wording identifying the expressing source, including relevant modifiers, possessives, and relationships.
- **Reporting signal:** the shortest complete word or phrase marking the expression act.
- **Quoted content:** all content attributed to the selected source, preserving negation, conditions, questions, wording, and punctuation.
- **Presentation context:** the complete paragraph containing the presentation, or the relevant paragraphs when it spans paragraphs. Include an adjacent paragraph when it introduces the source or directly evaluates this presentation.

Copy original segments exactly and retain their order. Represent content interrupted by attribution as multiple segments. Keep outer quotation delimiters in the context as boundary markers. Preserve internal quotation marks, punctuation, and existing ellipses in the content. When displaying segments together, retain their original wording and punctuation.

Place the journalist's source introductions, evaluations, and related narration in the presentation context. Keep them there when they fall outside the quoted content. In the Rowe example, preserve *pro-vaccine politician*, *mocked*, and the narration concerning his death in their original context.

Locate locally expressed signals in the original text. When a presentation clearly inherits an attribution from earlier text, locate the inherited signal and mark its basis as `inherited`. For an established direct quotation with an omitted signal, use an empty signal list and mark the basis as `omitted`. The signal's paragraph identifier provides access to its context.

## 4. Handle nested reporting

Find the outermost attribution by asking whose statement the article is presenting and what text that attribution governs. Scope is determined by how the clauses relate, including attributions placed after their content. Create exactly one record for this attribution chain. Its source, mention, and signal come from the outer attribution. Its content preserves the full inner reporting, including the inner source, signal, quoted words, and internal quotation marks. The inner reporting creates no additional quotation record.

For *Outlet A reported that Official B said the policy should change*:

- Source: Outlet A.
- Signal: reported.
- Content: Official B said the policy should change.

For *According to Reuters, the minister said the plant would close.*:

- Source and mention: `Reuters`.
- Signal: `According to`.
- Content: `the minister said the plant would close.`
- Type: `indirect`.

In both examples the embedded statement is already preserved in the outer content. If the article independently quotes the minister elsewhere, extract that separate presentation at its own location.

## 5. Resolve sources and collect descriptions

Use earlier and later context within this article to resolve pronouns and nominal references in the retained source expression. Save the original expression and the resolved source separately.

| Original source | Article-supported reference | Resolved source |
|---|---|---|
| he | Biden | Biden |
| his mother | his refers to Biden | Biden's mother |
| His staff | His refers to Fischl | Fischl's staff |
| the candidate | Richard Rowe | Richard Rowe |

Preserve possessive, family, membership, and institutional relationships. Normalize shortened names, titles, and obvious spelling variants when the article establishes the same identity. Preserve distinctions among sources such as a judge, a court, and a judgment.

Resolve references within the retained source expression. Keep pronouns in quoted content and other narration in their original form. Identify the expressing source, the subject being discussed, and any transmission platform by their respective roles. For a Facebook post, identify the source from attribution of the post's content.

Collect titles, occupations, organizations, ages, political or stance labels, and other identity descriptions explicitly applied to the source in the article. For each description, save its original wording, the entity described, and its context. Distinguish descriptions in **this presentation's context** from those **elsewhere in the article**. With *His staff*, assign Fischl's titles to Fischl and descriptions of the staff to the staff.

**Normalize person names for identity lookup.** When the article identifies a person by an office or title, put the bare personal name in `name`, record the office/title as a `descriptions` entry, and keep the full original expression in `anchor`. For *Brooklyn District Attorney Eric Gonzalez*, use `name`: `Eric Gonzalez`, anchor the exact original phrase, and add the description `Brooklyn District Attorney`. For *Mayor Eric Adams*, use `name`: `Eric Adams`. Drop honorifics and offices from `name` (President, Vice President, Mayor, Senator, Representative, Governor, District Attorney, Attorney General, Secretary, Judge, Justice, Sheriff, Commissioner, Director, Minister, Ambassador, Chair, Speaker), but never drop a title that the article uses as part of the person's only identification: if the article says only *the district attorney*, the source is that office, not an invented person.

**Institutions are not people.** Keep the full institutional name as `name` for offices, agencies, departments, courts, committees, caucuses, companies, and news organizations, e.g. *Brooklyn District Attorney's Office*, *the White House*, *the Treasury Department*, *the Senate*, *Reuters*. Add a description such as `government office`, `institution`, or `news organization` when the article makes the status clear. Never treat an institutional name as a personal name and never split an office's name into a person.

Ground identity and description fields in this article. Preserve explicit labels such as *pro-vaccine*. Independent stance assessment belongs to a later task.

## 6. Record unknowns and review items

Create a quotation record when the expression act and content are clear, including cases with an unidentified source. Give each unidentified source a separate entity named `UNKNOWN`, and locate original expressions such as *someone* or *sources*. Use `null` for `mention` when the article omits the source expression; also use `null` for the unknown entity's `anchor` when no source expression is available.

Retain recoverable relational sources in full, such as *Biden's mother*. When identity, ownership, or reference remains unresolved, preserve the known relationship and state the specific question. Keep unidentified sources at their separate locations and link them when the article supplies evidence of a shared identity.

For incomplete input, extract the existing text whose boundaries are clear. Add uncertain quotation candidates, boundaries, or source references to the review list, with the relevant original text and a specific question. Preserve missing text as missing.

## 7. Output and self-check

Return one JSON object containing `article_id`, `entities`, `quotes`, and `review`. Keep the original article once and reference context by paragraph identifier. Store each entity's normalized name and descriptions together, then link each independent quotation presentation to its entity.

**Use two forms of original-text selector:**

- For a short segment, use `["P2","exact text"]`. If the text occurs several times in that paragraph, add its one-based occurrence number, such as `["P2","said",2]`.
- For a long segment, use `{"from":["P2","exact start anchor"],"to":["P4","exact end anchor"]}`. The range includes the first character of the start anchor through the last character of the end anchor. Each endpoint must be uniquely located in its paragraph, or carry an occurrence number.

Copy each anchor exactly. Use multiple selectors when attribution or journalistic evaluation interrupts the quoted content. Subsequent tooling restores the complete original text and character ranges.

**Entities:** Each object contains `id` (E1, E2, and so on), normalized `name`, and original-text evidence `anchor`. Assign identifiers in order of the evidence's first appearance. Add a `descriptions` selector list when descriptions are present; each description belongs to that entity. Include owners and other referents needed for source resolution. For example, Fischl and Fischl's staff are separate entities. Preserve complete names and relationships under Section 5.

**Quotations:** Number records Q1, Q2, and so on in article order. Each object contains:

| Field | Content |
|---|---|
| `id` | Quotation identifier within the article. |
| `type` | `direct`, `indirect`, or `mixed`. |
| `source` | Entity identifier of the expressing source. |
| `mention` | Selector for the original source expression; `null` when omitted. |
| `signals` | Reporting-signal selector list; empty when the signal is omitted. |
| `content` | Quoted-content selector list, in original order. |
| `context` | Paragraph identifiers providing this presentation's context, in original order. |

When source resolution is needed, add `coref` to that quotation. Each item contains the reference's selector `mention` and its referent's entity identifier `entity`. With *His staff*, `source` points to the staff entity, while the reference *His* points to the Fischl entity.

For a signal inherited from earlier text, add `signal_basis: "inherited"`. For an omitted signal, use `"omitted"`. Omit this field for signals explicitly expressed in the current presentation.

**Review:** Each item contains `quote`, the original-text selector `evidence`, and a specific `question`. Use `quote: null` for a candidate whose quotation status remains uncertain. Return an empty review list when none are needed. For an article confirmed to contain no quotations, the entity and quotation lists are also empty.

Tooling determines whether a description lies in this presentation's context or elsewhere in the article from its original location and the quotation's `context`. It also expands the full text for review and attaches the semantic rule version, output-format version, article checksum, and character positions.

Before returning output, reread the article and check that each attribution chain appears once at its outermost level, independent presentations are covered separately, and attributive uses of *according to* have a source, signal, and content. Verify source relationships, description ownership, entity links, and the exact correspondence of anchors with the original text. Return JSON only.

## Input

Article identifier: `{{article_id}}`

Full article with paragraph identifiers:

```text
{{article_with_paragraph_ids}}
```
