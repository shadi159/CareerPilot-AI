# Expanded job discovery and learning (v1.1)

CareerPilot's job dashboard now exposes a directory of 16 discovery sources,
including LinkedIn, HireMeTech, AllJobs, NVIDIA, Google, Microsoft, Amdocs,
BMC, Copyleaks, SanDisk, Genpact, Palo Alto Networks, Check Point, Apple,
Amazon and Intel. The existing Greenhouse and Ashby public posting APIs
remain the automatic synchronization path, including via Make Free. Three more public Ashby boards (HUMAN, Harmony and Stigg) were verified live and added to the example configuration, bringing the automatic board count to seven; no claim that every posting is eligible.

## Honest source coverage

The three job aggregators and several employer career sites do not provide a
verified, unrestricted, free job-search API for this project's use. The
directory links are **discovery links**, not claims of live scraping or
automated access. Use official alerts, permitted exports or ordinary browsing;
verify an opening on the employer's own site. No Easy Apply, premium bypass,
login-cookie collection, private API calls, paid API keys or scraping
protected pages. Even if a listing is indexed, the original date and
current availability must be checked on the official posting.

An operator can import a JSON delta of verified public job data, including
leads from any of the above sources, into the same PostgreSQL catalog used
by the existing job filters, AI matching and course recommendations. Only
the public job details are imported; no CV, private email or credentials.
This is an operator workflow, not an unauthenticated API or an automatic
application system. The UI labels links separately from synchronized data.

1. Verify the employer's actual posting, original date, location, working
   arrangement, and description. For the Israeli search, target the north
   first or hybrid/remote center, and postings up to 14 days old.
2. Create a local JSON file using the schema below. Use an employer/ATS
   HTTPS direct posting URL, never the aggregator link. Relative or unknown
   dates are not verified dates; do not invent them. Set `active: false`
   only for a verified closed job.
3. Apply the migration and validate the file from `backend`:

   ```shell
   python -m alembic upgrade head
   python -m app.jobs.import_leads verified-leads.json --validate-only
   python -m app.jobs.import_leads verified-leads.json
   ```

4. Refresh the jobs tab; use the 14-day filter and location filter, or rank
   results with a reviewed CV. The card identifies the discovery source
   and links to the official employer posting. Imported entries are
   upserted by canonical official URL; a new import never expires
   unrelated entries, nor does it make an old job look new.
   An existing exact official ATS URL takes precedence over a manual lead.
   The operator must recheck continued availability, and manually close
   imported jobs when they are withdrawn. Cross-source URLs that differ
   materially are not assumed to represent the same job.
   Files are limited to 2 MiB and 500 entries. Verify locally and keep
   actual job files out of source control.

Synthetic example (replace everything with verified details; do not import
the example as a real job):

```json
[
  {
    "source": "alljobs",
    "company": "Example Company",
    "title": "Junior Python Developer",
    "location": "Haifa, Israel",
    "workplace": "hybrid",
    "description": "Example description: Python, REST API, Make.com, MCP.",
    "official_url": "https://careers.example.com/jobs/123",
    "published_at": "2026-12-23T12:00:00+02:00",
    "active": true
  }
]
```
### Publication date policy

- `published_at` is optional.
- If the original publication date is known, provide a verified
  ISO 8601 timestamp with timezone information.
- If the date is unknown, omit the field or set it to `null`.
- Never substitute the import date or invent a publication date.
- Future publication dates are rejected by the verified lead importer.
- Job search and matching retain undated postings when a
  maximum age filter is enabled.
- Repeated imports preserve the earliest known publication date.


Allowed source keys: linkedin, hiremetech, alljobs, nvidia, google,
microsoft, amdocs, bmc, copyleaks, sandisk, genpact, paloalto, checkpoint,
apple, amazon, intel, other. Workplace: onsite, hybrid, remote, unknown.
Use an ISO-8601 timestamp with timezone; use the earliest verified
publication date if the same listing appears at multiple sources.

## Courses

The free-learning catalog retains the university and documentation resources
from stage 8 and adds:

- [Hugging Face AI Agents Course](https://huggingface.co/learn/agents-course/unit0/introduction)
  for agents, LLMs and RAG.
- [Hugging Face MCP Course](https://huggingface.co/learn/mcp-course/unit0/introduction)
  for connecting models with tools via MCP.
- [Make Academy first scenario](https://academy.make.com/courses/FoundationC01)
  for automation workflows.
- [Make Academy HTTP course](https://academy.make.com/courses/IntermediateC03)
  for REST, webhooks and integration.

The official course pages were checked on 24 Dec 2026 and advertise free
learning access. Some optional accounts, certificates, hosted compute and
third-party APIs have separate conditions; use free/self-audit materials and
local tools, and do not purchase anything. Make.com, Integromat and webhooks
are recognized by taxonomy v1.1.0. The new standalone Courses tab exposes the searchable catalog independently of a selected job. Recommendations are calculated for skills
not confirmed in the reviewed CV, against the selected job, or a topic
requested in chat. They are not automatically enrolled or paid for.
