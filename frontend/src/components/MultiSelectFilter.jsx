import { useMemo, useState } from "react";
import { ChevronDown, Search, X } from "lucide-react";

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
        className={`inline-flex items-center gap-2 rounded-xl border px-3 py-2 text-sm ${selected.length ? "border-violet-300 bg-violet-50 text-violet-800" : "border-slate-200 bg-white text-slate-600"} hover:border-violet-300`}>
        {label}
        {selected.length > 0 && <span className="rounded-full bg-violet-200 px-2 text-xs">{selected.length}</span>}
        <ChevronDown size={14} />
      </button>

      {open && <>
        <button aria-label="Close filter" className="fixed inset-0 z-30 cursor-default" onClick={() => setOpen(false)} />
        <div className="absolute right-0 z-40 mt-2 w-72 rounded-xl border border-slate-200 bg-white p-3 shadow-xl">
          <div className="mb-3 flex items-center justify-between">
            <p className="text-sm font-semibold text-slate-800">{label}</p>
            <button type="button" onClick={() => { update({ values: [], mode: "is" }); setSearch(""); }} className="text-xs text-slate-500 hover:text-violet-700">Clear</button>
          </div>
          <div className="mb-3 flex rounded-lg bg-slate-100 p-1">
            {["is", "is_not"].map((operator) => (
              <button key={operator} type="button" onClick={() => update({ mode: operator })}
                className={`flex-1 rounded-md px-3 py-1.5 text-xs font-medium ${mode === operator ? "bg-white text-violet-700 shadow-sm" : "text-slate-500"}`}>
                {operator === "is" ? "Is" : "Is not"}
              </button>
            ))}
          </div>
          <div className="relative mb-2">
            <Search size={14} className="absolute left-2.5 top-2.5 text-slate-400" />
            <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Find an option..."
              className="w-full rounded-lg border border-slate-200 py-2 pl-8 pr-3 text-sm outline-none focus:border-violet-400" />
          </div>
          <div className="max-h-56 space-y-1 overflow-y-auto">
            {filtered.map((item) => {
              const checked = selected.some((v) => String(v) === String(item));
              return <label key={String(item)} className="flex cursor-pointer items-center gap-2 rounded-lg px-2 py-2 text-sm text-slate-700 hover:bg-violet-50">
                <input type="checkbox" checked={checked} onChange={() => toggle(item)} className="accent-violet-600" />
                <span>{getLabel(item)}</span>
              </label>;
            })}
            {filtered.length === 0 && <p className="px-2 py-3 text-xs text-slate-400">No matching options</p>}
          </div>
          <p className="mt-2 border-t border-slate-100 pt-2 text-xs text-slate-400">Multiple selections use OR logic.</p>
        </div>
      </>}
    </div>
  );
}
