"""Export analytical tables, SQL, provenance, and a reproducible narrative."""
import json
from datetime import datetime,timezone
from pathlib import Path
from .config import EXPORTS_DIR,DATASET_FILES
from .rigor import runtime_versions, fingerprint
from .analysis import export_tsv
from .agreements import agreement_findings
from .misuse import misuse_findings


def summary(frames):
    f=frames
    counts=f['matched_groups'].set_index('population').rows
    outside=int(counts['Outside network audit']);novi=int(counts['Novi organization audit'])
    cases=f['novi_documentation_detail']
    blank=int(cases.case_status.eq('Blank').sum())
    proxy=int((cases.case_status.eq('Blank') & ~cases.has_reason_suffix).sum())
    overlap=int(f['network_file_overlap'].iloc[0].shared_ids)
    periods=f['network_period_comparison'].set_index('period')
    sept=int(periods.loc['September 1–27','outside_rows'])
    imm=f['immigration_categories'].iloc[0]
    claims=f['document_claims']
    return agreement_findings(frames) + '\n' + misuse_findings(frames) + '\n' + f'''## Findings

- **{outside:,} outside-agency network-audit rows versus {novi:,} Novi-user organization-audit rows** during August 1–27, 2026 (America/Detroit): {outside/novi:,.2f} to 1. These are two defined populations from different audit types. The comparison does not measure camera hits, Novi-targeted searches, people tracked, or information returned.
- The outside rows have **{len(f['outside_agencies']):,} distinct exact organization names**. The top ten account for {f['outside_agencies'].head(10).rows.sum()/outside:.2%} of outside rows. Trimming and case-folding preserve the distinct-name count in this extract; that is not proof that each name denotes a unique parent agency.
- **821 IDs overlap between the Novi organization audit and Novi-attributed August network rows; 11 organization-audit IDs are absent from the network audit.** Shared IDs agree on time, organization, reason, search type and network scope, but other fields differ. ID overlap is not whole-row equality.
- **{int(imm.immigration_rows):,} outside rows explicitly contain “immigration” in Reason:** {int(imm.civil_rows)} civil/administrative and {int(imm.criminal_rows)} criminal-category rows. The full Novi organization export contains 3 exact civil/administrative reasons. These are purpose labels, not proof of federal involvement, hits, or unlawful conduct.
- **{blank:,}/{len(cases):,} Novi rows ({blank/len(cases):.1%}) have blank case fields.** Of those, {proxy:,} lack nonempty text following the delimiter ` - `. This is an export-format proxy; it cannot establish a policy-violation count.
- The two network exports share **{overlap:,} IDs on August 31**. Do not concatenate them without an explicit duplicate-resolution rule. The analysis keeps their primary periods separate.
- September 1–27 has **{sept:,} outside network-audit rows**, a {(sept/outside-1)*100:+.1f}% change from August 1–27. The windows have equal duration but different weekday mixes and potentially different sharing coverage; the difference cannot be attributed to a policy change.
- **{int(claims.status.eq('Matches').sum())}/{len(claims)} selected numeric claims in the prior Google document reproduce.** This validates those calculations under their definitions, not the document's legal, governance, or editorial conclusions.

## Sharing and review evidence

The event log records 196 network-share creates (104 attributed to `Auto-approved`, 92 to Tim Hartland) and 23 deletes. Actor strings do not establish affiliation, authorization, or diligence. The October 5 snapshot is a separate later observation, not a reconstruction of August access.

The supplied events include July 22 sharing settings, a September 3 change from optional to required case numbers, an Audit Assistance change to Enabled, and two September `organizationAudit` status transitions from Needs Review to Archived. These are evidence of configuration/review-related actions, not proof of adequate review or lawful downstream use. They qualify an overly broad suggestion that no review-related evidence exists.

## What remains unresolved

The original policy text and underlying FOIA responses were not supplied as local inputs to this study. Their descriptions in the Google document remain contextual claims, not independently verified findings here. The exports do not establish camera hits, recipients of subsequent data transfers, each actor's employer, or complete historical permissions. There is no September organization audit for a valid before/after assessment of Novi's case-number practice.

These are descriptive counts of supplied records, not a probability sample. No sampling confidence intervals or causal significance claims are attached. Export coverage and measurement meaning dominate the uncertainty.
'''


def write_outputs(frames,sql,independent,output_dir=EXPORTS_DIR):
    directory=Path(output_dir);directory.mkdir(parents=True,exist_ok=True)
    for name,frame in frames.items():
        export_tsv(frame,name+'.tsv',directory)
    (directory/'queries.sql').write_text('\n\n'.join(f'-- {name}\n{statement};' for name,statement in sql.items()))
    record={'executed_at_utc':datetime.now(timezone.utc).isoformat(),
      'primary_window':{'start_inclusive':'2026-08-01','end_exclusive':'2026-08-28','timezone':'America/Detroit'},
      'supplemental_window':{'start_inclusive':'2026-09-01','end_exclusive':'2026-09-28'},
      'runtime':runtime_versions(),'independent_csv_recount':independent,
      'code_sha256':{str(p.relative_to(Path(__file__).resolve().parents[1])):fingerprint(p)
                     for p in sorted(Path(__file__).parent.glob('*.py'))}}
    (directory/'run_manifest.json').write_text(json.dumps(record,indent=2)+'\n')
    (directory/'FINDINGS.md').write_text('# Novi Flock audit analysis\n\n'+summary(frames))
    # Column inventory accompanies human-written selection and counting definitions.
    docs=['# Generated table schemas\n\nSee code/EXPORTS.md for scope, selection rules, and interpretation.\n']
    for name,frame in frames.items():
        docs.append(f'## {name}.tsv\n\n{len(frame):,} data rows.\n\n| Column | pandas type |\n|---|---|')
        docs.extend(f'| `{col}` | {dtype} |' for col,dtype in frame.dtypes.items())
    (directory/'SCHEMAS.md').write_text('\n'.join(docs)+'\n')
    return directory
