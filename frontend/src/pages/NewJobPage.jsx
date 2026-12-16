import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { createJob } from "../api";
import { Button, Card, FileDropzone, Select } from "../components/ui";
import { IconArrowLeft, IconSearch } from "../components/ui/Icons";
import { useToast } from "../context/ToastContext";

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
  const { showToast } = useToast();
  const [country, setCountry] = useState("India");
  const [jdFile, setJdFile] = useState(null);
  const [validationError, setValidationError] = useState("");
  const [serverError, setServerError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    document.title = "New Search · Talent Finder";
  }, []);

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

  function handleFileSelect(file) {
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
    if (submitting) return;
    setServerError("");

    const fileErr = validateFile(jdFile);
    if (fileErr) {
      setValidationError(fileErr);
      return;
    }

    setSubmitting(true);
    try {
      await createJob({ country, jdFile });
      showToast({ type: "success", message: "Search started. Extracting skills and matching candidates..." });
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
    <Card narrow>
      <div className="page-header">
        <div>
          <h1 className="page-title">Find People</h1>
          <p className="page-subtitle">
            Upload a job description and choose the target country.
          </p>
        </div>
        <Button variant="secondary" onClick={() => navigate("/jobs")}>
          <IconArrowLeft size={15} />
          <span>Back to searches</span>
        </Button>
      </div>

      <form onSubmit={handleSubmit} className="form-stack" noValidate>
        <div className="step-block">
          <div className="step-heading">
            <span className="step-num">1</span>
            <span>Target location</span>
          </div>
          <Select
            id="country-select"
            label="Country"
            options={COUNTRIES}
            value={country}
            onChange={(e) => setCountry(e.target.value)}
            disabled={submitting}
            searchable
            searchPlaceholder="Search country..."
          />
        </div>

        <div className="step-block">
          <div className="step-heading">
            <span className="step-num">2</span>
            <span>Job description</span>
          </div>
          <FileDropzone
            id="jd-file-input"
            label="Job Description File"
            accept=".pdf,.docx,.txt"
            helpText="Accepted formats: .pdf, .docx, .txt (max 5 MB)."
            file={jdFile}
            error={validationError}
            disabled={submitting}
            onFileSelect={handleFileSelect}
            onClear={() => {
              setJdFile(null);
              setValidationError("");
              setServerError("");
            }}
          />
        </div>

        <div aria-live="polite">
          {validationError && (
            <div className="alert alert-error" role="alert">
              {validationError}
            </div>
          )}
          {serverError && (
            <div className="alert alert-error" role="alert">
              {serverError}
            </div>
          )}
        </div>

        <div className="what-next-box">
          <h2 className="what-next-title">What happens next</h2>
          <ol className="what-next-list">
            <li>We read the job description and extract the role title and key skills.</li>
            <li>The configured candidate source searches for matching public profiles.</li>
            <li>Each person is scored from 0–100% based on skill overlap and role match.</li>
          </ol>
        </div>

        <div className="form-actions">
          <Button type="submit" variant="primary" loading={submitting}>
            <IconSearch size={15} />
            <span>{submitting ? "Uploading & Starting..." : "Search Candidates"}</span>
          </Button>
        </div>
      </form>
    </Card>
  );
}
