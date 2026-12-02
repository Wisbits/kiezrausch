# How a BVV paper moves through the assembly

Working notes, started 2026-10-04. Two kinds of statements are kept apart:

- **Observed**: seen in Friedrichshain-Kreuzberg OParl data or PDFs (47 recent
  papers, DS/2192/VI onwards).
- **To verify**: general knowledge of Berlin district procedure, not yet
  checked against the Bezirksverwaltungsgesetz (BezVG) or the BVV's
  Geschäftsordnung. Do not build public claims on these without checking.

## The typical path of a matter (to verify)

1. **Initiative.** A party group (Fraktion), individual district councillors,
   the district office (Bezirksamt) or residents bring something in. It gets a
   Drucksache number.
   - Motion (Antrag) or resolution from groups or councillors.
   - Proposal from the Bezirksamt: for a decision (Vorlage zur
     Beschlussfassung, e.g. a Bebauungsplan step) or for information (Vorlage
     zur Kenntnisnahme).
   - Questions: written (Kleine/Schriftliche Anfrage), oral (Mündliche
     Anfrage), major (Große Anfrage), or from residents (Einwohneranfrage).
     These get answers rather than decisions.
2. **Referral.** The plenary (BVV) either decides directly or refers the paper
   to one or more committees (Ausschüsse).
3. **Committee.** The committee discusses it, possibly amends it, and returns a
   recommendation (Beschlussempfehlung), often as its own Drucksache.
4. **Decision.** The BVV votes: adopted, adopted with changes, rejected, taken
   note of, or withdrawn. Amendments (Änderungsanträge) can change the text.
5. **Follow-up.** Many BVV decisions are requests or recommendations to the
   Bezirksamt rather than binding orders (BezVG §13, to verify). The Bezirksamt
   later reports back on what it did, typically in a new paper (interim or
   final report) that cites the original number.

So one matter usually spans several papers, and a paper can split (parts
referred to different committees) or merge (a recommendation covering several
motions). That is what a later timeline or flow view would show.

## What the Friedrichshain-Kreuzberg documents give us (observed)

- **One combined PDF per paper.** The main file is a "Drucksache-Sammeldokument".
  Page 1 has a fixed header:
  - `Drucksache: DS/2194/VI`
  - `Ursprung:` the paper type, e.g. "Vorlage zur Kenntnisnahme", "Resolution"
  - `Initiator:` a party group plus a named person, or a Bezirksamt department
  - `Beitritt:` other groups joining (often empty)
- **Beratungsfolge table**: one row per consultation, giving date, body,
  session and outcome, e.g.
  `08.09.2026 StaWo StaWo-104/VI ohne Änderungen im Ausschuss beschlossen`
  then `09.09.2026 BVV BVV-080/VI ohne Änderungen in der BVV beschlossen`.
  This is each paper's own timeline. Rows can lack an outcome (a session
  scheduled or not yet recorded), and the date can run into the body name in
  extracted text (`09.09.2026BVV`).
- **Signature line**: `Friedrichshain-Kreuzberg, den 10.09.2026` followed by the
  signing officer, e.g. the deputy chair (Stellv. Vorsteherin). Used as the
  document date.
- **A Sammeldokument holds several dated parts**: e.g. DS/2193/VI carries the
  motion signed `den 08.09.2026` by the submitter on page 2, while decided
  papers carry a page-1 decision text signed by the chair. "Document date"
  therefore needs to say which part it belongs to.
- **Numbering includes the electoral term**: `DS/2192/VI` is the sixth term
  (Wahlperiode). Older papers are cited as `DRS/1320/V`. The prefix differs
  between terms, so matching must not assume one format.
- **Cross-references are in the text, not in OParl**: papers cite other
  Drucksachen by number in their subject line or body. OParl `relatedPaper` is
  empty for all 47 sampled papers; only `consultation` and `underDirectionOf`
  references are filled.
- **Recent papers have no OParl `date`**: the PDF is the only source of dates.

## Open questions

- What happens to numbering and unfinished matters when a new electoral term
  starts? (The 2026 Berlin election was on 20 September; a seventh term
  follows.) Does unfinished business lapse?
- Committee abbreviations (e.g. StaWo): is there a reliable list per BVV in
  OParl `Organization` records?
- Do Pankow's documents follow the same Sammeldokument layout?
- Which outcome wordings (Erledigungsart) exist, and how do they map to a
  small set of stages?
