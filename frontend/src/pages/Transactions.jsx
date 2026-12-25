import { useEffect, useState, useRef, useCallback } from "react";
import {
  Plus, Search, Pencil, Trash2, X,
  ArrowDownLeft, ArrowUpRight, RefreshCw
} from "lucide-react";

import api from "../services/api";
import MultiSelectFilter from "../components/MultiSelectFilter";

const money = (value) =>
  new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 2,
  }).format(Number(value || 0));

const getErrorMessage = (err, fallback) => {
  const detail = err.response?.data?.detail;

  if (typeof detail === "string") return detail;

  if (Array.isArray(detail)) {
    return detail
      .map((item) => item?.msg || JSON.stringify(item))
      .join("; ");
  }

  if (detail && typeof detail === "object") {
    return detail.msg || JSON.stringify(detail);
  }

  return fallback;
};

const initialForm = {
  account_id: "",
  transaction_type: "expense",
  amount: "",
  category: "",
  description: "",
  transaction_date: new Date().toISOString().slice(0, 10),
};

const PAGE_SIZE = 25;

export default function Transactions() {
  const [transactions, setTransactions] = useState([]);
  const [accounts, setAccounts] = useState([]);
  const [allAccounts, setAllAccounts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [formError, setFormError] = useState("");
  const [search, setSearch] = useState("");
  const [filters, setFilters] = useState({
    type: { mode: "is", values: [] },
    category: { mode: "is", values: [] },
    account: { mode: "is", values: [] },
  });
  const [categories, setCategories] = useState([]);
  const [sortConfig, setSortConfig] = useState({ field: null, direction: null });
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState(null);
  const [form, setForm] = useState(initialForm);
  const [categoryMenuOpen, setCategoryMenuOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const [page, setPage] = useState(1);
  const [hasNext, setHasNext] = useState(false);
  const [isFetching, setIsFetching] = useState(false);

  const requestIdRef = useRef(0);
  const firstFilterEffect = useRef(true);

  const fetchData = useCallback(async (
    requestedPage,
    requestedFilters,
    requestedSearch
  ) => {
    const requestId = ++requestIdRef.current;

    try {
        const params = {
        skip: (requestedPage - 1) * PAGE_SIZE,
        limit: PAGE_SIZE + 1,
        };

        if (requestedFilters.type.values.length) {
          params.transaction_type_values = requestedFilters.type.values;
          params.transaction_type_mode = requestedFilters.type.mode;
        }

        if (requestedSearch.trim()) {
        params.search = requestedSearch.trim();
        }

        if (requestedFilters.category.values.length) {
          params.category_values = requestedFilters.category.values;
          params.category_mode = requestedFilters.category.mode;
        }

        if (requestedFilters.account.values.length) {
          params.account_ids = requestedFilters.account.values;
          params.account_mode = requestedFilters.account.mode;
        }

        const [transactionRes, accountRes, allAccountsRes, categoryRes] = await Promise.all([
        api.get("/transactions/", { params, paramsSerializer: { indexes: null } }),
        api.get("/accounts/"),
        api.get("/accounts/", { params: { include_archived: true } }),
        api.get("/transactions/categories"),
        ]);

        return {
          requestId,
          requestedPage,
          transactionRes,
          accountRes,
          allAccountsRes,
          categoryRes,
        };
    } catch (err) {
        return { requestId, error: err };
    }
    }, []);

  const applyFetchResult = (result) => {
    if (result.requestId !== requestIdRef.current) return;

    if (result.error) {
      setError(getErrorMessage(result.error, "Unable to load transactions."));
    } else {
      const results = result.transactionRes.data;
      setError("");
      setTransactions(results.slice(0, PAGE_SIZE));
      setHasNext(results.length > PAGE_SIZE);
      setAccounts(result.accountRes.data);
      setAllAccounts(result.allAccountsRes.data);
      setCategories(result.categoryRes.data);
      setPage(result.requestedPage);
    }

    setLoading(false);
    setIsFetching(false);
  };

  const refreshData = async (
    requestedPage = page,
    requestedFilters = filters,
    requestedSearch = search
  ) => {
    setError("");
    setIsFetching(true);
    applyFetchResult(
      await fetchData(requestedPage, requestedFilters, requestedSearch)
    );
  };

  // Initial data fetch.
  useEffect(() => {
    let active = true;

    fetchData(1, { type: { mode: "is", values: [] }, category: { mode: "is", values: [] }, account: { mode: "is", values: [] } }, "")
      .then((result) => {
        if (active) applyFetchResult(result);
      });

    return () => {
      active = false;
    };
  }, [fetchData]);

  // Debounce search and filter changes.
  useEffect(() => {
    if (firstFilterEffect.current) {
        firstFilterEffect.current = false;
        return;
    }

    setSortConfig({ field: null, direction: null });
    let active = true;
    const timeoutId = setTimeout(() => {
        fetchData(1, filters, search).then((result) => {
          if (active) applyFetchResult(result);
        });
    }, 300);

    return () => {
      active = false;
      clearTimeout(timeoutId);
    };
  }, [search, filters, fetchData]);

  function openCreateModal() {
    setFormError("");
    setCategoryMenuOpen(false);
    setEditing(null);
    setForm({
      ...initialForm,
      account_id: accounts[0]?.id?.toString() || "",
    });
    setModalOpen(true);
  }

  function openEditModal(transaction) {
    const originalAccount = allAccounts.find(
      (account) => Number(account.id) === Number(transaction.account_id)
    );
    const transactionWithAccount = {
      ...transaction,
      account_name: transaction.account_name || originalAccount?.name,
      account_is_archived:
        transaction.account_is_archived ?? originalAccount?.is_archived,
    };
    setFormError("");
    setCategoryMenuOpen(false);
    setEditing(transactionWithAccount);
    setForm({
      account_id: accounts.some((account) => Number(account.id) === Number(transaction.account_id))
        ? transaction.account_id.toString()
        : "",
      transaction_type: transaction.transaction_type,
      amount: transaction.amount,
      category: transaction.category,
      description: transaction.description || "",
      transaction_date: transaction.transaction_date,
    });
    setModalOpen(true);
  }

  function updateField(field, value) {
    setForm((previous) => ({ ...previous, [field]: value }));
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setSaving(true);
    setFormError("");
    setError("");

    const payload = {
      ...form,
      amount: form.amount,
      ...(editing ? {} : { account_id: Number(form.account_id) }),
    };

    try {
      if (editing) {
        await api.put(`/transactions/${editing.id}`, payload);
      } else {
        await api.post("/transactions/", payload);
      }

      setModalOpen(false);
      await refreshData(page, filters, search);
    } catch (err) {
      setFormError(getErrorMessage(err, "Unable to save transaction."));
    } finally {
      setSaving(false);
    }
  }

  async function handleDelete(transaction) {
    const confirmed = window.confirm(
      `Delete this ${transaction.category} transaction?`
    );

    if (!confirmed) return;

    try {
      await api.delete(`/transactions/${transaction.id}`);
      await refreshData(page, filters, search);
    } catch (err) {
      setError(getErrorMessage(err, "Unable to delete transaction."));
    }
  }

  const displayedTransactions = [...transactions].sort((a, b) => {
    if (!sortConfig.field || !sortConfig.direction) return 0;

    let comparison = 0;
    if (sortConfig.field === "date") {
      comparison = String(a.transaction_date).localeCompare(String(b.transaction_date));
    } else if (sortConfig.field === "amount") {
      comparison = Number(a.amount) - Number(b.amount);
    }

    return sortConfig.direction === "asc" ? comparison : -comparison;
  });

  function cycleSort(field) {
    setSortConfig((current) => {
      if (current.field !== field) return { field, direction: "asc" };
      if (current.direction === "asc") return { field, direction: "desc" };
      return { field: null, direction: null };
    });
  }

  function sortIndicator(field) {
    if (sortConfig.field !== field) return "↕";
    return sortConfig.direction === "asc" ? "↑" : "↓";
  }

  const latestIncome = transactions
    .filter((transaction) => transaction.transaction_type === "income")
    .reduce((latest, transaction) =>
      !latest || Number(transaction.id) > Number(latest.id) ? transaction : latest,
    null);

  const latestExpense = transactions
    .filter((transaction) => transaction.transaction_type === "expense")
    .reduce((latest, transaction) =>
      !latest || Number(transaction.id) > Number(latest.id) ? transaction : latest,
    null);

  const totalIncome = transactions
    .filter((t) => t.transaction_type === "income")
    .reduce((sum, t) => sum + Number(t.amount), 0);

  const totalExpenses = transactions
    .filter((t) => t.transaction_type === "expense")
    .reduce((sum, t) => sum + Number(t.amount), 0);

  if (loading) {
    return <p className="text-primary p-8">Loading transactions...</p>;
  }

  return (
    <div className="clover-page clover-transactions-page max-w-7xl mx-auto space-y-7">
      <div className="flex flex-wrap justify-between items-center gap-4">
        <div>
          <p className="text-sm text-muted-foreground">Your financial activity</p>
          <h1 className="text-3xl font-bold text-deep-plum mt-1">
            Transactions
          </h1>
          <p className="text-muted-foreground mt-2">
            Keep track of every rupee coming in and going out.
          </p>
        </div>

        <button
          onClick={openCreateModal}
          disabled={accounts.length === 0}
          className="flex items-center gap-2 bg-primary hover:bg-primary/90 disabled:opacity-50 text-primary-foreground px-5 py-3 rounded-xl text-sm font-semibold"
        >
          <Plus size={18} />
          Add transaction
        </button>
      </div>

      {error && (
        <div className="bg-destructive/10 text-destructive rounded-xl p-4 text-sm">
          {error}
        </div>
      )}

      {accounts.length === 0 && (
        <div className="bg-warning/12 text-warning rounded-xl p-4 text-sm">
          Create a financial account before adding transactions.
        </div>
      )}

      <div className="grid sm:grid-cols-2 gap-4">
        <div className="bg-card rounded-2xl border border-border p-5">
          <p className="text-sm text-muted-foreground">Income on this page</p>
          <p className="text-2xl font-bold text-sage mt-3">
            {money(totalIncome)}
          </p>
          <p className="text-xs text-muted-foreground mt-2">
            {latestIncome
              ? `Latest added: ${latestIncome.category} · ${money(latestIncome.amount)} · ${new Date(`${latestIncome.transaction_date}T00:00:00`).toLocaleDateString("en-IN")}`
              : "No income transactions on this page"}
          </p>
        </div>
        <div className="bg-card rounded-2xl border border-border p-5">
          <p className="text-sm text-muted-foreground">Expenses on this page</p>
          <p className="text-2xl font-bold text-deep-plum mt-3">
            {money(totalExpenses)}
          </p>
          <p className="text-xs text-muted-foreground mt-2">
            {latestExpense
              ? `Latest added: ${latestExpense.category} · ${money(latestExpense.amount)} · ${new Date(`${latestExpense.transaction_date}T00:00:00`).toLocaleDateString("en-IN")}`
              : "No expense transactions on this page"}
          </p>
        </div>
      </div>

      <section className="bg-card rounded-2xl border border-border p-5">
        <div className="flex flex-col md:flex-row gap-3 md:items-center md:justify-between mb-5">
          <div className="relative flex-1 max-w-md">
            <Search
              size={18}
              className="absolute left-3 top-1/2 -translate-y-1/2 text-muted-foreground"
            />
            <input
              value={search}
              onChange={(e) => {
                setError("");
                setIsFetching(true);
                setSearch(e.target.value);
              }}
              placeholder="Search transactions..."
              className="w-full pl-10 pr-4 py-3 border border-border rounded-xl text-sm outline-hidden focus:ring-2 focus:ring-ring/30"
            />
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <MultiSelectFilter label="Type" options={["income", "expense"]} value={filters.type} onChange={(v) => { setError(""); setIsFetching(true); setFilters((f) => ({ ...f, type: v })); }} getLabel={(v) => v === "income" ? "Income" : "Expense"} />
            <MultiSelectFilter label="Category" options={categories} value={filters.category} onChange={(v) => { setError(""); setIsFetching(true); setFilters((f) => ({ ...f, category: v })); }} />
            <MultiSelectFilter label="Account" options={accounts.map((a) => a.id)} getLabel={(id) => accounts.find((a) => String(a.id) === String(id))?.name || String(id)} value={filters.account} onChange={(v) => { setError(""); setIsFetching(true); setFilters((f) => ({ ...f, account: v })); }} />

            <button
              onClick={() => { void refreshData(); }}
              disabled={isFetching}
              className="flex items-center gap-2 p-3 border border-border rounded-xl text-muted-foreground hover:bg-muted disabled:opacity-60"
              title="Refresh transactions"
              aria-label="Refresh transactions"
            >
              <RefreshCw size={17} className={isFetching ? "animate-spin" : ""} />
              <span className="text-xs hidden sm:inline">{isFetching ? "Refreshing..." : "Refresh"}</span>
            </button>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left min-w-[650px]">
            <thead>
              <tr className="text-xs uppercase tracking-wide text-muted-foreground border-b border-border">
                <th className="py-3 font-medium">Transaction</th>
                <th className="py-3 font-medium">Category</th>
                <th className="py-3 font-medium">Account</th>
                <th className="py-3 font-medium">
                  <button
                    type="button"
                    onClick={() => cycleSort("date")}
                    className="inline-flex items-center gap-1 hover:text-primary"
                    title="Sort date: ascending, descending, reset to newest first"
                  >
                    Date <span aria-hidden="true">{sortIndicator("date")}</span>
                  </button>
                </th>
                <th className="py-3 font-medium">
                  <button
                    type="button"
                    onClick={() => cycleSort("amount")}
                    className="inline-flex items-center gap-1 hover:text-primary"
                    title="Sort amount: ascending, descending, reset"
                  >
                    Amount <span aria-hidden="true">{sortIndicator("amount")}</span>
                  </button>
                </th>
                <th className="py-3 font-medium text-right">Actions</th>
              </tr>
            </thead>
            <tbody>
              {displayedTransactions.map((transaction) => {
                const isIncome = transaction.transaction_type === "income";
                const account = allAccounts.find(
                  (item) => Number(item.id) === Number(transaction.account_id)
                );
                return (
                  <tr
                    key={transaction.id}
                    className="border-b border-border last:border-0"
                  >
                    <td className="py-4">
                      <div className="flex items-center gap-3">
                        <div
                          className={`p-2 rounded-xl ${
                            isIncome
                              ? "bg-sage/10 text-sage"
                              : "bg-primary/10 text-primary"
                          }`}
                        >
                          {isIncome ? (
                            <ArrowDownLeft size={18} />
                          ) : (
                            <ArrowUpRight size={18} />
                          )}
                        </div>
                        <div>
                          <p className="text-sm font-semibold text-foreground">
                            {transaction.description || transaction.category}
                          </p>
                        </div>
                      </div>
                    </td>
                    <td className="py-4 text-sm text-muted-foreground">
                      {transaction.category}
                    </td>
                    <td className="py-4 text-sm text-muted-foreground">
                      {transaction.account_name || account?.name || "Unknown account"}
                      {(transaction.account_is_archived ?? account?.is_archived) && (
                        <span className="ml-2 text-xs text-muted-foreground">Archived</span>
                      )}
                    </td>
                    <td className="py-4 text-sm text-muted-foreground">
                      {new Date(
                        `${transaction.transaction_date}T00:00:00`
                      ).toLocaleDateString("en-IN")}
                    </td>
                    <td
                      className={`py-4 text-sm font-semibold ${
                        isIncome ? "text-sage" : "text-foreground"
                      }`}
                    >
                      {isIncome ? "+" : "-"}
                      {money(transaction.amount)}
                    </td>
                    <td className="py-4">
                      <div className="flex justify-end gap-2">
                        <button
                          onClick={() => openEditModal(transaction)}
                          className="p-2 rounded-lg text-muted-foreground hover:bg-primary/10 hover:text-primary"
                          title="Edit"
                        >
                          <Pencil size={16} />
                        </button>
                        <button
                          onClick={() => handleDelete(transaction)}
                          className="p-2 rounded-lg text-muted-foreground hover:bg-destructive/10 hover:text-destructive"
                          title="Delete"
                        >
                          <Trash2 size={16} />
                        </button>
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>

          {transactions.length === 0 && (
            <p className="empty-inline">
              No matching transactions found.
            </p>
          )}
        </div>
        <div className="flex items-center justify-between border-t border-border pt-5 mt-4">
            <p className="text-sm text-muted-foreground">
                Page {page}
            </p>

            <div className="flex gap-2">
                <button
                onClick={() => { void refreshData(page - 1, filters, search); }}
                disabled={page === 1 || loading}
                className="px-4 py-2 text-sm border border-border rounded-xl disabled:opacity-40 hover:bg-muted"
                >
                Previous
                </button>

                <button
                onClick={() => { void refreshData(page + 1, filters, search); }}
                disabled={!hasNext || loading}
                className="px-4 py-2 text-sm border border-border rounded-xl disabled:opacity-40 hover:bg-muted"
                >
                Next
                </button>
            </div>
            </div>
      </section>

      {modalOpen && (
        <div className="fixed inset-0 z-50 bg-black/30 flex items-center justify-center p-4">
          <div className="bg-card w-full max-w-lg rounded-3xl p-6 shadow-xl max-h-[90vh] overflow-y-auto">
            <div className="flex justify-between items-center mb-6">
              <h2 className="text-xl font-bold text-deep-plum">
                {editing ? "Edit transaction" : "Add transaction"}
              </h2>
              <button
                onClick={() => setModalOpen(false)}
                className="p-2 rounded-lg hover:bg-muted"
              >
                <X size={20} />
              </button>
            </div>

            <form onSubmit={handleSubmit} className="space-y-4">
              {formError && (
                <div
                  role="alert"
                  className="rounded-xl border border-destructive/30 bg-destructive/10 px-4 py-3 text-sm font-medium text-destructive"
                >
                  {formError}
                </div>
              )}
              <div>
              <label className="text-sm font-medium text-foreground">
                Account
              </label>
              {editing?.account_is_archived && (
                <p className="mt-1 text-xs text-muted-foreground">
                  Previous account: {editing.account_name} (Archived). Choose an active account to save changes.
                </p>
              )}

              <select
                required
                value={form.account_id}
                onChange={(e) => updateField("account_id", e.target.value)}
                className="w-full mt-2 p-3 border border-border rounded-xl bg-card"
              >
                <option value="">Select an account</option>

                {accounts.map((account) => (
                    <option key={account.id} value={account.id}>
                      {account.name}
                    </option>
                  ))}
              </select>
            </div>

              <div>
                <label className="text-sm font-medium text-foreground">
                  Transaction type
                </label>
                <select
                  value={form.transaction_type}
                  onChange={(e) =>
                    updateField("transaction_type", e.target.value)
                  }
                  className="w-full mt-2 p-3 border border-border rounded-xl bg-card"
                >
                  <option value="expense">Expense</option>
                  <option value="income">Income</option>
                </select>
              </div>

              <div>
                <label className="text-sm font-medium text-foreground">
                  Amount (₹)
                </label>
                <input
                  required
                  type="number"
                  min="0.01"
                  step="0.01"
                  value={form.amount}
                  onChange={(e) => updateField("amount", e.target.value)}
                  placeholder="0.00"
                  className="w-full mt-2 p-3 border border-border rounded-xl"
                />
              </div>

              <div className="relative">
                <label
                  htmlFor="transaction-category"
                  className="text-sm font-medium text-foreground"
                >
                  Category
                </label>
                <input
                  id="transaction-category"
                  required
                  autoComplete="off"
                  value={form.category}
                  onFocus={() => setCategoryMenuOpen(true)}
                  onBlur={() => setCategoryMenuOpen(false)}
                  onChange={(e) => {
                    updateField("category", e.target.value);
                    setCategoryMenuOpen(true);
                  }}
                  placeholder="Choose or type a category"
                  aria-autocomplete="list"
                  aria-expanded={categoryMenuOpen}
                  aria-controls="transaction-category-suggestions"
                  className="w-full mt-2 p-3 border border-border rounded-xl"
                />

                {categoryMenuOpen && (
                  <div
                    id="transaction-category-suggestions"
                    role="listbox"
                    className="absolute z-20 left-0 right-0 top-full mt-1 max-h-48 overflow-y-auto rounded-xl border border-border bg-card py-1 shadow-lg"
                  >
                    {categories.filter((category) =>
                      category.toLowerCase().includes(form.category.trim().toLowerCase())
                    ).length > 0 ? (
                      categories
                        .filter((category) =>
                          category.toLowerCase().includes(form.category.trim().toLowerCase())
                        )
                        .map((category) => (
                          <button
                            key={category}
                            type="button"
                            role="option"
                            aria-selected={form.category === category}
                            onMouseDown={(event) => event.preventDefault()}
                            onClick={() => {
                              updateField("category", category);
                              setCategoryMenuOpen(false);
                            }}
                            className="block w-full px-4 py-2.5 text-left text-sm text-foreground hover:bg-primary/10 hover:text-primary"
                          >
                            {category}
                          </button>
                        ))
                    ) : (
                      <p className="px-4 py-3 text-sm text-muted-foreground">
                        No matching category. Your new category will be saved.
                      </p>
                    )}
                  </div>
                )}
                <p className="mt-1 text-xs text-muted-foreground">
                  Select an existing category or type a new one.
                </p>
              </div>

              <div>
                <label className="text-sm font-medium text-foreground">
                  Description
                </label>
                <input
                  value={form.description}
                  onChange={(e) => updateField("description", e.target.value)}
                  placeholder="Optional details"
                  className="w-full mt-2 p-3 border border-border rounded-xl"
                />
              </div>

              <div>
                <label className="text-sm font-medium text-foreground">
                  Date
                </label>
                <input
                  required
                  type="date"
                  value={form.transaction_date}
                  onChange={(e) =>
                    updateField("transaction_date", e.target.value)
                  }
                  className="w-full mt-2 p-3 border border-border rounded-xl"
                />
              </div>

              <button
                disabled={saving}
                type="submit"
                className="w-full bg-primary hover:bg-primary/90 disabled:opacity-60 text-primary-foreground font-semibold py-3 rounded-xl"
              >
                {saving
                  ? "Saving..."
                  : editing
                    ? "Save changes"
                    : "Add transaction"}
              </button>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
