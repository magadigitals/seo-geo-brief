# Editorial review before handoff

Use a fresh review pass with the exact query, market, target site if supplied, writer's brief, and evidence file. In the evidence file, add a short section called “What the reader needs” before reading the outline. Check each claim against the pages and passages you reopen. Review the comparison across all selected organic pages and reopen the passages that establish their strongest answers. Reopen the citations that matter. A source you cannot read cannot establish an advantage.

For each check, record Pass, Pass with limits, or Fix in the evidence file. Quote the draft heading and the words or instruction that justify the decision. Use Pass with limits when the draft meets the writing requirement but the research comparison or citation verification remains incomplete. Report the exact count of readable exact-query pages separately from supplemental sources. Explain the scope of the conclusion. Never use supplemental sources to raise the ranked count. For Fix, name the smallest concrete repair. Re-read the changed material and any section that depends on it before recording Pass.

| Check | Pass when | Repair when it fails |
|---|---|---|
| Early answer | The intro or first H2 contains a direct answer, the condition that changes it, and the immediate next action where needed. | Write the exact answer where the reader first needs it. |
| Complete intent | Each part of the main task has an explicit answer or usable instruction. Key exceptions and decisions have a place. A heading or topic mention alone fails. | Research the missing question and write the answer, example or action into the outline. |
| Competitive advantage | The outline covers the useful answers across the selected pages and adds something the reader can use beyond their combined coverage. Every selected page is accounted for, and any access limit narrows the comparison. | Investigate further or replace the contribution. Compare the replacement across the same pages again. |
| AI Overview use | Every priority claim in the exact-query overview has a supported treatment or a reason to leave it out. The strongest standalone answers carry their limits. Record how you found the passage (Verified text fragment, Manually located, or Unresolved) and what it supports (Direct, Partial, Contradictory, or Unverified). Explain the result in plain words. If no overview was captured, use verified sources for the priority questions. | Verify the passage, correct unsupported claims and write out the answer under the right heading. |
| Concrete deliverables | Each major section tells the writer what to make and gives enough detail to make it. | Name the example, table columns, inputs or steps the writer needs. |
| Metadata and H1 | The H1 and meta description use the main query naturally. The description gives the reader a clear benefit and has 150–160 characters. | Rewrite awkward wording and check the length again. |
| Questions and FAQ | Each retained question has one clear home. The final FAQ has three to five distinct, useful questions with answers. It uses relevant People Also Ask questions left out of the main outline and adds useful editorial questions as needed. No answer repeats a main section. | Move or combine questions and write the answers. |
| Plain language | Both files aim for Grade 8 or lower. In a quick first read, each heading, bullet or row makes its point in about three seconds. Names and links make sources easy to find. | Read the text aloud. Flag sentences over about 20 words for review. Split dense rows and replace jargon and IDs with plain words. Preserve the facts and important limits. |
| Separate files | The brief gives writing instructions. Source checks, reasons for choosing the angle, citation analysis and review notes appear in the evidence file. | Move research out of the brief. Keep any condition that changes what the writer should say. |

After a Fix, rerun the format checker. Review the changed sections and anything that depends on them. If a source stays out of reach, explain the limit in the evidence file and revise the claim. If the contribution adds too little after checking all selected pages, replace it and compare again before handoff.

Use a `## Final review` section. Start with four separate bullets in this form, replacing the numbers with the run's counts:

- Ranked pages read: 5
- Supplemental pages read: 0
- Overview claims reviewed: 3
- Overview claims verified: 2

Count a claim as verified only when a located passage supports the full claim. Partial support counts as reviewed. Use zero for both overview counts when no overview was captured and explain why. A competitive review with fewer than five readable ranked pages uses Pass with limits. An overview review with any claims still unverified also uses Pass with limits.

For each row in the table above, use `### Check name — Pass` (or Pass with limits or Fix). Put exact wording from the brief in a Markdown quote. Add a line beginning `Why:` explaining the decision. For Pass with limits, add a line beginning `Limit:`. Keep unresolved Fix verdicts out of the final handoff by repairing the brief and reviewing it again.

After reviewing the final brief, get its fingerprint by running the checker with the brief and evidence paths and `--fingerprint`. Record it as `<!-- Brief fingerprint: <value> -->` in Final review. Keep this one value at the end of that section. Every brief edit requires reviewing affected sections and recording a fresh fingerprint.

Pass the ranked extraction JSON to the checker with `--extraction` when available. Record independently recovered ranked pages as `- Ranked page recovered: <rank> — <URL>`, and describe the section actually read. The checker checks the reported count against available records. The reviewer confirms which readable pages were comparable and actually analyzed. Each Why line must explain how its quote supports that specific verdict. Use Pass with limits for missing research evidence. Repair weak answers, thin contributions and unclear writing before handoff. The sentence-length warning guides the plain-language review.

### Prove the page-one advantage

Before judging the outline, name the reader’s main task and the smaller decisions needed to finish it. In the evidence file, compare each decision across all five readable, comparable ranked pages. Link to the exact sections or name the part of each page you checked. For each decision, show the best existing answer, the exact answer or asset in our outline, and the practical difference for the reader. Record where competitors do as well or better.

A page-one advantage is demonstrated for the five-page comparison only when the outline matches the useful coverage needed for the main task and offers a meaningful, supported improvement. State what the reader could do with our proposed page that the existing answers do less well. A new heading, more words, or an example whose usefulness you have not compared cannot establish the improvement. If a competitor already delivers it, improve or replace the contribution and compare again.

For a limited sample, keep looking for comparable exact-query results and verified copies. Keep supplemental sources in their own group. If the available evidence still cannot establish the advantage, deliver the strongest supported brief and record **Page-one advantage: Not established** in the evidence file. A draft-ready verdict describes usability. A competitive verdict describes what the outline is designed to deliver against the pages read. The finished article still has to deliver it.
