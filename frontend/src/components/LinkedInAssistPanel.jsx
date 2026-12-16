import { useEffect, useState } from "react";
import { Button } from "./ui";
import { IconCopy, IconExternalLink } from "./ui/Icons";

export default function LinkedInAssistPanel({ job }) {
  const [query, setQuery] = useState(job?.search_query || "");
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    setQuery(job?.search_query || "");
  }, [job?.search_query]);

  const trimmed = query.trim();
  const linkedinHref = `https://www.linkedin.com/search/results/people/?keywords=${encodeURIComponent(
    trimmed
  )}`;
  const googleHref = `https://www.google.com/search?q=${encodeURIComponent(
    trimmed ? `site:linkedin.com/in ${trimmed}` : "site:linkedin.com/in"
  )}`;

  async function handleCopy() {
    try {
      await navigator.clipboard.writeText(trimmed);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      // Fallback ignored if clipboard blocked
    }
  }

  return (
    <section className="assist-panel" aria-label="Find on LinkedIn">
      <div className="assist-panel-header">
        <div>
          <h2 className="assist-panel-title">Find on LinkedIn</h2>
          <p className="assist-panel-note">
            These open in your own browser. Talent Finder does not access LinkedIn.
          </p>
        </div>
      </div>

      <div className="assist-query-row">
        <label htmlFor="linkedin-query-input" className="sr-only">
          Search keywords
        </label>
        <input
          id="linkedin-query-input"
          type="text"
          className="form-control assist-query-input"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder='e.g. "Senior Python Developer" AND (Django OR PostgreSQL) AND India'
        />
      </div>

      <div className="assist-actions">
        <a
          href={linkedinHref}
          target="_blank"
          rel="noopener noreferrer"
          className="btn btn-primary btn-sm"
        >
          <span>Open LinkedIn search</span>
          <IconExternalLink size={13} />
        </a>
        <a
          href={googleHref}
          target="_blank"
          rel="noopener noreferrer"
          className="btn btn-secondary btn-sm"
        >
          <span>Open Google search</span>
          <IconExternalLink size={13} />
        </a>
        <Button
          variant="secondary"
          size="sm"
          onClick={handleCopy}
          disabled={!trimmed}
        >
          <IconCopy size={13} />
          <span>{copied ? "Copied!" : "Copy search text"}</span>
        </Button>
      </div>
    </section>
  );
}
