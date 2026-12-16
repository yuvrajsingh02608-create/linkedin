import { useRef, useState } from "react";
import { IconFileText, IconUpload, IconX } from "./Icons";
import Button from "./Button";

function formatSize(bytes) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export default function FileDropzone({
  id = "file-input",
  label = "Upload file",
  accept = ".pdf,.docx,.txt",
  helpText = "Accepted formats: .pdf, .docx, .txt (max 5 MB).",
  file,
  error,
  disabled = false,
  onFileSelect,
  onClear,
}) {
  const inputRef = useRef(null);
  const [dragging, setDragging] = useState(false);

  function handleFiles(fileList) {
    const picked = fileList?.[0] || null;
    onFileSelect(picked);
  }

  function handleDrop(e) {
    e.preventDefault();
    setDragging(false);
    if (disabled) return;
    if (e.dataTransfer?.files?.length) {
      handleFiles(e.dataTransfer.files);
    }
  }

  function handleRemove() {
    if (inputRef.current) {
      inputRef.current.value = "";
    }
    onClear();
  }

  return (
    <div className="form-field">
      <label htmlFor={id} className="form-label">
        {label}
      </label>

      <div
        className={`dropzone ${dragging ? "dropzone-active" : ""} ${error ? "dropzone-error" : ""} ${
          disabled ? "dropzone-disabled" : ""
        }`.trim()}
        onDragOver={(e) => {
          e.preventDefault();
          if (!disabled) setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={handleDrop}
      >
        <input
          ref={inputRef}
          id={id}
          type="file"
          accept={accept}
          className="dropzone-input"
          onChange={(e) => handleFiles(e.target.files)}
          disabled={disabled}
        />

        {!file ? (
          <div className="dropzone-prompt">
            <span className="dropzone-icon">
              <IconUpload size={24} />
            </span>
            <p className="dropzone-title">
              Drag &amp; drop your job description here, or{" "}
              <button
                type="button"
                className="dropzone-browse-btn"
                onClick={() => inputRef.current?.click()}
                disabled={disabled}
              >
                browse files
              </button>
            </p>
            <p className="form-help">{helpText}</p>
          </div>
        ) : (
          <div className="dropzone-file-card">
            <div className="dropzone-file-info">
              <span className="dropzone-file-icon">
                <IconFileText size={20} />
              </span>
              <div className="dropzone-file-meta">
                <strong className="dropzone-file-name">{file.name}</strong>
                <span className="dropzone-file-size">{formatSize(file.size)}</span>
              </div>
            </div>
            <Button
              variant="ghost"
              size="sm"
              onClick={handleRemove}
              disabled={disabled}
              aria-label={`Remove ${file.name}`}
            >
              <IconX size={15} /> Remove
            </Button>
          </div>
        )}
      </div>
    </div>
  );
}
