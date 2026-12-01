
from dataclasses import dataclass


@dataclass(frozen=True)
class ApprovedSource:
    source_id: str
    title: str
    publisher: str
    url: str
    topics: tuple[str, ...]


# Initial synthetic classroom source catalog.
# Future versions will load teacher-approved
# sources from the database.

APPROVED_SOURCES = {
    "epa_001": ApprovedSource(
        source_id="epa_001",
        title="Learn About Aquatic Trash",
        publisher="EPA",
        url=(
            "https://www.epa.gov/trash-free-waters/"
            "learn-about-aquatic-trash"
        ),
        topics=(
            "rivers",
            "plastic waste",
            "water pollution",
            "cause and effect",
        ),
    ),

    "noaa_001": ApprovedSource(
        source_id="noaa_001",
        title="Ingestion",
        publisher="NOAA",
        url=(
            "https://marinedebris.noaa.gov/"
            "why-marine-debris-problem/ingestion"
        ),
        topics=(
            "marine animals",
            "plastic ingestion",
            "animal health",
        ),
    ),

    "unep_001": ApprovedSource(
        source_id="unep_001",
        title="Riverine Plastic Pollution",
        publisher="UNEP",
        url=(
            "https://www.unep.org/interactives/"
            "wwqa/technical-highlights/"
            "riverine-plastic-pollution"
        ),
        topics=(
            "rivers",
            "ocean pollution",
            "plastic transport",
            "research evidence",
        ),
    ),
}


def list_approved_sources() -> list[dict]:
    return [
        {
            "source_id": source.source_id,
            "title": source.title,
            "publisher": source.publisher,
            "topics": list(source.topics),
        }
        for source in APPROVED_SOURCES.values()
    ]


def get_approved_source(
    source_id: str,
) -> ApprovedSource:

    if source_id not in APPROVED_SOURCES:
        raise ValueError(
            f"Source is not approved: {source_id}"
        )

    return APPROVED_SOURCES[source_id]
