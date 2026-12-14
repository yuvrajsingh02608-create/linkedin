import os
import time
from pathlib import Path
from urllib.parse import urlparse
import pytest
import requests

BASE_URL = os.getenv("QA_API_BASE_URL", "http://127.0.0.1:8000/api")
FIXTURES = Path(__file__).resolve().parent / "fixtures"
MEDIA_JDS_DIR = Path(__file__).resolve().parent.parent / "backend" / "media" / "jds"


def _poll_job_until_terminal(job_id: int, timeout: float = 30.0) -> dict:
    deadline = time.time() + timeout
    while time.time() < deadline:
        resp = requests.get(f"{BASE_URL}/jobs/{job_id}/", timeout=10)
        assert resp.status_code == 200
        data = resp.json()
        if data["status"] in ("done", "failed"):
            return data
        time.sleep(0.5)
    raise AssertionError(f"Job {job_id} did not reach terminal state within {timeout}s")


def test_01_fresh_db_empty_list():
    resp = requests.get(f"{BASE_URL}/jobs/", timeout=10)
    assert resp.status_code == 200
    assert resp.json() == []


@pytest.mark.parametrize("filename", ["jd_valid.txt", "jd_valid.docx", "jd_valid.pdf"])
def test_02_to_06_upload_process_candidates_mark_and_delete(filename):
    file_path = FIXTURES / filename
    with open(file_path, "rb") as f:
        resp = requests.post(
            f"{BASE_URL}/jobs/",
            data={"country": "India"},
            files={"jd_file": (filename, f)},
            timeout=30,
        )
    assert resp.status_code == 201, resp.text
    created = resp.json()
    job_id = created["id"]

    # 2. Poll until done
    job = _poll_job_until_terminal(job_id, timeout=30.0)
    assert job["status"] == "done", f"Job failed: {job.get('error_message')}"

    # 3. Non-empty title, skills, and 15-30 candidates
    assert isinstance(job["title"], str) and len(job["title"].strip()) > 0
    assert isinstance(job["skills"], list) and len(job["skills"]) > 0
    assert 15 <= job["candidate_count"] <= 30

    # 4. Candidates schema & ordering=-match_percent
    cand_resp = requests.get(
        f"{BASE_URL}/jobs/{job_id}/candidates/",
        params={"ordering": "-match_percent"},
        timeout=10,
    )
    assert cand_resp.status_code == 200
    candidates = cand_resp.json()
    assert 15 <= len(candidates) <= 30

    scores = []
    for c in candidates:
        assert isinstance(c["name"], str) and c["name"].strip()
        parsed_url = urlparse(c["profile_url"])
        assert parsed_url.scheme in ("http", "https") and parsed_url.netloc
        score = float(c["match_percent"])
        assert 0.0 <= score <= 100.0
        assert round(score, 1) == score
        scores.append(score)

    # 5. Sorted descending
    assert scores == sorted(scores, reverse=True)

    # 6. PATCH marked persists and ignores name/match_percent mutations
    target = candidates[0]
    orig_name = target["name"]
    orig_score = target["match_percent"]
    patch_resp = requests.patch(
        f"{BASE_URL}/candidates/{target['id']}/",
        json={"marked": True, "name": "Tampered", "match_percent": 1.0},
        timeout=10,
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["marked"] is True

    # ?marked=true returns only marked candidates
    marked_resp = requests.get(
        f"{BASE_URL}/jobs/{job_id}/candidates/",
        params={"marked": "true"},
        timeout=10,
    )
    assert marked_resp.status_code == 200
    marked_list = marked_resp.json()
    assert len(marked_list) == 1
    assert marked_list[0]["id"] == target["id"]
    assert marked_list[0]["name"] == orig_name
    assert marked_list[0]["match_percent"] == orig_score

    # 8. DELETE removes job, candidates, and disk file; second DELETE returns 404
    files_before = set(MEDIA_JDS_DIR.iterdir()) if MEDIA_JDS_DIR.exists() else set()
    del_resp = requests.delete(f"{BASE_URL}/jobs/{job_id}/", timeout=10)
    assert del_resp.status_code == 204
    files_after = set(MEDIA_JDS_DIR.iterdir()) if MEDIA_JDS_DIR.exists() else set()
    assert len(files_before) - len(files_after) == 1

    del_again = requests.delete(f"{BASE_URL}/jobs/{job_id}/", timeout=10)
    assert del_again.status_code == 404

    cand_after_del = requests.get(f"{BASE_URL}/jobs/{job_id}/candidates/", timeout=10)
    assert cand_after_del.status_code == 404


def test_07_negative_cases():
    # Empty file
    with open(FIXTURES / "jd_empty.txt", "rb") as f:
        r = requests.post(f"{BASE_URL}/jobs/", data={"country": "India"}, files={"jd_file": ("jd_empty.txt", f)}, timeout=10)
    assert 400 <= r.status_code < 500
    assert "application/json" in r.headers.get("Content-Type", "")

    # .exe file
    with open(FIXTURES / "jd_bad.exe", "rb") as f:
        r = requests.post(f"{BASE_URL}/jobs/", data={"country": "India"}, files={"jd_file": ("jd_bad.exe", f)}, timeout=10)
    assert 400 <= r.status_code < 500

    # > 5 MB file
    with open(FIXTURES / "jd_large.txt", "rb") as f:
        r = requests.post(f"{BASE_URL}/jobs/", data={"country": "India"}, files={"jd_file": ("jd_large.txt", f)}, timeout=15)
    assert 400 <= r.status_code < 500

    # Missing country
    with open(FIXTURES / "jd_valid.txt", "rb") as f:
        r = requests.post(f"{BASE_URL}/jobs/", data={}, files={"jd_file": ("jd_valid.txt", f)}, timeout=10)
    assert 400 <= r.status_code < 500

    # Missing file
    r = requests.post(f"{BASE_URL}/jobs/", data={"country": "India"}, timeout=10)
    assert 400 <= r.status_code < 500

    # Corrupt PDF -> either 4xx at upload or job status == failed with error_message
    with open(FIXTURES / "jd_fake_ext.pdf", "rb") as f:
        r = requests.post(f"{BASE_URL}/jobs/", data={"country": "India"}, files={"jd_file": ("jd_fake_ext.pdf", f)}, timeout=15)
    assert r.status_code < 500
    if r.status_code == 201:
        job_id = r.json()["id"]
        job = _poll_job_until_terminal(job_id, timeout=30.0)
        assert job["status"] == "failed"
        assert len(job.get("error_message", "").strip()) > 0
        # Clean up
        requests.delete(f"{BASE_URL}/jobs/{job_id}/", timeout=10)


def test_09_path_traversal_filename_sanitized_and_randomized():
    with open(FIXTURES / "jd_valid.txt", "rb") as f:
        r = requests.post(
            f"{BASE_URL}/jobs/",
            data={"country": "India"},
            files={"jd_file": ("../../evil.txt", f)},
            timeout=15,
        )
    assert r.status_code == 201
    job_id = r.json()["id"]
    assert not (Path(__file__).resolve().parent.parent / "evil.txt").exists()
    if MEDIA_JDS_DIR.exists():
        stored_names = [p.name for p in MEDIA_JDS_DIR.iterdir()]
        assert all("evil" not in name for name in stored_names)
    # Clean up
    requests.delete(f"{BASE_URL}/jobs/{job_id}/", timeout=10)


def test_10_cors_allows_frontend_origin():
    r = requests.get(
        f"{BASE_URL}/jobs/",
        headers={"Origin": "http://localhost:5173"},
        timeout=10,
    )
    assert r.status_code == 200
    assert r.headers.get("Access-Control-Allow-Origin") == "http://localhost:5173"
