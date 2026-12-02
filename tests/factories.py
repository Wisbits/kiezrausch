"""Records that several tests build: a paper version with a main file and an output."""

from kiezrausch.bvvs.models import BVV
from kiezrausch.extractions.models import ExtractionOutput
from kiezrausch.pipelines.models import PipelineAttempt
from kiezrausch.sources.models import File, FileVersion, Paper, PaperFile, PaperVersion


def make_output(output, file_url="https://x.example/file/1"):
    attempt = PipelineAttempt.objects.create(step="test", step_version=1)
    paper = Paper.objects.create(
        bvv=BVV.objects.get_or_create(name="Pankow")[0],
        oparl_id="https://x.example/p/1",
    )
    version = PaperVersion.objects.create(
        paper=paper, attempt=attempt, content_hash="1", reference="IX-1",
        name="Titel", web_url="https://x.example/web/1",
    )  # fmt: skip
    attach_main_file(version, attempt, file_url)
    return ExtractionOutput.objects.create(
        paper_version=version, attempt=attempt, provider="p", model="m",
        prompt_version="v", output=output,
    )  # fmt: skip


def attach_main_file(version, attempt, access_url):
    file = File.objects.create(oparl_id=f"https://x.example/f/{version.pk}")
    file_version = FileVersion.objects.create(
        file=file, attempt=attempt, content_hash="f", access_url=access_url
    )
    PaperFile.objects.create(
        paper_version=version, file_version=file_version, role="main"
    )
