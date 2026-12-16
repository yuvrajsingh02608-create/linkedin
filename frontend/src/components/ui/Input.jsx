export default function Input({
  id,
  label,
  hint,
  error,
  className = "",
  hideLabel = false,
  ...rest
}) {
  const hintId = hint ? `${id}-hint` : undefined;
  const errId = error ? `${id}-error` : undefined;
  const describedBy = [hintId, errId].filter(Boolean).join(" ") || undefined;

  return (
    <div className="form-field">
      {label && (
        <label htmlFor={id} className={hideLabel ? "sr-only" : "form-label"}>
          {label}
        </label>
      )}
      <input
        id={id}
        className={`form-control ${error ? "form-control-error" : ""} ${className}`.trim()}
        aria-invalid={error ? "true" : undefined}
        aria-describedby={describedBy}
        {...rest}
      />
      {hint && (
        <p id={hintId} className="form-help">
          {hint}
        </p>
      )}
      {error && (
        <p id={errId} className="form-field-error" role="alert">
          {error}
        </p>
      )}
    </div>
  );
}
