import { useMemo, useState } from "react";
import { IconSearch } from "./Icons";

export default function Select({
  id,
  label,
  options = [],
  value,
  onChange,
  disabled = false,
  searchable = false,
  searchPlaceholder = "Filter options...",
  className = "",
}) {
  const [filter, setFilter] = useState("");

  const filteredOptions = useMemo(() => {
    const q = filter.trim().toLowerCase();
    if (!q) return options;
    const matched = options.filter((opt) => {
      const labelText = typeof opt === "string" ? opt : opt.label;
      return labelText.toLowerCase().includes(q);
    });
    // Always keep the currently selected value in the list so value remains valid
    const hasSelected = matched.some((opt) => (typeof opt === "string" ? opt : opt.value) === value);
    if (!hasSelected) {
      const selectedOpt = options.find((opt) => (typeof opt === "string" ? opt : opt.value) === value);
      if (selectedOpt) return [selectedOpt, ...matched];
    }
    return matched;
  }, [options, filter, value]);

  return (
    <div className="form-field">
      {label && (
        <label htmlFor={id} className="form-label">
          {label}
        </label>
      )}
      {searchable && (
        <div className="select-search-wrap">
          <IconSearch size={14} />
          <input
            type="search"
            className="select-search-input"
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
            placeholder={searchPlaceholder}
            aria-label={`Filter ${label || "options"}`}
            disabled={disabled}
          />
        </div>
      )}
      <select
        id={id}
        className={`form-control ${className}`.trim()}
        value={value}
        onChange={onChange}
        disabled={disabled}
      >
        {filteredOptions.map((opt) => {
          const val = typeof opt === "string" ? opt : opt.value;
          const lbl = typeof opt === "string" ? opt : opt.label;
          return (
            <option key={val} value={val}>
              {lbl}
            </option>
          );
        })}
      </select>
    </div>
  );
}
