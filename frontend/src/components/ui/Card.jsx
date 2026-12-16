export default function Card({ children, className = "", narrow = false, ...rest }) {
  return (
    <section
      className={`page-card ${narrow ? "page-card-narrow" : ""} ${className}`.trim()}
      {...rest}
    >
      {children}
    </section>
  );
}
