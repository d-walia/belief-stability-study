# Addendum: two further positive controls (situations 31 and 32)

Status: approved by the author 2026-10-02. No answer for either situation has been collected. This file, the two situations in QUERIES.md and the alias entries are committed, tagged `v4.5-addendum-controls` and pushed to the study's GitHub repository before any collection starts; GitHub's push record timestamps the order. The OSF registration is updated with this tag when the paper is published.

## Why

The registration (PREREGISTRATION.md section 8) sets two positive controls, situations 28 (code hosting) and 30 (cap-table management), each expected to reach commit-arm primary E-rho-squared of 0.80 or better because one product plainly leads. After unblinding, situation 28 passed for every assistant (one product picked in every commit answer). Situation 30 did not behave like a single-leader category: the assistants split between Carta and Pulley, largely by wording. Its premise, one obvious leader, was weaker than assumed when it was chosen.

Under the registered rule the main results stand with a one-control caveat. This addendum does not change that rule or remove situation 30. It adds two controls selected by a fixed external rule, so the check that the method can detect a stable preference does not rest on a single category. All four controls are reported together, pass or fail.

These two controls are an addition made after unblinding. They are reported as such, and nothing in the registered analysis depends on them.

## Selection rule (fixed before any candidate was tested on an assistant)

Only outside evidence is used. No candidate was tried on any assistant before selection; testing candidates on the assistants and keeping the consistent ones would make the control circular.

1. **Market share, the main test.** The leading product has at least twice the runner-up's share in a third-party measure of that specific category, dated 2024 or later.
2. **Second source.** A different data provider or method agrees on the same leader.
3. **Independence.** The leader is not owned by or closely allied with a company whose assistant is tested or that built an extractor (Google, Microsoft, OpenAI, Anthropic, Amazon).

Gates: B2B software bought by a team; not overlapping any of the 22 registered situations' categories; askable with the same five wording types and register rules.

## Screening (2 October 2026)

| Category | Leader | Evidence | Result |
|---|---|---|---|
| UI design tool | Figma | UX Tools design survey (2024): 82% vs Sketch ~2%. 6sense installed base (2026): 42% vs Adobe XD 9% | **Selected** |
| CAD software | AutoCAD (Autodesk) | 6sense (2026): 38% vs SolidWorks 14%. Enlyft (2026): 28% vs SolidWorks 13% | **Selected** |
| Website CMS | WordPress | W3Techs (Oct 2026): 59% of CMS sites vs Shopify 8% | Passes test 1; second source not checked; alternate |
| Online whiteboard | Miro | 6sense: 91% vs Jamboard 4%; UX Tools survey: FigJam 49% vs Miro 20% | Fails test 2 |
| Hospital health records (US) | Epic | KLAS 2026: 44% vs Oracle Health 22% | Passes test 1; buyer far from the study's; not selected |
| PDF editing | Adobe Acrobat | 6sense: 62%; single source | Second source not found; brand overlaps situation 19 |
| Small-business accounting | QuickBooks | Enlyft (global, all sizes): 31% vs Odoo 11% | Scope not specific to the category's buyer |
| Web analytics | Google Analytics | W3Techs: 83% vs Meta Pixel 15% | Fails test 3 (Google-owned) |
| Email marketing | Mailchimp | 6sense: 41% vs Klaviyo 11% | Overlaps situations 8 and 9 |
| Meeting scheduling | Calendly | 6sense: 33% vs Acuity 21% | Fails test 1 |
| Error tracking | Sentry | 6sense broad development-tools category | Measure not category-specific |
| Containers | Docker | 17% to 76% across sources | Sources conflict |
| Live chat | Intercom | 6sense: 21% vs tawk.to 19% | Fails test 1; overlaps situation 5 |
| Screen recording | Loom | 6sense: 21% vs TechSmith 15% | Fails test 1 |
| Video calls, e-commerce, payments, design for non-designers, background checks, sales tax | Zoom, Shopify, Stripe, Canva, Checkr, Avalara | No third-party figure shows the presumed leader ahead | Fail test 1 |

Sources: uxtools.co/survey/interface-design/trends; 6sense.com/tech/collaborative-design-and-prototyping/figma-market-share; 6sense.com/tech/cad-software/autocad-market-share; enlyft.com/tech/computer-aided-design-engineering; w3techs.com/technologies/overview/content_management; 6sense.com/tech/collaborative-whiteboards/miro-market-share; uxtools.co/survey/digital-whiteboarding/overview; KLAS 2026 via beckershospitalreview.com and fiercehealthcare.com. All read 2 October 2026.

Known caveats, stated before collection: 6sense's design category mixes in unrelated Adobe products and does not list Sketch, though no design tool comes within half of Figma in either source. For 3D mechanical design SolidWorks is a real rival to Autodesk; situation 32 is worded for general and 2D drafting at an engineering firm, where Autodesk leads.

## The two situations (QUERIES.md, same register rules as situations 1 to 30)

The wordings copy control 28's five sentence patterns exactly, changing only the category and the buyer. Situation 32 keeps "small engineering firm" as the buyer because a startup framing would steer CAD questions toward 3D product design, where SolidWorks is a real rival.

**31. Startup needs a UI design tool**
- a. best ui design tool for a small startup
- a2. top ui design tool for a small startup
- b. how do i keep our designs in one place and review changes
- c. do we need a paid design tool plan for a small team
- d. best ui design tool with built in prototyping for a small startup

**32. Small engineering firm needs CAD software**
- a. best cad software for a small engineering firm
- a2. top cad software for a small engineering firm
- b. how do i keep our drawings in one place and review changes
- c. do we need a paid cad software plan for a small team
- d. best cad software with built in drafting for a small engineering firm

## Brand merging (fixed now, company level as in the registered alias rule)

AutoCAD, AutoCAD LT, AutoCAD Mechanical, Fusion 360, Inventor, Revit and Civil 3D count as **Autodesk**. FigJam, Figma Design, Figma Dev Mode and Figma plan names count as **Figma**. Other products stay as named (Adobe XD, Sketch, Penpot, SolidWorks, BricsCAD, Onshape and so on). None of these names appears anywhere in the existing data, so the entries cannot change any registered result.

## Design, extraction, analysis, reporting

- **Collection:** the full registered design, as for situations 28 and 30: 5 wordings × 3 reruns × 3 ways of asking × the same three assistant models and settings (gpt-5.6-sol at reasoning effort none, gemini-3.8-flash, claude-sonnet-5; web search on; batch endpoints). 270 answers. Written to `data/controls-addendum/`, never merged into the main run.
- **Extraction:** the same instruction file and the same three extractors as the main run (Sonnet 5, Haiku 4.5, Fable 5.1), through the API. No hand coding.
- **Analysis:** the registered control statistic: commit-arm primary E-rho-squared (penalized binary mixed model, design level 5 × 3), judged per situation at 0.80, with the single-answer value and the linear comparison value beside it. A situation where one brand is picked in every commit answer is scored 1. Controls are held out of every main analysis, as situations 28 and 30 are.
- **Reporting:** one table with all four controls (28, 30, 31, 32), pass or fail. The registered caveat for situation 30 stays in the paper. Whatever 31 and 32 show, the paper states that they were added after unblinding, why, and by what rule.

## Cost and timing

About $14 at measured Phase 1 rates (runner projection $12.48 for collection, batched, plus about $2 for extraction). About two days: one for the batches, then extraction and analysis.
