import { BotanicalSprig } from "./BotanicalSprig";

export default function GardenEmptyState({ icon: Icon, title, description, compact = false }) {
  return (
    <div className={`garden-empty${compact ? " garden-empty-compact" : ""}`} role="status">
      <div className="garden-empty-art" aria-hidden="true">
        <Icon size={25} strokeWidth={1.8} />
        <BotanicalSprig className="garden-empty-sprig" />
      </div>
      <div>
        <h3>{title}</h3>
        <p>{description}</p>
      </div>
    </div>
  );
}
