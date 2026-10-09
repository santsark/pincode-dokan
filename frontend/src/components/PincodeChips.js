export const PincodeChips = ({ pincodes, selected = [], onToggle, testId, emptyText }) => {
  if (!pincodes.length) return <p className="text-sm text-[var(--pd-muted)]">{emptyText}</p>;
  return (
    <div data-testid={testId} className="flex flex-wrap gap-2">
      {pincodes.map((p) => {
        const code = p.pincode || p;
        const on = selected.includes(code);
        const Tag = onToggle ? "button" : "span";
        return (
          <Tag key={code} type={onToggle ? "button" : undefined} data-testid={`pincode-chip-${code}`}
            onClick={onToggle ? () => onToggle(code) : undefined}
            className={`px-3 py-1.5 rounded-full text-xs font-medium border transition-colors ${
              on ? "bg-[var(--pd-brand)] text-white border-[var(--pd-brand)]"
                 : "bg-white text-[var(--pd-text2)] border-[var(--pd-border)] hover:border-[var(--pd-brand)]"}`}>
            <span className="font-mono">{code}</span>{p.area_name && <span className="opacity-80"> · {p.area_name}</span>}
          </Tag>
        );
      })}
    </div>
  );
};
