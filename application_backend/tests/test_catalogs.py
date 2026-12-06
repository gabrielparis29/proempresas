from modules.client_process_data.application.process_data_management.routes import cached_json
from modules.client_process_data.infrastructure.catalogs import CATALOGS


def test_serves_the_22_catalogs_and_never_the_job_ones():
    assert len(CATALOGS) == 22
    assert "job-types" not in CATALOGS and "job-statuses" not in CATALOGS


def test_same_content_answers_304_and_changed_content_answers_200():
    first = cached_json({"items": [{"id": 1, "description": "CC"}]}, None)
    etag = first.headers["ETag"]
    assert first.status_code == 200 and first.headers["Cache-Control"] == "private, max-age=3600"
    assert cached_json({"items": [{"id": 1, "description": "CC"}]}, etag).status_code == 304
    assert cached_json({"items": [{"id": 1, "description": "CE"}]}, etag).status_code == 200