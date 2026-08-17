import type { CommodityMeta } from "../services/api";

interface TabsProps {
  commodities: CommodityMeta[];
  current: string;
  onChange: (key: string) => void;
}

export function Tabs({ commodities, current, onChange }: TabsProps) {
  return (
    <nav className="tabs" role="tablist" aria-label="Select commodity">
      {commodities.map(({ key, label }) => (
        <button
          key={key}
          className="tab"
          role="tab"
          aria-selected={key === current}
          onClick={() => onChange(key)}
        >
          {label}
        </button>
      ))}
    </nav>
  );
}
