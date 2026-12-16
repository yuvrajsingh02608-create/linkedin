export default function Tooltip({ text, children }) {
  if (!text) return children;
  return (
    <span className="ui-tooltip-wrap" title={text}>
      {children}
    </span>
  );
}
