"""Free discovery links and operator-verified imports; no scraping or paid API."""
from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
import json
import ipaddress
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert
from app.models.job import Job
from .discovery import Posting, plain_text


@dataclass(frozen=True)
class Source:
    key: str
    name: str
    url: str
    kind: str


SOURCES = (
    Source('linkedin','LinkedIn Jobs','https://www.linkedin.com/jobs/search/?location=Israel&f_TPR=r1209600','lead'),
    Source('hiremetech','HireMeTech','https://hiremetech.com/','lead'),
    Source('alljobs','AllJobs','https://www.alljobs.co.il/','lead'),
    Source('nvidia','NVIDIA','https://nvidia.wd5.myworkdayjobs.com/NVIDIAExternalCareerSite?locations=970bf8c909a7016a7d893ddcd4007c07&locations=970bf8c909a701c749f87bdcd4008607','employer'),
    Source('google','Google','https://www.google.com/about/careers/applications/jobs/results/?location=Israel','employer'),
    Source('microsoft','Microsoft','https://careers.microsoft.com/v2/global/en/locations/israel.html','employer'),
    Source('amdocs','Amdocs','https://jobs.amdocs.com/careers?domain=amdocs.com&location=israel','employer'),
    Source('bmc','BMC Software','https://jobs.bmc.com/Careers/SearchJobs/','employer'),
    Source('copyleaks','Copyleaks','https://copyleaks.com/careers','employer'),
    Source('sandisk','SanDisk','https://www.sandisk.com/en-il/careers/jobs-at-sandisk','employer'),
    Source('genpact','Genpact','https://genpact.wd108.myworkdayjobs.com/External_Careers','employer'),
    Source('paloalto','Palo Alto Networks','https://jobs.paloaltonetworks.com/en/search-jobs/Israel/47263/2/294640/31x5/34x75/50/2','employer'),
    Source('checkpoint','Check Point','https://careers.checkpoint.com/jobs','employer'),
    Source('apple','Apple','https://jobs.apple.com/en-il/search?location=haifa-HFA','employer'),
    Source('amazon','Amazon / AWS','https://www.amazon.jobs/','employer'),
    Source('intel','Intel','https://jobs.intel.com/','employer'),
)
SOURCE_KEYS = frozenset(s.key for s in SOURCES) | {'other'}
AGGREGATORS = ('linkedin.com','hiremetech.com','alljobs.co.il','myaura.io')


def canonical_url(value: str) -> str:
    parsed = urlsplit(Posting.secure_url(value))
    if parsed.port not in (None, 443) or not parsed.hostname or '.' not in parsed.hostname:
        raise ValueError('Expected a public HTTPS job link')
    try:
        ipaddress.ip_address(parsed.hostname)
    except ValueError:
        pass
    else:
        raise ValueError('Use a public employer domain, not an IP address')
    if parsed.hostname.endswith(('.local','.localhost','.internal','.test','.invalid')):
        raise ValueError('Use a public employer domain')
    # Preserve query parameters: some official ATS use them as job identifiers.
    return urlunsplit(('https', parsed.hostname.lower(), parsed.path or '/', parsed.query, ''))


class VerifiedLead(BaseModel):
    model_config = ConfigDict(extra='forbid')
    source: str
    company: str = Field(min_length=1, max_length=255)
    title: str = Field(min_length=1, max_length=255)
    location: str = Field(min_length=1, max_length=500)
    workplace: str = 'unknown'
    description: str = Field(min_length=1, max_length=50000)
    official_url: str = Field(max_length=2000)
    published_at: datetime | None = None
    active: bool = True

    @field_validator('source')
    @classmethod
    def known_source(cls, value):
        if value not in SOURCE_KEYS:
            raise ValueError('Unknown discovery source')
        return value

    @field_validator('official_url')
    @classmethod
    def validate_url(cls, value):
        value = canonical_url(value)
        host = urlsplit(value).hostname or ''
        if any(host == domain or host.endswith('.'+domain) for domain in AGGREGATORS):
            raise ValueError('Use employer or official ATS posting, not an aggregator')
        return value

    @model_validator(mode='after')
    def validate_posting(self):
        self.posting()

        if (
            self.published_at is not None
            and self.published_at > datetime.now(timezone.utc)
        ):
            raise ValueError('Publication date is in the future')

        if not all(
            x.strip()
            for x in (
                self.company,
                self.title,
                self.location,
                plain_text(self.description)
            )
        ):
            raise ValueError('Verified posting details cannot be empty')

        return self

    def posting(self):
        # URL identity is shared across sources; fragments and host case are not identities.
        return Posting(external_id=sha256(self.official_url.encode()).hexdigest(),
                       title=self.title,location=self.location,workplace=self.workplace,
                       description=plain_text(self.description),url=self.official_url,
                       published_at=self.published_at)


def load_leads(path: Path) -> list[VerifiedLead]:
    with path.open('rb') as file:
        body = file.read(2*1024*1024+1)
    if len(body)>2*1024*1024:
        raise ValueError('Lead import exceeds 2 MiB')
    rows = json.loads(body)
    if not isinstance(rows,list) or not 1<=len(rows)<=500:
        raise ValueError('Expected 1–500 verified leads')
    leads = [VerifiedLead.model_validate(row) for row in rows]
    if len({lead.official_url for lead in leads}) != len(leads):
        raise ValueError('Duplicate official posting URL')
    return leads


def import_leads(db, leads: list[VerifiedLead]) -> int:
    """Upsert a delta, not a full snapshot; never expire separate ATS records."""
    db.execute(text('SELECT pg_advisory_xact_lock(724985012)'))
    try:
        count=0
        for lead in leads:
            posting=lead.posting()
            # Existing ATS data is authoritative; don't overwrite it with manual leads.
            if db.scalar(select(Job.id).where(Job.url==posting.url,Job.provider!='verified').limit(1)):
                continue
            values=posting.model_dump()
            values.update(provider='verified',board='official',company=lead.company,
                          active=lead.active,discovery_source=lead.source,seen_at=datetime.now(timezone.utc))
            stmt=insert(Job).values(**values)
            updates={key:getattr(stmt.excluded,key) for key in values if key not in {'provider','board','external_id','published_at'}}
            # Keep the earliest known original date; do not turn a repost into a new job.
            from sqlalchemy import func
            updates['published_at']=func.least(Job.published_at,stmt.excluded.published_at)
            db.execute(stmt.on_conflict_do_update(constraint='uq_jobs_source_id',set_=updates))
            count+=1
        db.commit()
        return count
    except Exception:
        db.rollback()
        raise
