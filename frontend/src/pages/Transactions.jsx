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
        setError("");
        setIsFetching(true);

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

        // Ignore responses from outdated requests.
        if (requestId !== requestIdRef.current) return;

        const results = transactionRes.data;

        setTransactions(results.slice(0, PAGE_SIZE));
        setHasNext(results.length > PAGE_SIZE);
        setAccounts(accountRes.data);
        setAllAccounts(allAccountsRes.data);
        setCategories(categoryRes.data);
        setPage(requestedPage);
    } catch (err) {
        if (requestId === requestIdRef.current) {
        setError(getErrorMessage(err, "Unable to load transactions."));
        }
    } finally {
        if (requestId === requestIdRef.current) {
        setLoading(false);
        setIsFetching(false);
        }
    }
    }, []);

  // Initial data fetch.
  useEffect(() => {
    fetchData(1, { type: { mode: "is", values: [] }, category: { mode: "is", values: [] }, account: { mode: "is", values: [] } }, "");
  }, [fetchData]);

  // Debounce search and filter changes.
  useEffect(() => {
    if (firstFilterEffect.current) {
        firstFilterEffect.current = false;
        return;
    }

    setSortConfig({ field: null, direction: null });
    const timeoutId = setTimeout(() => {
        fetchData(1, filters, search);
    }, 300);

    return () => clearTimeout(timeoutId);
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
      await fetchData(page, filters, search);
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
      await fetchData(page, filters, search);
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
    return <p className="text-[#8056A8] p-8">Loading transactions...</p>;
  }

  return (
    <div className="max-w-7xl mx-auto space-y-7">
      <div className="flex flex-wrap justify-between items-center gap-4">
        <div>
          <p className="text-sm text-gray-400">Your financial activity</p>
          <h1 className="text-3xl font-bold text-[#392B4B] mt-1">
            Transactions
          </h1>
          <p className="text-gray-500 mt-2">
            Keep track of every rupee coming in and going out.
          </p>
        </div>

        <button
          onClick={openCreateModal}
          disabled={accounts.length === 0}
          className="flex items-center gap-2 bg-[#8056A8] hover:bg-[#704794] disabled:opacity-50 text-white px-5 py-3 rounded-xl text-sm font-semibold"
        >
          <Plus size={18} />
          Add transaction
        </button>
      </div>

      {error && (
        <div className="bg-red-50 text-red-600 rounded-xl p-4 text-sm">
          {error}
        </div>
      )}

      {accounts.length === 0 && (
        <div className="bg-amber-50 text-amber-800 rounded-xl p-4 text-sm">
          Create a financial account before adding transactions.
        </div>
      )}

      <div className="grid sm:grid-cols-2 gap-4">
        <div className="bg-white rounded-2xl border border-gray-100 p-5">
          <p className="text-sm text-gray-500">Income on this page</p>
          <p className="text-2xl font-bold text-green-600 mt-3">
            {money(totalIncome)}
          </p>
          <p className="text-xs text-gray-400 mt-2">
            {latestIncome
              ? `Latest added: ${latestIncome.category} · ${money(latestIncome.amount)} · ${new Date(`${latestIncome.transaction_date}T00:00:00`).toLocaleDateString("en-IN")}`
              : "No income transactions on this page"}
          </p>
        </div>
        <div className="bg-white rounded-2xl border border-gray-100 p-5">
          <p className="text-sm text-gray-500">Expenses on this page</p>
          <p className="text-2xl font-bold text-[#392B4B] mt-3">
            {money(totalExpenses)}
          </p>
          <p className="text-xs text-gray-400 mt-2">
            {latestExpense
              ? `Latest added: ${latestExpense.category} · ${money(latestExpense.amount)} · ${new Date(`${latestExpense.transaction_date}T00:00:00`).toLocaleDateString("en-IN")}`
              : "No expense transactions on this page"}
          </p>
        </div>
      </div>

      <section className="bg-white rounded-2xl border border-gray-100 p-5">
        <div className="flex flex-col md:flex-row gap-3 md:items-center md:justify-between mb-5">
          <div className="relative flex-1 max-w-md">
            <Search
              size={18}
              className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400"
            />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search transactions..."
              className="w-full pl-10 pr-4 py-3 border border-gray-200 rounded-xl text-sm outline-none focus:ring-2 focus:ring-purple-200"
            />
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <MultiSelectFilter label="Type" options={["income", "expense"]} value={filters.type} onChange={(v) => setFilters((f) => ({ ...f, type: v }))} getLabel={(v) => v === "income" ? "Income" : "Expense"} />
            <MultiSelectFilter label="Category" options={categories} value={filters.category} onChange={(v) => setFilters((f) => ({ ...f, category: v }))} />
            <MultiSelectFilter label="Account" options={accounts.map((a) => a.id)} getLabel={(id) => accounts.find((a) => String(a.id) === String(id))?.name || String(id)} value={filters.account} onChange={(v) => setFilters((f) => ({ ...f, account: v }))} />

            <button
              onClick={() => fetchData(page, filters, search)}
              disabled={isFetching}
              className="flex items-center gap-2 p-3 border border-gray-200 rounded-xl text-gray-500 hover:bg-gray-50 disabled:opacity-60"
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
              <tr className="text-xs uppercase tracking-wide text-gray-400 border-b border-gray-100">
                <th className="py-3 font-medium">Transaction</th>
                <th className="py-3 font-medium">Category</th>
                <th className="py-3 font-medium">Account</th>
                <th className="py-3 font-medium">
                  <button
                    type="button"
                    onClick={() => cycleSort("date")}
                    className="inline-flex items-center gap-1 hover:text-[#8056A8]"
                    title="Sort date: ascending, descending, reset to newest first"
                  >
                    Date <span aria-hidden="true">{sortIndicator("date")}</span>
                  </button>
                </th>
                <th className="py-3 font-medium">
                  <button
                    type="button"
                    onClick={() => cycleSort("amount")}
                    className="inline-flex items-center gap-1 hover:text-[#8056A8]"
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
                    className="border-b border-gray-50 last:border-0"
                  >
                    <td className="py-4">
                      <div className="flex items-center gap-3">
                        <div
                          className={`p-2 rounded-xl ${
                            isIncome
                              ? "bg-green-50 text-green-600"
                              : "bg-pink-50 text-pink-600"
                          }`}
                        >
                          {isIncome ? (
                            <ArrowDownLeft size={18} />
                          ) : (
                            <ArrowUpRight size={18} />
                          )}
                        </div>
                        <div>
                          <p className="text-sm font-semibold text-gray-700">
                            {transaction.description || transaction.category}
                          </p>
                        </div>
                      </div>
                    </td>
                    <td className="py-4 text-sm text-gray-500">
                      {transaction.category}
                    </td>
                    <td className="py-4 text-sm text-gray-500">
                      {transaction.account_name || account?.name || "Unknown account"}
                      {(transaction.account_is_archived ?? account?.is_archived) && (
                        <span className="ml-2 text-xs text-gray-400">Archived</span>
                      )}
                    </td>
                    <td className="py-4 text-sm text-gray-500">
                      {new Date(
                        `${transaction.transaction_date}T00:00:00`
                      ).toLocaleDateString("en-IN")}
                    </td>
                    <td
                      className={`py-4 text-sm font-semibold ${
                        isIncome ? "text-green-600" : "text-gray-700"
                      }`}
                    >
                      {isIncome ? "+" : "-"}
                      {money(transaction.amount)}
                    </td>
                    <td className="py-4">
                      <div className="flex justify-end gap-2">
                        <button
                          onClick={() => openEditModal(transaction)}
                          className="p-2 rounded-lg text-gray-400 hover:bg-purple-50 hover:text-purple-600"
                          title="Edit"
                        >
                          <Pencil size={16} />
                        </button>
                        <button
                          onClick={() => handleDelete(transaction)}
                          className="p-2 rounded-lg text-gray-400 hover:bg-red-50 hover:text-red-500"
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
            <p className="text-center text-sm text-gray-400 py-12">
              No matching transactions found.
            </p>
          )}
        </div>
        <div className="flex items-center justify-between border-t border-gray-100 pt-5 mt-4">
            <p className="text-sm text-gray-500">
                Page {page}
            </p>

            <div className="flex gap-2">
                <button
                onClick={() => fetchData(page - 1, filters, search)}
                disabled={page === 1 || loading}
                className="px-4 py-2 text-sm border border-gray-200 rounded-xl disabled:opacity-40 hover:bg-gray-50"
                >
                Previous
                </button>

                <button
                onClick={() => fetchData(page + 1, filters, search)}
                disabled={!hasNext || loading}
                className="px-4 py-2 text-sm border border-gray-200 rounded-xl disabled:opacity-40 hover:bg-gray-50"
                >
                Next
                </button>
            </div>
            </div>
      </section>

      {modalOpen && (
        <div className="fixed inset-0 z-50 bg-black/30 flex items-center justify-center p-4">
          <div className="bg-white w-full max-w-lg rounded-3xl p-6 shadow-xl max-h-[90vh] overflow-y-auto">
            <div className="flex justify-between items-center mb-6">
              <h2 className="text-xl font-bold text-[#392B4B]">
                {editing ? "Edit transaction" : "Add transaction"}
              </h2>
              <button
                onClick={() => setModalOpen(false)}
                className="p-2 rounded-lg hover:bg-gray-100"
              >
                <X size={20} />
              </button>
            </div>

            <form onSubmit={handleSubmit} className="space-y-4">
              {formError && (
                <div
                  role="alert"
                  className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm font-medium text-red-700"
                >
                  {formError}
                </div>
              )}
              <div>
              <label className="text-sm font-medium text-gray-600">
                Account
              </label>
              {editing?.account_is_archived && (
                <p className="mt-1 text-xs text-gray-500">
                  Previous account: {editing.account_name} (Archived). Choose an active account to save changes.
                </p>
              )}

              <select
                required
                value={form.account_id}
                onChange={(e) => updateField("account_id", e.target.value)}
                className="w-full mt-2 p-3 border border-gray-200 rounded-xl bg-white"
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
                <label className="text-sm font-medium text-gray-600">
                  Transaction type
                </label>
                <select
                  value={form.transaction_type}
                  onChange={(e) =>
                    updateField("transaction_type", e.target.value)
                  }
                  className="w-full mt-2 p-3 border border-gray-200 rounded-xl bg-white"
                >
                  <option value="expense">Expense</option>
                  <option value="income">Income</option>
                </select>
              </div>

              <div>
                <label className="text-sm font-medium text-gray-600">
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
                  className="w-full mt-2 p-3 border border-gray-200 rounded-xl"
                />
              </div>

              <div className="relative">
                <label
                  htmlFor="transaction-category"
                  className="text-sm font-medium text-gray-600"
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
                  className="w-full mt-2 p-3 border border-gray-200 rounded-xl"
                />

                {categoryMenuOpen && (
                  <div
                    id="transaction-category-suggestions"
                    role="listbox"
                    className="absolute z-20 left-0 right-0 top-full mt-1 max-h-48 overflow-y-auto rounded-xl border border-gray-200 bg-white py-1 shadow-lg"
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
                            className="block w-full px-4 py-2.5 text-left text-sm text-gray-700 hover:bg-purple-50 hover:text-[#8056A8]"
                          >
                            {category}
                          </button>
                        ))
                    ) : (
                      <p className="px-4 py-3 text-sm text-gray-500">
                        No matching category. Your new category will be saved.
                      </p>
                    )}
                  </div>
                )}
                <p className="mt-1 text-xs text-gray-400">
                  Select an existing category or type a new one.
                </p>
              </div>

              <div>
                <label className="text-sm font-medium text-gray-600">
                  Description
                </label>
                <input
                  value={form.description}
                  onChange={(e) => updateField("description", e.target.value)}
                  placeholder="Optional details"
                  className="w-full mt-2 p-3 border border-gray-200 rounded-xl"
                />
              </div>

              <div>
                <label className="text-sm font-medium text-gray-600">
                  Date
                </label>
                <input
                  required
                  type="date"
                  value={form.transaction_date}
                  onChange={(e) =>
                    updateField("transaction_date", e.target.value)
                  }
                  className="w-full mt-2 p-3 border border-gray-200 rounded-xl"
                />
              </div>

              <button
                disabled={saving}
                type="submit"
                className="w-full bg-[#8056A8] hover:bg-[#704794] disabled:opacity-60 text-white font-semibold py-3 rounded-xl"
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
