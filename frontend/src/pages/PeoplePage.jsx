import { useCallback, useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { getCandidate, getJob, getJobCandidates, updateCandidateMark } from "../api";
import CandidatesTable from "../components/CandidatesTable";
import ProfilePanel from "../components/ProfilePanel";
import StatusBadge from "../components/StatusBadge";

export default function PeoplePage() {
  const { id } = useParams();
  const navigate = useNavigate();

  const [job, setJob] = useState(null);
  const [candidates, setCandidates] = useState([]);
  const [markedOnly, setMarkedOnly] = useState(false);
  const [ordering, setOrdering] = useState("-match_percent");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [updatingIds, setUpdatingIds] = useState(() => new Set());
  const [selectedCandidate, setSelectedCandidate] = useState(null);
  const [profileLoading, setProfileLoading] = useState(false);

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [jobData, candidateData] = await Promise.all([
        getJob(id),
        getJobCandidates(id, { markedOnly, ordering }),
      ]);
      setJob(jobData);
      setCandidates(candidateData);
      setError("");
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to load search results.");
    } finally {
      setLoading(false);
    }
  }, [id, markedOnly, ordering]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  function handleToggleSort() {
    setOrdering((prev) => (prev === "-match_percent" ? "match_percent" : "-match_percent"));
  }

  async function handleToggleMark(candidateId, nextMarked) {
    setUpdatingIds((prev) => new Set(prev).add(candidateId));
    // Optimistic update
    setCandidates((prev) =>
      prev.map((c) => (c.id === candidateId ? { ...c, marked: nextMarked } : c))
    );

    try {
      await updateCandidateMark(candidateId, nextMarked);
      if (markedOnly && !nextMarked) {
        setCandidates((prev) => prev.filter((c) => c.id !== candidateId));
      }
    } catch (err) {
      // Revert optimistic update on failure
      setCandidates((prev) =>
        prev.map((c) => (c.id === candidateId ? { ...c, marked: !nextMarked } : c))
      );
      setError(err.response?.data?.detail || "Could not update candidate mark.");
    } finally {
      setUpdatingIds((prev) => {
        const next = new Set(prev);
        next.delete(candidateId);
        return next;
      });
    }
  }

  async function handleViewProfile(person) {
    setSelectedCandidate(person);
    setProfileLoading(true);
    try {
      const fresh = await getCandidate(person.id);
      setSelectedCandidate(fresh);
    } catch {
      // Keep the row data if refresh fails
    } finally {
      setProfileLoading(false);
    }
  }

  const jobName = job?.original_filename || (job ? `Job #${job.id}` : `Job #${id}`);

  return (
    <section className="page-card">
      <div className="page-header">
        <div>
          <div className="results-meta-row">
            <span className="results-job-name">{jobName}</span>
            {job && <StatusBadge status={job.status} />}
            {job?.country && <span className="country-pill">{job.country}</span>}
          </div>
          <h2 className="page-title">{job?.title || "Candidate Results"}</h2>
          {job?.skills?.length > 0 && (
            <div className="skills-row">
              {job.skills.slice(0, 10).map((skill) => (
                <span key={skill} className="skill-chip">
                  {skill}
                </span>
              ))}
            </div>
          )}
        </div>

        <button
          type="button"
          className="btn btn-secondary"
          onClick={() => navigate("/jobs")}
        >
          Back to /jobs
        </button>
      </div>

      {job?.status === "failed" && job.error_message && (
        <div className="alert alert-error">
          Processing failed: {job.error_message}
        </div>
      )}

      {job?.source_log && Object.keys(job.source_log).length > 0 && (
        <details className="source-details">
          <summary className="source-details-summary">Source details</summary>
          <div className="source-details-body">
            {Object.entries(job.source_log).map(([sourceName, stats]) => (
              <div key={sourceName} className="source-log-card">
                <div className="source-log-header">
                  <strong>{sourceName}</strong>
                  <span>Found: {stats.found ?? 0}</span>
                  <span>Skipped by robots.txt: {stats.skipped_by_robots ?? 0}</span>
                </div>
                {Array.isArray(stats.errors) && stats.errors.length > 0 && (
                  <ul className="source-log-errors">
                    {stats.errors.map((errMsg, idx) => (
                      <li key={idx}>{errMsg}</li>
                    ))}
                  </ul>
                )}
              </div>
            ))}
          </div>
        </details>
      )}

      {error && <div className="alert alert-error">{error}</div>}

      <div className="toolbar-row">
        <label className="filter-checkbox-label">
          <input
            type="checkbox"
            checked={markedOnly}
            onChange={(e) => setMarkedOnly(e.target.checked)}
          />
          <span>Show only marked</span>
        </label>
        <span className="results-count">
          {candidates.length} {candidates.length === 1 ? "person" : "people"}
        </span>
      </div>

      {loading ? (
        <div className="loading-state">Loading candidates...</div>
      ) : (
        <CandidatesTable
          candidates={candidates}
          ordering={ordering}
          onToggleSort={handleToggleSort}
          onToggleMark={handleToggleMark}
          onViewProfile={handleViewProfile}
          updatingIds={updatingIds}
        />
      )}

      <ProfilePanel
        candidate={selectedCandidate}
        loading={profileLoading}
        onClose={() => setSelectedCandidate(null)}
      />
    </section>
  );
}
