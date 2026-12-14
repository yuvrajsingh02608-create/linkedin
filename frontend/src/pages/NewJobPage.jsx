import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { createJob } from "../api";

const COUNTRIES = [
  "India",
  "United States",
  "United Kingdom",
  "Canada",
  "Australia",
  "Germany",
  "Singapore",
  "United Arab Emirates",
  "Netherlands",
  "France",
  "Remote",
];

const ALLOWED_EXTENSIONS = [".pdf", ".docx", ".txt"];
const MAX_FILE_SIZE_BYTES = 5 * 1024 * 1024; // 5 MB

export default function NewJobPage() {
  const navigate = useNavigate();
  const [country, setCountry] = useState("India");
  const [jdFile, setJdFile] = useState(null);
  const [validationError, setValidationError] = useState("");
  const [serverError, setServerError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  function validateFile(file) {
    if (!file) {
      return "Please select a job description file (.pdf, .docx, or .txt).";
    }
    const lowerName = file.name.toLowerCase();
    const hasValidExt = ALLOWED_EXTENSIONS.some((ext) => lowerName.endsWith(ext));
    if (!hasValidExt) {
      return "Unsupported file type. Please upload a .pdf, .docx, or .txt file.";
    }
    if (file.size === 0) {
      return "The selected file is empty.";
    }
    if (file.size > MAX_FILE_SIZE_BYTES) {
      return "File size exceeds the 5 MB limit.";
    }
    return "";
  }

  function handleFileChange(e) {
    const file = e.target.files?.[0] || null;
    setJdFile(file);
    setServerError("");
    if (file) {
      setValidationError(validateFile(file));
    } else {
      setValidationError("");
    }
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setServerError("");

    const fileErr = validateFile(jdFile);
    if (fileErr) {
      setValidationError(fileErr);
      return;
    }

    setSubmitting(true);
    try {
      await createJob({ country, jdFile });
      navigate("/jobs");
    } catch (err) {
      const data = err.response?.data;
      if (data && typeof data === "object") {
        const firstKey = Object.keys(data)[0];
        const msg = Array.isArray(data[firstKey]) ? data[firstKey][0] : data[firstKey];
        setServerError(String(msg || "Failed to start search."));
      } else {
        setServerError("Failed to upload job description. Please try again.");
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section className="page-card page-card-narrow">
      <div className="page-header">
        <div>
          <h2 className="page-title">Find People</h2>
          <p className="page-subtitle">
            Upload a job description and choose the target country.
          </p>
        </div>
        <button
          type="button"
          className="btn btn-secondary"
          onClick={() => navigate("/jobs")}
        >
          Back to searches
        </button>
      </div>

      <form onSubmit={handleSubmit} className="form-stack" noValidate>
        <div className="form-field">
          <label htmlFor="country-select" className="form-label">
            Country
          </label>
          <select
            id="country-select"
            className="form-control"
            value={country}
            onChange={(e) => setCountry(e.target.value)}
            disabled={submitting}
          >
            {COUNTRIES.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
        </div>

        <div className="form-field">
          <label htmlFor="jd-file-input" className="form-label">
            Job Description File
          </label>
          <input
            id="jd-file-input"
            type="file"
            accept=".pdf,.docx,.txt"
            className="form-control-file"
            onChange={handleFileChange}
            disabled={submitting}
          />
          <p className="form-help">Accepted formats: .pdf, .docx, .txt (max 5 MB).</p>
          {jdFile && !validationError && (
            <p className="form-file-meta">
              Selected: <strong>{jdFile.name}</strong> ({(jdFile.size / 1024).toFixed(1)} KB)
            </p>
          )}
        </div>

        {validationError && <div className="alert alert-error">{validationError}</div>}
        {serverError && <div className="alert alert-error">{serverError}</div>}

        <div className="form-actions">
          <button
            type="submit"
            className="btn btn-primary"
            disabled={submitting || Boolean(validationError)}
          >
            {submitting ? "Submitting..." : "Search Candidates"}
          </button>
        </div>
      </form>
    </section>
  );
}
