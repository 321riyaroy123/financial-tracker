import { useMemo, useState } from "react";
import { ChevronDown, Search } from "lucide-react";

export default function MultiSelectFilter({
  label, options, value, onChange, getLabel = (item) => String(item),
}) {
  const [open, setOpen] = useState(false);
  const [search, setSearch] = useState("");
  const selected = value.values || [];
  const mode = value.mode || "is";
  const filtered = useMemo(
    () => options.filter((item) => getLabel(item).toLowerCase().includes(search.toLowerCase())),
    [options, search, getLabel]
  );

  const update = (patch) => onChange({ ...value, ...patch });
  const toggle = (item) => {
    const exists = selected.some((v) => String(v) === String(item));
    update({ values: exists ? selected.filter((v) => String(v) !== String(item)) : [...selected, item] });
  };

  return (
    <div className="relative">
      <button type="button" onClick={() => setOpen((v) => !v)}
        className={`inline-flex items-center gap-2 rounded-xl border px-3 py-2 text-sm ${selected.length ? "border-primary/25 bg-primary/10 text-primary" : "border-border bg-card text-foreground"} hover:border-primary/25`}>
        {label}
        {selected.length > 0 && <span className="rounded-full bg-primary px-2 text-xs">{selected.length}</span>}
        <ChevronDown size={14} />
      </button>

      {open && <>
        <button aria-label="Close filter" className="fixed inset-0 z-30 cursor-default" onClick={() => setOpen(false)} />
        <div className="absolute right-0 z-40 mt-2 w-72 rounded-xl border border-border bg-card p-3 shadow-xl">
          <div className="mb-3 flex items-center justify-between">
            <p className="text-sm font-semibold text-foreground">{label}</p>
            <button type="button" onClick={() => { update({ values: [], mode: "is" }); setSearch(""); }} className="text-xs text-muted-foreground hover:text-primary">Clear</button>
          </div>
          <div className="mb-3 flex rounded-lg bg-muted p-1">
            {["is", "is_not"].map((operator) => (
              <button key={operator} type="button" onClick={() => update({ mode: operator })}
                className={`flex-1 rounded-md px-3 py-1.5 text-xs font-medium ${mode === operator ? "bg-card text-primary shadow-sm" : "text-muted-foreground"}`}>
                {operator === "is" ? "Is" : "Is not"}
              </button>
            ))}
          </div>
          <div className="relative mb-2">
            <Search size={14} className="absolute left-2.5 top-2.5 text-muted-foreground" />
            <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Find an option..."
              className="w-full rounded-lg border border-border py-2 pl-8 pr-3 text-sm outline-hidden focus:border-primary/25" />
          </div>
          <div className="max-h-56 space-y-1 overflow-y-auto">
            {filtered.map((item) => {
              const checked = selected.some((v) => String(v) === String(item));
              return <label key={String(item)} className="flex cursor-pointer items-center gap-2 rounded-lg px-2 py-2 text-sm text-foreground hover:bg-primary/10">
                <input type="checkbox" checked={checked} onChange={() => toggle(item)} className="accent-primary" />
                <span>{getLabel(item)}</span>
              </label>;
            })}
            {filtered.length === 0 && <p className="px-2 py-3 text-xs text-muted-foreground">No matching options</p>}
          </div>
          <p className="mt-2 border-t border-border pt-2 text-xs text-muted-foreground">Multiple selections use OR logic.</p>
        </div>
      </>}
    </div>
  );
}
