
import { useEffect, useState, useRef, useCallback } from "react";
import {
  Plus, Search, Pencil, Trash2, X,
  ArrowDownLeft, ArrowUpRight, RefreshCw
} from "lucide-react";

import api from "../services/api";

const money = (value) =>
  new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 2,
  }).format(Number(value || 0));

const initialForm = {
  account_id: "",
  transaction_type: "expense",
  amount: "",
  category: "",
  description: "",
  transaction_date: new Date().toISOString().slice(0, 10),
};

const PAGE_SIZE = 50;

export default function Transactions() {
  const [transactions, setTransactions] = useState([]);
  const [accounts, setAccounts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const [typeFilter, setTypeFilter] = useState("all");
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState(null);
  const [form, setForm] = useState(initialForm);
  const [saving, setSaving] = useState(false);
  const [page, setPage] = useState(1);
  const [hasNext, setHasNext] = useState(false);
  const [isFetching, setIsFetching] = useState(false);

  const requestIdRef = useRef(0);
  const firstFilterEffect = useRef(true);

  const fetchData = useCallback(async (requestedPage, requestedType, requestedSearch) => {
    const requestId = ++requestIdRef.current;

    try {
        setError("");
        setIsFetching(true);

        const params = {
        skip: (requestedPage - 1) * PAGE_SIZE,
        limit: PAGE_SIZE + 1,
        };

        if (requestedType !== "all") {
        params.transaction_type = requestedType;
        }

        if (requestedSearch.trim()) {
        params.search = requestedSearch.trim();
        }

        const [transactionRes, accountRes] = await Promise.all([
        api.get("/transactions/", { params }),
        api.get("/accounts/"),
        ]);

        // Ignore responses from outdated requests.
        if (requestId !== requestIdRef.current) return;

        const results = transactionRes.data;

        setTransactions(results.slice(0, PAGE_SIZE));
        setHasNext(results.length > PAGE_SIZE);
        setAccounts(accountRes.data);
        setPage(requestedPage);
    } catch (err) {
        if (requestId === requestIdRef.current) {
        setError(err.response?.data?.detail || "Unable to load transactions.");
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
    fetchData(1, "all", "");
  }, [fetchData]);

  // Debounce search and type-filter changes.
  useEffect(() => {
    if (firstFilterEffect.current) {
        firstFilterEffect.current = false;
        return;
    }

    const timeoutId = setTimeout(() => {
        fetchData(1, typeFilter, search);
    }, 300);

    return () => clearTimeout(timeoutId);
  }, [search, typeFilter, fetchData]);

  function openCreateModal() {
    setEditing(null);
    setForm({
      ...initialForm,
      account_id: accounts[0]?.id?.toString() || "",
    });
    setModalOpen(true);
  }

  function openEditModal(transaction) {
    setEditing(transaction);
    setForm({
      account_id: transaction.account_id.toString(),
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
      await fetchData(page, typeFilter, search);
    } catch (err) {
      setError(err.response?.data?.detail || "Unable to save transaction.");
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
      await fetchData(page, typeFilter, search);
    } catch (err) {
      setError(err.response?.data?.detail || "Unable to delete transaction.");
    }
  }

  const filteredTransactions = transactions.filter((transaction) => {
    const matchesType =
      typeFilter === "all" || transaction.transaction_type === typeFilter;

    const accountName =
      accounts.find((a) => a.id === transaction.account_id)?.name || "";

    const searchText = [
      transaction.category,
      transaction.description,
      accountName,
    ].join(" ").toLowerCase();

    return matchesType && searchText.includes(search.toLowerCase());
  });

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
          <p className="text-sm text-gray-500">Income in filtered results</p>
          <p className="text-2xl font-bold text-green-600 mt-3">
            {money(totalIncome)}
          </p>
        </div>
        <div className="bg-white rounded-2xl border border-gray-100 p-5">
          <p className="text-sm text-gray-500">Expenses in filtered results</p>
          <p className="text-2xl font-bold text-[#392B4B] mt-3">
            {money(totalExpenses)}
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

          <div className="flex items-center gap-2">
            <select
              value={typeFilter}
              onChange={(e) => setTypeFilter(e.target.value)}
              className="border border-gray-200 rounded-xl px-3 py-3 text-sm bg-white"
            >
              <option value="all">All transactions</option>
              <option value="income">Income</option>
              <option value="expense">Expenses</option>
            </select>

            <button
              onClick={() => fetchData(page, typeFilter, search)}
              className="p-3 border border-gray-200 rounded-xl text-gray-500 hover:bg-gray-50"
              title="Refresh"
            >
              <RefreshCw size={17} />
            </button>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left min-w-[650px]">
            <thead>
              <tr className="text-xs uppercase tracking-wide text-gray-400 border-b border-gray-100">
                <th className="py-3 font-medium">Transaction</th>
                <th className="py-3 font-medium">Account</th>
                <th className="py-3 font-medium">Date</th>
                <th className="py-3 font-medium">Amount</th>
                <th className="py-3 font-medium text-right">Actions</th>
              </tr>
            </thead>
            <tbody>
              {transactions.map((transaction) => {
                const isIncome = transaction.transaction_type === "income";
                const account = accounts.find(
                  (a) => a.id === transaction.account_id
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
                          <p className="text-xs text-gray-400">
                            {transaction.category}
                          </p>
                        </div>
                      </div>
                    </td>
                    <td className="py-4 text-sm text-gray-500">
                      {account?.name || "Unknown account"}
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
                onClick={() => fetchData(page - 1, typeFilter, search)}
                disabled={page === 1 || loading}
                className="px-4 py-2 text-sm border border-gray-200 rounded-xl disabled:opacity-40 hover:bg-gray-50"
                >
                Previous
                </button>

                <button
                onClick={() => fetchData(page + 1, typeFilter, search)}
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
              {!editing && (
                <div>
                  <label className="text-sm font-medium text-gray-600">
                    Account
                  </label>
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
              )}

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

              <div>
                <label className="text-sm font-medium text-gray-600">
                  Category
                </label>
                <input
                  required
                  value={form.category}
                  onChange={(e) => updateField("category", e.target.value)}
                  placeholder="e.g. Food, Salary, Transport"
                  className="w-full mt-2 p-3 border border-gray-200 rounded-xl"
                />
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