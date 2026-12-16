import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import {
  deleteManualCandidate,
  getCandidate,
  getJob,
  getJobCandidates,
  updateCandidateMark,
} from "../api";
import AddProfilePanel from "../components/AddProfilePanel";
import CandidatesTable from "../components/CandidatesTable";
import { formatRelativeDate } from "../components/JobsTable";
import LinkedInAssistPanel from "../components/LinkedInAssistPanel";
import ProfilePanel from "../components/ProfilePanel";
import StatusBadge from "../components/StatusBadge";
import { Button, Card, Skeleton, Tabs, Tooltip } from "../components/ui";
import { IconArrowLeft, IconPlus, IconSearch } from "../components/ui/Icons";
import { useToast } from "../context/ToastContext";

const SCORE_FILTERS = [
  { id: "all", label: "All scores" },
  { id: "high", label: "70%+" },
  { id: "mid", label: "40% – 69%" },
  { id: "low", label: "Under 40%" },
];

export default function PeoplePage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { showToast } = useToast();

  const [job, setJob] = useState(null);
  const [candidates, setCandidates] = useState([]);
  const [markedOnly, setMarkedOnly] = useState(false);
  const [ordering, setOrdering] = useState("-match_percent");
  const [nameQuery, setNameQuery] = useState("");
  const [scoreRange, setScoreRange] = useState("all");

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [updatingIds, setUpdatingIds] = useState(() => new Set());
  const [selectedCandidate, setSelectedCandidate] = useState(null);
  const [profileLoading, setProfileLoading] = useState(false);

  const [sourcingTab, setSourcingTab] = useState("linkedin"); // "linkedin" | "single" | "bulk"
  const [showAddProfile, setShowAddProfile] = useState(false);
  const [editingCandidate, setEditingCandidate] = useState(null);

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

  useEffect(() => {
    if (job?.title) {
      document.title = `${job.title} · Talent Finder`;
    } else {
      document.title = "Results · Talent Finder";
    }
  }, [job?.title]);

  const filteredCandidates = useMemo(() => {
    const q = nameQuery.trim().toLowerCase();
    return candidates.filter((c) => {
      if (q) {
        const hay = `${c.name || ""} ${c.headline || ""} ${c.company || ""}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      const score = Number(c.match_percent) || 0;
      if (scoreRange === "high" && score < 70) return false;
      if (scoreRange === "mid" && (score < 40 || score >= 70)) return false;
      if (scoreRange === "low" && score >= 40) return false;
      return true;
    });
  }, [candidates, nameQuery, scoreRange]);

  const stats = useMemo(() => {
    const total = candidates.length;
    const marked = candidates.filter((c) => c.marked).length;
    const avg =
      total > 0
        ? candidates.reduce((acc, c) => acc + (Number(c.match_percent) || 0), 0) / total
        : 0;
    return { total, marked, avg: avg.toFixed(1) };
  }, [candidates]);

  function handleToggleSort() {
    setOrdering((prev) => (prev === "-match_percent" ? "match_percent" : "-match_percent"));
  }

  async function handleToggleMark(candidateId, nextMarked) {
    setUpdatingIds((prev) => new Set(prev).add(candidateId));
    setCandidates((prev) =>
      prev.map((c) => (c.id === candidateId ? { ...c, marked: nextMarked } : c))
    );

    try {
      await updateCandidateMark(candidateId, nextMarked);
      if (markedOnly && !nextMarked) {
        setCandidates((prev) => prev.filter((c) => c.id !== candidateId));
      }
      showToast({
        type: "success",
        message: nextMarked ? "Candidate shortlisted." : "Removed from shortlist.",
      });
    } catch (err) {
      setCandidates((prev) =>
        prev.map((c) => (c.id === candidateId ? { ...c, marked: !nextMarked } : c))
      );
      const msg = err.response?.data?.detail || "Could not update candidate mark.";
      setError(msg);
      showToast({ type: "error", message: msg });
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

  async function handleDeleteManual(person) {
    try {
      await deleteManualCandidate(person.id);
      setCandidates((prev) => prev.filter((c) => c.id !== person.id));
      showToast({ type: "success", message: `Removed "${person.name}".` });
    } catch (err) {
      const msg = err.response?.data?.detail || "Could not delete candidate.";
      setError(msg);
      showToast({ type: "error", message: msg });
    }
  }

  const jobName = job?.original_filename || (job ? `Job #${job.id}` : `Job #${id}`);
  const exactDate = job?.created_at ? new Date(job.created_at).toLocaleString() : "";

  return (
    <Card>
      <nav className="breadcrumbs" aria-label="Breadcrumb">
        <Link to="/jobs">Searches</Link>
        <span aria-hidden="true">/</span>
        <span>{job?.title || jobName}</span>
      </nav>

      <div className="results-summary-card">
        <div className="page-header results-summary-header">
          <div>
            <div className="results-meta-row">
              <span className="results-job-name">{jobName}</span>
              {job && <StatusBadge status={job.status} />}
              {job?.country && <span className="country-pill">{job.country}</span>}
              {job?.created_at && (
                <Tooltip text={exactDate}>
                  <span className="job-date-sub">
                    Created {formatRelativeDate(job.created_at)}
                  </span>
                </Tooltip>
              )}
            </div>
            <h1 className="page-title">{job?.title || "Candidate Results"}</h1>
            {job?.skills?.length > 0 && (
              <div className="skills-row">
                {job.skills.slice(0, 12).map((skill) => (
                  <span key={skill} className="skill-chip">
                    {skill}
                  </span>
                ))}
              </div>
            )}
          </div>

          <Button variant="secondary" onClick={() => navigate("/jobs")}>
            <IconArrowLeft size={15} />
            <span>Back to /jobs</span>
          </Button>
        </div>

        <div className="stat-tiles">
          <div className="stat-tile">
            <span className="stat-tile-label">People found</span>
            <strong className="stat-tile-value">{stats.total}</strong>
          </div>
          <div className="stat-tile">
            <span className="stat-tile-label">Marked</span>
            <strong className="stat-tile-value">{stats.marked}</strong>
          </div>
          <div className="stat-tile">
            <span className="stat-tile-label">Average match %</span>
            <strong className="stat-tile-value">{stats.avg}%</strong>
          </div>
        </div>
      </div>

      {job?.status === "failed" && job.error_message && (
        <div className="alert alert-error" role="alert">
          Processing failed: {job.error_message}
        </div>
      )}

      {job?.source_log && Object.keys(job.source_log).length > 0 && (
        <details className="source-details">
          <summary className="source-details-summary">Source details</summary>
          <div className="source-details-body">
            {Object.entries(job.source_log).map(([sourceName, statsRow]) => (
              <div key={sourceName} className="source-log-card">
                <div className="source-log-header">
                  <strong>{sourceName}</strong>
                  <span>Found: {statsRow.found ?? 0}</span>
                  {typeof statsRow.kept === "number" && <span>Kept: {statsRow.kept}</span>}
                  {(statsRow.dropped_by_location ?? 0) > 0 && (
                    <span>Dropped by location: {statsRow.dropped_by_location}</span>
                  )}
                  {(statsRow.unknown_location ?? 0) > 0 && (
                    <span>Unknown location: {statsRow.unknown_location}</span>
                  )}
                  <span>Skipped by robots.txt: {statsRow.skipped_by_robots ?? 0}</span>
                </div>
                {Array.isArray(statsRow.errors) && statsRow.errors.length > 0 && (
                  <ul className="source-log-errors">
                    {statsRow.errors.map((errMsg, idx) => (
                      <li key={idx}>{errMsg}</li>
                    ))}
                  </ul>
                )}
              </div>
            ))}
          </div>
        </details>
      )}

      {error && (
        <div className="alert alert-error alert-with-action" role="alert">
          <span>{error}</span>
          <Button variant="secondary" size="sm" onClick={loadData}>
            Retry
          </Button>
        </div>
      )}

      {job && (
        <details className="sourcing-collapsible" open>
          <summary className="sourcing-collapsible-summary">
            LinkedIn assist &amp; manual profiles
          </summary>
          <div className="sourcing-collapsible-body">
            <Tabs
              ariaLabel="Candidate sourcing tools"
              activeTab={showAddProfile ? (sourcingTab === "bulk" ? "bulk" : "single") : sourcingTab}
              onChange={(tabId) => {
                setEditingCandidate(null);
                setSourcingTab(tabId);
                setShowAddProfile(tabId === "single" || tabId === "bulk");
              }}
              tabs={[
                { id: "linkedin", label: "Find on LinkedIn" },
                { id: "single", label: "Add profile" },
                { id: "bulk", label: "Paste several" },
              ]}
            />

            {!showAddProfile && !editingCandidate && sourcingTab === "linkedin" && (
              <div role="tabpanel" id="tabpanel-linkedin" aria-labelledby="tab-linkedin">
                <LinkedInAssistPanel job={job} />
              </div>
            )}

            {(showAddProfile || editingCandidate) && (
              <div
                role="tabpanel"
                id={`tabpanel-${sourcingTab === "bulk" ? "bulk" : "single"}`}
              >
                <AddProfilePanel
                  jobId={id}
                  initialMode={sourcingTab === "bulk" ? "bulk" : "single"}
                  editingCandidate={editingCandidate}
                  onCancel={() => {
                    setShowAddProfile(false);
                    setEditingCandidate(null);
                    setSourcingTab("linkedin");
                  }}
                  onSaved={(msg) => {
                    setShowAddProfile(false);
                    setEditingCandidate(null);
                    setSourcingTab("linkedin");
                    showToast({ type: "success", message: msg || "Profile saved." });
                    loadData();
                  }}
                />
              </div>
            )}
          </div>
        </details>
      )}

      <div className="toolbar-row">
        <div className="toolbar-filters">
          <div className="toolbar-search">
            <IconSearch size={14} />
            <label htmlFor="candidate-search-input" className="sr-only">
              Search candidates by name
            </label>
            <input
              id="candidate-search-input"
              type="search"
              className="form-control form-control-sm toolbar-search-input"
              placeholder="Filter by name or headline..."
              value={nameQuery}
              onChange={(e) => setNameQuery(e.target.value)}
            />
          </div>

          <label className="filter-checkbox-label">
            <input
              type="checkbox"
              checked={markedOnly}
              onChange={(e) => setMarkedOnly(e.target.checked)}
            />
            <span>Show only marked</span>
          </label>

          <label htmlFor="score-range-select" className="sr-only">
            Filter by match percentage
          </label>
          <select
            id="score-range-select"
            className="form-control form-control-sm"
            value={scoreRange}
            onChange={(e) => setScoreRange(e.target.value)}
          >
            {SCORE_FILTERS.map((f) => (
              <option key={f.id} value={f.id}>
                {f.label}
              </option>
            ))}
          </select>
        </div>

        <div className="toolbar-right">
          <Button
            variant="primary"
            size="sm"
            onClick={() => {
              setEditingCandidate(null);
              if (showAddProfile) {
                setShowAddProfile(false);
                setSourcingTab("linkedin");
              } else {
                setSourcingTab("single");
                setShowAddProfile(true);
              }
            }}
          >
            <IconPlus size={14} />
            <span>{showAddProfile ? "Close form" : "Add profile"}</span>
          </Button>
          <span className="results-count">
            {filteredCandidates.length} {filteredCandidates.length === 1 ? "person" : "people"}
          </span>
        </div>
      </div>

      {loading ? (
        <Skeleton rows={6} height={48} />
      ) : (
        <CandidatesTable
          candidates={filteredCandidates}
          ordering={ordering}
          selectedCandidateId={selectedCandidate?.id || null}
          onToggleSort={handleToggleSort}
          onToggleMark={handleToggleMark}
          onViewProfile={handleViewProfile}
          onEditCandidate={(person) => {
            setShowAddProfile(false);
            setSourcingTab("single");
            setEditingCandidate(person);
          }}
          onDeleteCandidate={handleDeleteManual}
          updatingIds={updatingIds}
        />
      )}

      <ProfilePanel
        candidate={selectedCandidate}
        loading={profileLoading}
        onClose={() => setSelectedCandidate(null)}
      />
    </Card>
  );
}
