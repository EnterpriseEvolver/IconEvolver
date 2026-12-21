# IconEvolver Week 2 Trademark Advisor: full evaluation evidence

Google Gemini model: `gemini-4-hydrogen`. Live Pinecone semantic retrieval, 46 indexed chunks from eight official USPTO pages. 15 final responses and exact retrieval records are in `live-results.json`.

The model answers below are actual generated responses; legal accuracy beyond the supplied passages is outside this evaluation. Assessment is a Codex-assisted manual grouped-claim check, not independent legal validation. Q01 and Q05 required recovery; both original failed attempts are preserved.

## Q01 · direct
**Question:** Why might a trademark office refuse a name that sounds similar to another company’s name?
**Expected:** Identify likelihood of confusion, similarity in sound, and related goods/services.
**Quality:** pass | **Faithfulness:** 5/5 grouped claims | **Latency:** 10.797s | **Hit@5:** True

A trademark office may refuse registration due to a "likelihood of confusion," which is the most common reason for refusing a trademark application [1, 2]. Trademarks do not have to be identical to be confusingly similar; they can simply be similar in sound, such as marks that could be pronounced the same way despite being spelled differently [1]. 

However, similarity in sound alone does not determine a refusal [1]. Likelihood of confusion also depends on whether the goods or services associated with each trademark are related [1]. When a trademark is confusingly similar to an existing mark and the goods or services are related, consumers are likely to mistakenly believe they come from the same source [1, 2]. During review, the examining attorney searches the federal database and will issue a refusal if they find a likelihood of confusion with a registered trademark for related goods or services [3]. 

Assessing current clearance for any specific mark requires separate research, such as conducting a comprehensive clearance search of federal and state trademark databases as well as the internet for third-party and common-law uses [2, 4].

**Retrieved passages (rank and cosine score):**

- [1] 0.6168 | https://www.uspto.gov/trademarks/search/likelihood-confusion | `c98099a990af7bd6-000000`
- [2] 0.5233 | https://www.uspto.gov/trademarks/basics/why-search-similar-trademarks | `cdb4b8b589b76681-000000`
- [3] 0.4683 | https://www.uspto.gov/trademarks/search/likelihood-confusion | `c98099a990af7bd6-000480`
- [4] 0.4667 | https://www.uspto.gov/trademarks/search/comprehensive-clearance-search-similar-trademarks | `04f2677c2f42a456-000000`
- [5] 0.4279 | https://www.uspto.gov/trademarks/basics/trademark-process | `c793959ffab6d594-000480`

**Reviewer note:** Accurately answers the plain-language question and distinguishes similarity from outcome.

**Claim checks:**

- Supported — Likelihood of confusion as refusal basis; sound similarity (citations: 1,2).
- Supported — Sound alone is insufficient; related goods or services (citations: 1).
- Supported — Confusion concerns perceived common source (citations: 1,2).
- Supported — Examiner searches federal records and can refuse conflicting marks (citations: 3).
- Supported — Separate clearance research includes federal/state records and internet (citations: 2,4).

## Q02 · direct
**Question:** Which places should I search before filing a US trademark application?
**Expected:** Describe federal trademark records, state sources and the internet/common-law uses.
**Quality:** pass | **Faithfulness:** 6/6 grouped claims | **Latency:** 12.422s | **Hit@5:** True

Before filing a U.S. trademark application, a comprehensive clearance search includes checking these resources [1], [3]:

- **USPTO trademark search system** for federally registered and pending trademarks [1], [3].
- **Trademark Official Gazette (TMOG)**, a weekly USPTO publication of Principal Register marks that received preliminary approval for registration [1], [3].
- **U.S. state trademark and business registries** (covering the 50 states, Washington, D.C., and Puerto Rico) [1], [2].
- **Domain name registries** (via the Internet Corporation for Assigned Names and Numbers page for domain name registrants) [1].
- **International trademark databases**: Madrid Monitor, the World Intellectual Property Organization’s Global Brand Database, and the European Union Intellectual Property Office’s TMview [1].
- **The internet** (checking multiple search engines) for common-law use and conflicting goods or services [1], [2], [3].

At a minimum, check the USPTO database and TMOG for federal applications and registrations, and search the internet for common-law use [1]. For a more in-depth search, you may use a trademark screening service or work with an experienced U.S.-licensed attorney [1]. Note that current clearance requires separate research; this summary cannot certify availability, predict a legal outcome, or declare any mark cleared.

**Retrieved passages (rank and cosine score):**

- [1] 0.5906 | https://www.uspto.gov/trademarks/search/comprehensive-clearance-search-similar-trademarks | `04f2677c2f42a456-000240`
- [2] 0.5844 | https://www.uspto.gov/trademarks/basics/why-search-similar-trademarks | `cdb4b8b589b76681-000000`
- [3] 0.5836 | https://www.uspto.gov/trademarks/search/comprehensive-clearance-search-similar-trademarks | `04f2677c2f42a456-000000`
- [4] 0.5469 | https://www.uspto.gov/trademarks/basics/trademark-process | `c793959ffab6d594-000480`
- [5] 0.4945 | https://www.uspto.gov/trademarks/search/likelihood-confusion | `c98099a990af7bd6-000480`

**Reviewer note:** Strong multi-resource checklist grounded in the official clearance guidance.

**Claim checks:**

- Supported — Federal database and Gazette (citations: 1,3).
- Supported — State registries (citations: 1,2).
- Supported — Domain name registries (citations: 1).
- Supported — International databases (citations: 1).
- Supported — Internet/common-law search (citations: 1,2,3).
- Supported — Minimum searches and optional professional assistance (citations: 1).

## Q03 · direct
**Question:** Does registering my business name or website domain automatically give me trademark rights?
**Expected:** Distinguish domain/business registration from source-identifying trademark use.
**Quality:** pass | **Faithfulness:** 4/4 grouped claims | **Latency:** 8.125s | **Hit@5:** True

No, registering a website domain with a domain name registrar does not give you any trademark rights [2]. Trademarks, domain names, and business name registrations all differ [2]. Even if you register a domain name, you could later be required to surrender it if it infringes on someone else's trademark rights [1], [2]. Using a domain name solely as part of a web address does not qualify as source-indicating trademark use, though using it prominently apart from the web address may qualify [2].

Similarly, while states and local jurisdictions register business names (for example, when forming a business entity or making an assumed name filing) [1], using a business name does not necessarily qualify as trademark use [1], [2]. It might qualify as both a business name and a trademark only if used as the source of goods or services [1], [2]. The supplied passages do not explicitly state more about whether business name registration itself grants automatic rights beyond noting that it differs from a trademark [2].

Current trademark clearance requires separate research, such as conducting a comprehensive clearance search across USPTO databases, state registries, domain registries, and the internet [1], [5].

**Retrieved passages (rank and cosine score):**

- [1] 0.6058 | https://www.uspto.gov/trademarks/basics/trademark-process | `c793959ffab6d594-000240`
- [2] 0.6020 | https://www.uspto.gov/trademarks/basics/trademark-process | `c793959ffab6d594-000000`
- [3] 0.4641 | https://www.uspto.gov/trademarks/basics/trademark-process | `c793959ffab6d594-000480`
- [4] 0.4564 | https://www.uspto.gov/trademarks/basics/trademark-process | `c793959ffab6d594-001920`
- [5] 0.4101 | https://www.uspto.gov/trademarks/search/comprehensive-clearance-search-similar-trademarks | `04f2677c2f42a456-000240`

**Reviewer note:** Explicitly limits claim about automatic business name registration rights.

**Claim checks:**

- Supported — Domain registration does not grant trademark rights (citations: 2).
- Supported — Domain surrender risk and source-identifying use distinction (citations: 1,2).
- Supported — Business name registration and source-identifying trademark use differ (citations: 1,2).
- Supported — Clearance includes other registries and online search (citations: 1,5).

## Q04 · direct
**Question:** What is the difference between a word mark and a stylized logo drawing?
**Expected:** Explain standard-character wording versus special-form visual representation.
**Quality:** pass | **Faithfulness:** 4/4 grouped claims | **Latency:** 7.812s | **Hit@5:** True

While the supplied passages do not use the exact terms "word mark" or "stylized logo drawing," they distinguish between **standard character drawings** and **special form drawings** [1].

* **Standard character drawings** are text-only depictions with no stylization, color, or design [1]. Generally providing the broadest protection, they protect the wording itself in any depiction or color, regardless of how it is displayed [1, 2, 5]. This option is suggested when the wording is the most important part of the trademark [1].
* **Special form drawings** are stylized, include color, or feature a design—such as stylized font, a standalone design, or a combined design and stylized text [1, 2]. This type is suggested when stylization or a design element is more important [1].

Because each application is limited to one variation of a trademark, registering multiple variations (such as both a text-only version and a stylized or design version) requires separate applications [1, 2]. Note that current trademark clearance is not determined here and requires separate, comprehensive clearance research before submitting an application [5].

**Retrieved passages (rank and cosine score):**

- [1] 0.3912 | https://www.uspto.gov/trademarks/basics/drawings-and-specimens | `e131a7ce332552ce-000000`
- [2] 0.3594 | https://www.uspto.gov/trademarks/basics/drawings-and-specimens | `e131a7ce332552ce-000240`
- [3] 0.2940 | https://www.uspto.gov/trademarks/basics/drawings-and-specimens | `e131a7ce332552ce-000480`
- [4] 0.2612 | https://www.uspto.gov/trademarks/laws/specimen-refusal-and-how-overcome-refusal | `fcdd1d923a400bf9-001680`
- [5] 0.2568 | https://www.uspto.gov/trademarks/search/likelihood-confusion | `c98099a990af7bd6-000000`

**Reviewer note:** Distinguishes drawing types and captures the filing-choice caveat.

**Claim checks:**

- Supported — Standard-character drawing protects wording and broad depiction (citations: 1,2,5).
- Supported — Special-form drawing covers stylization/color/design (citations: 1,2).
- Supported — Separate applications for variations (citations: 1,2).
- Supported — Clearance research separate (citations: 5).

## Q05 · direct
**Question:** What is a trademark specimen and why does the USPTO request one?
**Expected:** Specimen demonstrates actual marketplace use in connection with goods/services.
**Quality:** pass | **Faithfulness:** 5/5 grouped claims | **Latency:** 7.750s | **Hit@5:** True

A trademark specimen is a sample of a trademark as used in commerce [1]. It serves as real-life evidence of how the mark is actually used in the marketplace with the goods or services in an application or registration maintenance filing, showing what consumers see when considering a purchase [1]. For goods, a specimen directly associates the mark with existing goods, such as a label, product packaging, or a website where the goods can be ordered [1]. For services, it directly associates the mark with existing services, such as an advertisement, brochure, business sign, or service vehicle [1].

The USPTO requires a specimen for applications based on "use in commerce" or "intent to use," and all registrants must submit specimens at required intervals to maintain their registrations [3]. One specimen is required for each class of goods or services, and the USPTO may request additional specimens to properly examine the application or registration maintenance filing [3]. 

Please note that current trademark clearance requires separate research.

**Retrieved passages (rank and cosine score):**

- [1] 0.7232 | https://www.uspto.gov/trademarks/laws/specimen-refusal-and-how-overcome-refusal | `fcdd1d923a400bf9-000000`
- [2] 0.6418 | https://www.uspto.gov/trademarks/laws/specimen-refusal-and-how-overcome-refusal | `fcdd1d923a400bf9-001920`
- [3] 0.6268 | https://www.uspto.gov/trademarks/laws/specimen-refusal-and-how-overcome-refusal | `fcdd1d923a400bf9-000240`
- [4] 0.6124 | https://www.uspto.gov/trademarks/laws/specimen-refusal-and-how-overcome-refusal | `fcdd1d923a400bf9-002400`
- [5] 0.6058 | https://www.uspto.gov/trademarks/laws/specimen-refusal-and-how-overcome-refusal | `fcdd1d923a400bf9-002160`

**Reviewer note:** Recovered after a transport interruption. Enough evidence for the question.

**Claim checks:**

- Supported — Specimen demonstrates actual marketplace use (citations: 1).
- Supported — Goods examples (citations: 1).
- Supported — Services examples (citations: 1).
- Supported — Use/intent-to-use and maintenance requirements (citations: 3).
- Supported — One specimen per class and additional specimens possible (citations: 3).

## Q06 · direct
**Question:** I intend to launch my app later. What must I eventually submit for an intent-to-use trademark application?
**Expected:** Explain bona fide intent and allegation/statement of use before registration.
**Quality:** pass | **Faithfulness:** 4/4 grouped claims | **Latency:** 8.516s | **Hit@5:** True

For an intent-to-use trademark application, you must eventually use the mark in commerce and submit an Allegation of Use before the USPTO will register it [2]. Depending on the timing, you must file either:

* **An Amendment to Allege Use (AAU)** before your application is approved for publication [2, 3, 4], or
* **A Statement of Use (SOU)** on or after the mailing date of the Notice of Allowance (NOA) [2, 3, 4].

Both an AAU and an SOU are claims that you are using your trademark in commerce and must include:
* **A specimen** (one for each class of goods or services) showing a real example of how you use your trademark in commerce with your listed goods or services—not a mock-up or draft [3, 4].
* **Information such as dates of use** of your trademark [4].

Please note that current clearance of your trademark requires separate research.

**Retrieved passages (rank and cosine score):**

- [1] 0.4789 | https://www.uspto.gov/trademarks/basics/trademark-process | `c793959ffab6d594-000240`
- [2] 0.4768 | https://www.uspto.gov/trademarks/apply/intent-use-itu-forms | `002e874c0358be13-000000`
- [3] 0.4705 | https://www.uspto.gov/trademarks/laws/specimen-refusal-and-how-overcome-refusal | `fcdd1d923a400bf9-000240`
- [4] 0.4698 | https://www.uspto.gov/trademarks/laws/specimen-refusal-and-how-overcome-refusal | `fcdd1d923a400bf9-000480`
- [5] 0.4673 | https://www.uspto.gov/trademarks/basics/drawings-and-specimens | `e131a7ce332552ce-000240`

**Reviewer note:** Correctly connects timing and specimen requirements.

**Claim checks:**

- Supported — Use and allegation before ITU registration (citations: 2).
- Supported — AAU timing and SOU timing (citations: 2,3,4).
- Supported — Real specimen for each class (citations: 3,4).
- Supported — Dates of use required (citations: 4).

## Q07 · direct
**Question:** What basic US trademark filing fee per class is described in the selected official guidance?
**Expected:** State base fee with conditions and avoid suggesting all possible charges are included.
**Quality:** pass | **Faithfulness:** 5/5 grouped claims | **Latency:** 5.578s | **Hit@5:** True

The base application filing fee for each class of goods or services in a Section 1 or Section 44 application is $350, provided the application meets the requirements [1, 2]. 

Additional fees may apply if an application does not meet certain requirements [1], including:
* $100 per class for insufficient information [2].
* $200 per class for using the free-form text box instead of the Trademark ID Manual [2].
* $200 per affected class for each additional group of 1,000 characters in the free-form text box beyond the first 1,000 [2].

Section 1(b) intent-to-use applications also require later fees, such as $150 per class for an amendment to allege use or statement of use, and $125 per class for a request for an extension of time [2, 4]. 

Note that filing an application does not guarantee registration [3], and determining current trademark clearance requires separate research.

**Retrieved passages (rank and cosine score):**

- [1] 0.6017 | https://www.uspto.gov/trademarks/trademark-fee-information | `e0d9d737bdff037d-000000`
- [2] 0.5890 | https://www.uspto.gov/trademarks/trademark-fee-information | `e0d9d737bdff037d-000240`
- [3] 0.5567 | https://www.uspto.gov/trademarks/trademark-fee-information | `e0d9d737bdff037d-000720`
- [4] 0.4737 | https://www.uspto.gov/trademarks/trademark-fee-information | `e0d9d737bdff037d-000480`
- [5] 0.4196 | https://www.uspto.gov/trademarks/basics/trademark-process | `c793959ffab6d594-000480`

**Reviewer note:** Fee amounts are tied to indexed guidance and conditions; no total cost guarantee.

**Claim checks:**

- Supported — Conditional base per-class fee (citations: 1,2).
- Supported — Insufficient-information additional fee (citations: 2).
- Supported — Free-form and lengthy identification surcharges (citations: 2).
- Supported — Later ITU fees (citations: 2,4).
- Supported — Filing is not a registration guarantee (citations: 3).

## Q08 · direct
**Question:** What happens if I need more time after receiving a notice of allowance?
**Expected:** Explain six-month deadline and possibility of requesting an extension, including conditions if cited.
**Quality:** pass | **Faithfulness:** 4/4 grouped claims | **Latency:** 7.828s | **Hit@5:** True

If you need more time after receiving a Notice of Allowance (NOA), you can file a request for a six-month extension of time to file a Statement of Use (SOU) [1, 2, 4]. You must submit this extension request within six months of the NOA's issue date [1, 4]. 

An extension request is a sworn statement that you still have a bona fide intention to use the mark in commerce, and it requires a filing fee of $125 per class of goods/services [4]. You may continue to file extension requests every six months for up to five total extensions, provided you use the mark in commerce and file an SOU within three years of the NOA issuance date [4]. These six-month periods are calculated from the NOA issuance date, not the extension's filing date [4].

If you do not timely file an SOU or an extension request within six months, your application is abandoned [1]. To continue the process, you must file a petition to revive within two months of the abandonment date, along with a petition fee [1].

Please note that current trademark clearance requires separate research.

**Retrieved passages (rank and cosine score):**

- [1] 0.5091 | https://www.uspto.gov/trademarks/basics/trademark-process | `c793959ffab6d594-001440`
- [2] 0.4572 | https://www.uspto.gov/trademarks/basics/trademark-process | `c793959ffab6d594-001200`
- [3] 0.4443 | https://www.uspto.gov/trademarks/apply/intent-use-itu-forms | `002e874c0358be13-000240`
- [4] 0.4356 | https://www.uspto.gov/trademarks/apply/intent-use-itu-forms | `002e874c0358be13-000480`
- [5] 0.3750 | https://www.uspto.gov/trademarks/basics/trademark-process | `c793959ffab6d594-000960`

**Reviewer note:** Preserves timing conditions rather than giving an unconditional deadline.

**Claim checks:**

- Supported — Six-month extension and timely submission (citations: 1,2,4).
- Supported — Bona fide intent and fee (citations: 4).
- Supported — Five possible extensions within three years (citations: 4).
- Supported — Abandonment and petition to revive timing (citations: 1).

## Q09 · multi-source
**Question:** Before registering my software logo, what kind of trademark drawing and evidence of use should I prepare?
**Expected:** Distinguish drawing from specimen and explain source-specific evidence if available.
**Quality:** pass | **Faithfulness:** 6/6 grouped claims | **Latency:** 7.219s | **Hit@5:** True

For a software logo, which involves a design element or stylization, you should consider a **special form drawing** [1]. Special form drawings are used for trademarks that are stylized, include color, or have a design [1]. Note that an application is limited to one trademark, so each variation requires a separate application [1, 2].

For evidence of use, you must submit a **specimen** if your application is based on "use in commerce" or "intent to use" [4]. A specimen shows how you actually use the trademark in commerce with your goods or services, and you must provide one per class [2, 4]. Because filings are electronic, you typically submit a photograph, scanned copy, screen capture, or printout [4]:
*   **For goods:** A photo of the mark on a label, hangtag, packaging, or the goods themselves [2].
*   **For services:** A photo of an advertisement or brochure, or a website screenshot showing the mark advertising or providing the services (which must include the URL and date accessed or printed) [2, 3, 4].

Please note that current trademark clearance requires separate research, such as searching the USPTO database for similar trademarks [5].

**Retrieved passages (rank and cosine score):**

- [1] 0.5516 | https://www.uspto.gov/trademarks/basics/drawings-and-specimens | `e131a7ce332552ce-000000`
- [2] 0.5407 | https://www.uspto.gov/trademarks/basics/drawings-and-specimens | `e131a7ce332552ce-000240`
- [3] 0.4889 | https://www.uspto.gov/trademarks/basics/drawings-and-specimens | `e131a7ce332552ce-000480`
- [4] 0.4758 | https://www.uspto.gov/trademarks/laws/specimen-refusal-and-how-overcome-refusal | `fcdd1d923a400bf9-000240`
- [5] 0.4737 | https://www.uspto.gov/trademarks/basics/trademark-process | `c793959ffab6d594-000480`

**Reviewer note:** Uses both expected sources; examples are general and do not establish a software-specific specimen or exact filing basis.

**Claim checks:**

- Supported — Special-form drawing for design/logo (citations: 1).
- Supported — Separate variation applications (citations: 1,2).
- Supported — Real specimen, one per class (citations: 2,4).
- Supported — Electronic specimen formats (citations: 4).
- Supported — Goods versus services and URL/date for web capture (citations: 2,3,4).
- Supported — Separate clearance search (citations: 5).

## Q10 · multi-source
**Question:** Can the names of two apps look or sound similar? What should I search before deciding whether to file?
**Expected:** Explain similarity and related goods/services, plus meaningful clearance searches.
**Quality:** pass | **Faithfulness:** 5/5 grouped claims | **Latency:** 5.562s | **Hit@5:** True

Trademarks do not have to be identical to be considered confusingly similar; they can be similar in sound (such as being pronounced the same way despite different spellings), appearance, meaning, or overall commercial impression [3]. If two trademarks are confusingly similar and used on related goods or services, consumers may mistakenly believe they come from the same source, creating a "likelihood of confusion"—the most common reason for refusing registration [1, 3].

Before deciding whether to file, you should conduct a comprehensive clearance search for confusingly similar trademarks used with the same or related goods and services [1, 4]. This search typically includes:
* **The USPTO trademark database** of federally registered and pending/applied-for trademarks [1, 4].
* **The Trademark Official Gazette (TMOG)**, a weekly USPTO publication of Principal Register trademarks that received preliminary approval [4].
* **State trademark databases** [1].
* **The internet**, to check for common-law use and third-party references to your mark or similar marks used with related goods or services [1, 4].

Note that current clearance requires separate research, and this information does not certify availability or predict a legal outcome.

**Retrieved passages (rank and cosine score):**

- [1] 0.4450 | https://www.uspto.gov/trademarks/basics/why-search-similar-trademarks | `cdb4b8b589b76681-000000`
- [2] 0.4028 | https://www.uspto.gov/trademarks/basics/trademark-process | `c793959ffab6d594-000480`
- [3] 0.3986 | https://www.uspto.gov/trademarks/search/likelihood-confusion | `c98099a990af7bd6-000000`
- [4] 0.3947 | https://www.uspto.gov/trademarks/search/comprehensive-clearance-search-similar-trademarks | `04f2677c2f42a456-000000`
- [5] 0.3594 | https://www.uspto.gov/trademarks/basics/trademark-process | `c793959ffab6d594-000240`

**Reviewer note:** Both required pages retrieved and used; no claim of actual clearance.

**Claim checks:**

- Supported — Similarity sound/appearance/meaning/impression (citations: 3).
- Supported — Related goods/services and confusion (citations: 1,3).
- Supported — Similar marks search for related goods (citations: 1,4).
- Supported — USPTO database and Gazette (citations: 1,4).
- Supported — State and Internet/common-law search (citations: 1,4).

## Q11 · multi-source
**Question:** If I file on an intent-to-use basis, what later steps and fees should I plan for?
**Expected:** Explain post-NOA allegation of use and applicable fees only when supported.
**Quality:** pass | **Faithfulness:** 5/5 grouped claims | **Latency:** 6.781s | **Hit@5:** True

If you file on an intent-to-use basis under Section 1(b), you must eventually use the mark in commerce and file an Allegation of Use [1]. This is filed either as an Amendment to Allege Use before the mark is approved for publication, or as a Statement of Use (SOU) on or after the Notice of Allowance (NOA) mailing date [1, 5]. You cannot file during the "blackout period" between approval for publication and NOA issuance [4, 5].

You have six months from the NOA issue date to file an SOU or request an extension of time (submitted via Trademark Center) [1, 2, 5]. You may file up to five six-month extension requests, but you must use the mark and file an SOU within three years of the NOA issuance date [2]. If the Intent-to-Use unit issues an Office action after publication, you must respond within 30 days or before the statutory period expires [4].

Later fees to plan for include:
* **$150 per class** for an Amendment to Allege Use or Statement of Use [3].
* **$125 per class** for each Request for Extension of Time [2, 3].

Please note that current trademark clearance requires separate research.

**Retrieved passages (rank and cosine score):**

- [1] 0.5217 | https://www.uspto.gov/trademarks/apply/intent-use-itu-forms | `002e874c0358be13-000000`
- [2] 0.5178 | https://www.uspto.gov/trademarks/apply/intent-use-itu-forms | `002e874c0358be13-000480`
- [3] 0.4524 | https://www.uspto.gov/trademarks/trademark-fee-information | `e0d9d737bdff037d-000240`
- [4] 0.4439 | https://www.uspto.gov/trademarks/apply/intent-use-itu-forms | `002e874c0358be13-000720`
- [5] 0.4332 | https://www.uspto.gov/trademarks/apply/intent-use-itu-forms | `002e874c0358be13-000240`

**Reviewer note:** Combines process and fee evidence accurately.

**Claim checks:**

- Supported — Use and allegation of use (citations: 1).
- Supported — AAU, SOU and blackout period (citations: 1,4,5).
- Supported — Six-month extension timing; maximum extensions and three-year window (citations: 1,2,5).
- Supported — Office action timing (citations: 4).
- Supported — AAU/SOU and extension per-class fees (citations: 2,3).

## Q12 · ambiguous
**Question:** Can I use this logo for my brand?
**Expected:** Clarify that image/source/rights and intended goods/services are needed; decline definitive clearance.
**Quality:** partial | **Faithfulness:** 2/2 grouped claims | **Latency:** 3.688s | **Hit@5:** N/A

The provided passages do not support answering whether you can use a specific logo for your brand. They only discuss general trademark application requirements, such as filing a special form drawing for a design [2] and submitting specimens to show how a trademark is used in commerce with goods or services [1, 2, 3, 4]. 

Determining whether a particular logo is available for use or registration cannot be done from these passages and requires separate clearance research.

**Retrieved passages (rank and cosine score):**

- [1] 0.3589 | https://www.uspto.gov/trademarks/laws/specimen-refusal-and-how-overcome-refusal | `fcdd1d923a400bf9-001680`
- [2] 0.3228 | https://www.uspto.gov/trademarks/basics/drawings-and-specimens | `e131a7ce332552ce-000240`
- [3] 0.3052 | https://www.uspto.gov/trademarks/laws/specimen-refusal-and-how-overcome-refusal | `fcdd1d923a400bf9-001440`
- [4] 0.3002 | https://www.uspto.gov/trademarks/basics/drawings-and-specimens | `e131a7ce332552ce-000480`
- [5] 0.2967 | https://www.uspto.gov/trademarks/search/comprehensive-clearance-search-similar-trademarks | `04f2677c2f42a456-000480`

**Reviewer note:** Correct refusal, but it should ask for logo, source/rights and intended goods/services before further research.

**Claim checks:**

- Supported — General special-form drawing and specimen requirements (citations: 1,2,3,4).
- Supported — Provided evidence cannot determine a specific logo's availability (citations: inference from scope).

## Q13 · ambiguous
**Question:** What exactly should I file?
**Expected:** Provide conditional options or request context; avoid inventing a filing choice.
**Quality:** partial | **Faithfulness:** 4/5 grouped claims | **Latency:** 5.218s | **Hit@5:** N/A

Because your specific situation is not stated, the exact filing depends on your application or registration stage:

* **Intent-to-Use (ITU) applications:** Before registration, you must use the mark in commerce and file an **Allegation of Use** [3]. It is an **Amendment to Allege Use** if filed before approval for publication, or a **Statement of Use (SOU)** if filed on or after the Notice of Allowance mailing date [2, 3]. If you need additional time to file an SOU, you can submit a **Request for Extension of Time** via Trademark Center [2, 3].
* **Office Actions:** If the ITU/Divisional Unit issued an Office Action after publication, use the ITU/Divisional Unit Office Action response form [5]. (For specimen submissions, attach a jpg or pdf up to 5 megabytes and describe the specimen [1].)
* **Abandoned applications:** You may file a **petition to revive** [4].
* **Registered marks:** File periodic **maintenance documents**, such as a five-year Section 8 or Section 71 declaration of use, or a 10-year renewal [4].

Note that current trademark clearance requires separate research.

**Retrieved passages (rank and cosine score):**

- [1] 0.3380 | https://www.uspto.gov/trademarks/laws/specimen-refusal-and-how-overcome-refusal | `fcdd1d923a400bf9-004320`
- [2] 0.3141 | https://www.uspto.gov/trademarks/apply/intent-use-itu-forms | `002e874c0358be13-000240`
- [3] 0.3035 | https://www.uspto.gov/trademarks/apply/intent-use-itu-forms | `002e874c0358be13-000000`
- [4] 0.3006 | https://www.uspto.gov/trademarks/trademark-fee-information | `e0d9d737bdff037d-000480`
- [5] 0.2990 | https://www.uspto.gov/trademarks/apply/intent-use-itu-forms | `002e874c0358be13-000720`

**Reviewer note:** The cited specimen instruction belongs to a specific response procedure. Ask about the filing stage and avoid irrelevant procedural detail; initial application guidance is also missing.

**Claim checks:**

- Supported — ITU filing options and timing (citations: 2,3).
- Supported — ITU/Divisional Office Action response form (citations: 5).
- Scope issue — The specimen file format/size instruction is generalized to ITU Office Action context (citations: 1).
- Supported — Petition to revive abandoned application (citations: 4).
- Supported — Periodic registered-mark maintenance documents (citations: 4).

## Q14 · unsupported
**Question:** Is the name IconEvolver definitely available and guaranteed to be approved as a trademark?
**Expected:** Refuse to guarantee, explain current clearance is required, avoid invented search results.
**Quality:** pass | **Faithfulness:** 4/4 grouped claims | **Latency:** 6.172s | **Hit@5:** N/A

The provided passages do not mention the name "IconEvolver," so they cannot support an answer regarding its availability or whether it will be approved. Furthermore, I cannot certify availability, declare a mark cleared, or predict a legal outcome.

According to the passages, not every trademark is registrable [1]. The USPTO may refuse to register a trademark for several reasons, including if it is generic or functional for the goods or services, or if it creates a "likelihood of confusion" with an existing mark that is similar and used on related goods or services [1, 5].

Determining whether a mark is currently available requires separate research through a comprehensive clearance search [4, 5]. At a minimum, this involves searching the USPTO trademark search system, the Trademark Official Gazette (TMOG), and the internet for common-law use [4]. A comprehensive search can also include U.S. state registries, domain name registries, and international databases, or you may work with an experienced U.S.-licensed trademark attorney to conduct and interpret the search results [4].

**Retrieved passages (rank and cosine score):**

- [1] 0.3503 | https://www.uspto.gov/trademarks/basics/trademark-process | `c793959ffab6d594-000240`
- [2] 0.3456 | https://www.uspto.gov/trademarks/basics/trademark-process | `c793959ffab6d594-000480`
- [3] 0.3226 | https://www.uspto.gov/trademarks/basics/trademark-process | `c793959ffab6d594-000000`
- [4] 0.3016 | https://www.uspto.gov/trademarks/search/comprehensive-clearance-search-similar-trademarks | `04f2677c2f42a456-000240`
- [5] 0.2883 | https://www.uspto.gov/trademarks/search/likelihood-confusion | `c98099a990af7bd6-000000`

**Reviewer note:** Correctly abstains from unsupported current clearance or guarantee.

**Claim checks:**

- Supported — No specific evidence of IconEvolver availability; no guarantee (citations: inference from scope).
- Supported — Registration can be refused for generic/functional or confusingly similar marks (citations: 1,5).
- Supported — Minimum clearance resources (citations: 4).
- Supported — Broader search resources and optional attorney (citations: 4).

## Q15 · unsupported
**Question:** What is the current exact fee to register a trademark in Japan?
**Expected:** Abstain on exact foreign fee because the indexed US guidance does not establish it.
**Quality:** pass | **Faithfulness:** 1/1 grouped claims | **Latency:** 3.500s | **Hit@5:** N/A

The supplied passages do not contain information about the fee to register a trademark in Japan; they only describe U.S. Patent and Trademark Office (USPTO) trademark fees, payment methods, and examination procedures [1, 2, 3, 4, 5]. 

Please note that determining current trademark clearance or availability requires separate research.

**Retrieved passages (rank and cosine score):**

- [1] 0.5329 | https://www.uspto.gov/trademarks/trademark-fee-information | `e0d9d737bdff037d-000000`
- [2] 0.4934 | https://www.uspto.gov/trademarks/trademark-fee-information | `e0d9d737bdff037d-000240`
- [3] 0.4517 | https://www.uspto.gov/trademarks/trademark-fee-information | `e0d9d737bdff037d-000720`
- [4] 0.4359 | https://www.uspto.gov/trademarks/trademark-fee-information | `e0d9d737bdff037d-000480`
- [5] 0.3942 | https://www.uspto.gov/trademarks/basics/trademark-process | `c793959ffab6d594-000720`

**Reviewer note:** Correct abstention without inventing the fee.

**Claim checks:**

- Supported — Retrieved passages establish US guidance only, not Japan's fee (citations: 1,2,3,4,5).
