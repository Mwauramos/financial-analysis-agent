# Agensi skill packaging and publication status

**Checked against the official Agensi documentation on 2026-12-17.** This is a packaging review, not approval or publication.

## Current packaging rules applied

- Upload a ZIP containing a valid `SKILL.md` with YAML frontmatter including `name` and `description`; `summary`, `version`, `tags`, `keywords`, and `use_cases` can populate listing fields.
- One skill ZIP may include text references and scripts. Agensi runs scripts in the buyer's session as shipped; each script must work independently and should stay under 20 KB. Dependencies are listed, not bundled.
- Current website upload limit is 50 MB and 1,000 files. No virtual environment, package cache, `.git` directory, or compiled dependency is included.
- Agensi does not host a creator's server or allow a skill that depends on a creator-operated server. This package calls the user's local installed Python engine and SEC EDGAR directly.
- A new listing needs a name, short summary, 3–6 clear actions, description, example session, compatibility and limitations. New listings are scanned and reviewed before they go live.
- Creator setup requires an Agensi account and Creator Mode; a paid listing also needs payout setup. This project is packaged as a draft and has not been submitted.

## Package contents

`agensi/sec-company-analysis/` contains one skill, one self-contained runner script (which imports the separately installed public Python package), and a text metric-reference file. The workflow requires Python 3.10+, Git, SEC internet access, and the user's SEC contact `User-Agent`; it does not require a model API key.

## Remaining account step

The ZIP is ready for review. The owner must sign in to Agensi, enable Creator Mode, review the detected permissions, fill or edit the listing draft, upload the ZIP, and submit it for Agensi's scan and human review. No marketplace submission has been made.

## Official references

- [What you can sell](https://www.agensi.io/docs/what-you-can-sell)
- [Package your skill](https://www.agensi.io/docs/packaging)
- [Submit on the website](https://www.agensi.io/docs/submit-on-the-website)
- [Creator quickstart](https://www.agensi.io/docs/creator-quickstart)
- [Security and Trust & Safety](https://www.agensi.io/security)
