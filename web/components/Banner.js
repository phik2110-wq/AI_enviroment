export default function Banner({ icon, title, sub }) {
  return (
    <div className="page-banner">
      <div className="page-banner-icon">{icon}</div>
      <div><div className="page-banner-title">{title}</div>{sub && <div className="page-banner-sub">{sub}</div>}</div>
    </div>
  );
}
