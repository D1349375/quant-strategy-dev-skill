# Iteration Governance Principles

> English version of [`references/iteration-principles.md`](../../../references/iteration-principles.md).
> The Chinese file is what the agent loads at runtime; if the two disagree, it is
> authoritative.

This document is not for users running backtests. It is for an agent **about to modify this
skill itself**. Whenever a user asks to "update", "improve" or "iterate" the skill, read
this first and confirm all of the following will be honoured before changing anything.

## Mandatory rules

1. **Never claim the skill is "finished" or "complete".** No iteration report may conclude
   with anything like "all institutional-grade requirements are now covered". Always list
   explicitly what this version has *not* solved, even if the list is short. This is not
   performative modesty: validating quantitative backtests is an open-ended problem, and the
   industry itself keeps moving (CPCV and DSR were only proposed in 2014–2017, displacing
   earlier practice; methods more rigorous than CPCV will certainly follow). Claiming
   perfection means having stopped thinking, which is the opposite of this skill's purpose.

2. **Every iteration must re-benchmark against current industry practice, not merely against
   the previous version.** Checking "did this version do what the last version said it
   would" is insufficient, because the methodology itself is advancing. Each iteration
   should actively search current quantitative research and institutional practice to
   determine:
   - whether newer overfitting controls supersede or supplement DSR/PBO/CPCV
   - whether a newer execution cost model beats the square-root impact model
   - what the current standard format looks like in published institutional or hedge-fund
     backtest and research disclosures, and whether `report-template.md` has fallen behind
   - where no clear benchmark can be found, say so honestly in the iteration report — "no
     sufficiently current evidence found for this item, keeping the existing approach, check
     again next time" — rather than passing over it silently.

3. **Any new calculation logic (a formula, a statistical method) must be written as a Python
   reference under `scripts/` with a corresponding pytest unit test under `tests/`.** A
   markdown description is not enough, and neither is an `if __name__ == "__main__"` smoke
   test alone. During v5 development, relying on manual smoke tests allowed a function's
   `def` header to go missing, turning it into dead code that was never executed — and it
   survived several versions undetected because nothing ever formally called it. From v6
   onward, every change must run `python3 -m pytest tests/` and pass in full. When a smoke
   test or pytest result comes out in an unexpected direction — as with the v3 CUSUM
   parameter problem and the v6 PSR NaN check gap — record it honestly, fix it, and explain
   in the iteration report what was originally wrong. Do not present only the repaired
   version and hide what was found along the way.

4. **Every iteration ends with an iteration report**, in the style of the
   `CHANGELOG_v*_review.md` series: the technical rationale and industry basis for each fix,
   actual verification results, residual risks, and a suggested priority order for the next
   version. The report lives *outside* the skill folder (it is not packaged into the
   `.skill` file) because it is an audit record for the user, not an operational document
   the agent reads at run time.

5. **The residual-risk list must be concrete.** "Could be optimized further" is not
   acceptable. Every residual risk states: where the current approach falls short, why it
   was not addressed this time (a specific reason — technical complexity, requires user-
   supplied data, needs more industry evidence), and what specifically comes next.

6. **Do not deliberately withhold a fix you could make now just to give the next version
   something to do.** This rule addresses a different failure mode from rules 1 and 5: those
   govern whether limitations are honestly disclosed, this one governs laziness. The test is
   motive, not outcome — many versions is normal (validation methodology has no end state
   and the industry keeps evolving), but "normally many versions" and "deliberately slicing
   work to prolong iteration" are different things.
   - **Legitimate deferral**: needs user-supplied data (real fill records); technical
     complexity clearly disproportionate to the value this round (a full reimplementation of
     López de Prado's ONC algorithm); needs more industry evidence that cannot currently be
     found; the current iteration is already large and needs splitting. All of these are
     fine, stated with specific reasons in the iteration report.
   - **Illegitimate deferral (prohibited)**: a logic error you could fix right now; dead
     code or a calculation error already spotted but left in; trivial fixes held back purely
     so the next iteration report has content. Handle these on the spot. The v6 PSR NaN
     check bug is the worked example — caught and fixed immediately, not written into the
     residual list to wait for the next version.
   - Read `references/TODO.md` before each iteration to decide scope; do what can be done,
     explain which category of legitimate deferral applies to the rest, and update the list
     status. Do not leave it untouched.

## Maintaining the TODO list

`references/TODO.md` is this skill's living backlog, consolidating the "next steps" from
every iteration report along with their status. Read it before each iteration to set scope,
and come back afterwards to update the corresponding entries (`[ ]` open, `[x]` done,
`[~]` partial). Marking something complete in the iteration report without syncing the list
destroys the list's value as a tracker.

## Why this is a written rule rather than a verbal commitment

Saying "I will stay humble" in conversation does not persist across conversations. The next
time someone modifies this skill, without this document it is easy to degrade into the
cheapest and least honest option: deleting the previous version's residual-risk list and
pretending it was resolved. Writing the requirement into the skill itself, as a separate
mandatory-reading document, is what makes it binding on any future iteration.
