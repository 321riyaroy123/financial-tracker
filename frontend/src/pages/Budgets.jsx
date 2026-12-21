
import { useEffect, useState } from "react";
import {
  Plus,
  X,
  Pencil,
  Trash2,
  Wallet,
  TrendingUp,
  AlertTriangle,
  RefreshCw,
} from "lucide-react";
import api from "../services/api";

const currentDate = new Date();

const initialForm = {
  category: "",
  amount: "",
};

const formatCurrency = (amount) =>
  new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 2,
  }).format(Number(amount || 0));

const monthNames = [
  "January", "February", "March", "April", "May", "June",
  "July", "August", "September", "October", "November", "December",
];

export default function Budgets() {
  const [budgets, setBudgets] = useState([]);
  const [month, setMonth] = useState(currentDate.getMonth() + 1);
  const [year, setYear] = useState(currentDate.getFullYear());
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [showModal, setShowModal] = useState(false);
  const [editingBudget, setEditingBudget] = useState(null);
  const [form, setForm] = useState(initialForm);
  const [saving, setSaving] = useState(false);

  const fetchBudgets = async () => {
    try {
      setError("");
      const response = await api.get("/budgets/", {
        params: { month, year },
      });
      setBudgets(response.data);
    } catch (err) {
      setError(err.response?.data?.detail || "Could not load budgets.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    setLoading(true);
    fetchBudgets();
  }, [month, year]);

  const totalBudget = budgets.reduce(
    (sum, budget) => sum + Number(budget.amount || 0),
    0
  );

  const totalSpent = budgets.reduce(
    (sum, budget) => sum + Number(budget.spent || 0),
    0
  );

  const totalRemaining = totalBudget - totalSpent;
  const overspentCount = budgets.filter(
    (budget) => Number(budget.spent) > Number(budget.amount)
  ).length;

  const openCreateModal = () => {
    setEditingBudget(null);
    setForm(initialForm);
    setError("");
    setShowModal(true);
  };

  const openEditModal = (budget) => {
    setEditingBudget(budget);
    setForm({
      category: budget.category,
      amount: String(budget.amount),
    });
    setError("");
    setShowModal(true);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSaving(true);
    setError("");

    try {
      if (editingBudget) {
        await api.put(`/budgets/${editingBudget.id}`, {
          amount: form.amount,
        });
      } else {
        await api.post("/budgets/", {
          category: form.category.trim(),
          amount: form.amount,
          month,
          year,
        });
      }

      setShowModal(false);
      setForm(initialForm);
      setEditingBudget(null);
      await fetchBudgets();
    } catch (err) {
      setError(
        err.response?.data?.detail || "Could not save this budget."
      );
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (budget) => {
    if (!window.confirm(`Delete the ${budget.category} budget?`)) return;

    try {
      setError("");
      await api.delete(`/budgets/${budget.id}`);
      await fetchBudgets();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not delete budget.");
    }
  };

  const getProgress = (budget) => {
    const amount = Number(budget.amount || 0);
    const spent = Number(budget.spent || 0);
    return amount > 0 ? (spent / amount) * 100 : 0;
  };

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="text-sm font-medium text-violet-500">
            Plan your spending
          </p>
          <h1 className="mt-1 text-3xl font-bold text-slate-800">
            Budgets
          </h1>
          <p className="mt-2 text-slate-500">
            Set limits and keep your spending on track.
          </p>
        </div>

        <button
          onClick={openCreateModal}
          className="flex items-center gap-2 rounded-xl bg-violet-600 px-5 py-3 font-semibold text-white shadow-sm hover:bg-violet-700"
        >
          <Plus size={18} />
          Add budget
        </button>
      </div>

      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}

      <div className="flex flex-wrap items-center gap-3 rounded-2xl border border-violet-100 bg-white p-4">
        <span className="text-sm font-medium text-slate-600">
          Budget period
        </span>

        <select
          value={month}
          onChange={(e) => setMonth(Number(e.target.value))}
          className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm outline-none focus:border-violet-400"
        >
          {monthNames.map((name, index) => (
            <option key={name} value={index + 1}>
              {name}
            </option>
          ))}
        </select>

        <select
          value={year}
          onChange={(e) => setYear(Number(e.target.value))}
          className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm outline-none focus:border-violet-400"
        >
          {[currentDate.getFullYear() - 1, currentDate.getFullYear(),
            currentDate.getFullYear() + 1].map((value) => (
            <option key={value} value={value}>
              {value}
            </option>
          ))}
        </select>

        <button
          onClick={fetchBudgets}
          className="ml-auto flex items-center gap-2 rounded-lg px-3 py-2 text-sm text-slate-500 hover:bg-violet-50 hover:text-violet-700"
        >
          <RefreshCw size={15} />
          Refresh
        </button>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <div className="rounded-2xl border border-violet-100 bg-white p-5">
          <Wallet className="text-violet-500" size={21} />
          <p className="mt-4 text-sm text-slate-500">Total budget</p>
          <p className="mt-1 text-xl font-bold text-slate-800">
            {formatCurrency(totalBudget)}
          </p>
        </div>

        <div className="rounded-2xl border border-violet-100 bg-white p-5">
          <TrendingUp className="text-blue-500" size={21} />
          <p className="mt-4 text-sm text-slate-500">Total spent</p>
          <p className="mt-1 text-xl font-bold text-slate-800">
            {formatCurrency(totalSpent)}
          </p>
        </div>

        <div className="rounded-2xl border border-violet-100 bg-white p-5">
          <Wallet className="text-emerald-500" size={21} />
          <p className="mt-4 text-sm text-slate-500">Budget remaining</p>
          <p className={`mt-1 text-xl font-bold ${
            totalRemaining < 0 ? "text-red-600" : "text-slate-800"
          }`}>
            {formatCurrency(totalRemaining)}
          </p>
        </div>

        <div className="rounded-2xl border border-violet-100 bg-white p-5">
          <AlertTriangle
            className={overspentCount ? "text-red-500" : "text-emerald-500"}
            size={21}
          />
          <p className="mt-4 text-sm text-slate-500">Overspent categories</p>
          <p className="mt-1 text-xl font-bold text-slate-800">
            {overspentCount}
          </p>
        </div>
      </div>

      <div>
        <h2 className="mb-4 text-lg font-semibold text-slate-800">
          Category budgets
        </h2>

        {loading ? (
          <div className="rounded-2xl border border-violet-100 bg-white p-10 text-center text-slate-500">
            Loading budgets...
          </div>
        ) : budgets.length === 0 ? (
          <div className="rounded-2xl border border-dashed border-violet-200 bg-white p-12 text-center">
            <Wallet className="mx-auto text-violet-400" size={36} />
            <h3 className="mt-4 font-semibold text-slate-800">
              No budgets for this month
            </h3>
            <p className="mt-2 text-sm text-slate-500">
              Create a category budget to start tracking your spending.
            </p>
          </div>
        ) : (
          <div className="grid gap-4 lg:grid-cols-2">
            {budgets.map((budget) => {
              const spent = Number(budget.spent || 0);
              const limit = Number(budget.amount || 0);
              const remaining = limit - spent;
              const percentage = getProgress(budget);
              const overspent = spent > limit;

              return (
                <div
                  key={budget.id}
                  className="rounded-2xl border border-violet-100 bg-white p-5 shadow-sm"
                >
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <h3 className="font-semibold capitalize text-slate-800">
                        {budget.category}
                      </h3>
                      <p className="mt-1 text-sm text-slate-500">
                        {formatCurrency(spent)} spent of{" "}
                        {formatCurrency(limit)}
                      </p>
                    </div>

                    <div className="flex gap-1">
                      <button
                        onClick={() => openEditModal(budget)}
                        title="Edit budget"
                        className="rounded-lg p-2 text-slate-400 hover:bg-violet-50 hover:text-violet-700"
                      >
                        <Pencil size={16} />
                      </button>
                      <button
                        onClick={() => handleDelete(budget)}
                        title="Delete budget"
                        className="rounded-lg p-2 text-slate-400 hover:bg-red-50 hover:text-red-600"
                      >
                        <Trash2 size={16} />
                      </button>
                    </div>
                  </div>

                  <div className="mt-5 h-3 overflow-hidden rounded-full bg-slate-100">
                    <div
                      className={`h-full rounded-full transition-all ${
                        overspent
                          ? "bg-red-500"
                          : percentage >= 80
                          ? "bg-amber-400"
                          : "bg-violet-500"
                      }`}
                      style={{ width: `${Math.min(percentage, 100)}%` }}
                    />
                  </div>

                  <div className="mt-3 flex items-center justify-between text-sm">
                    <span className={`font-medium ${
                      overspent
                        ? "text-red-600"
                        : percentage >= 80
                        ? "text-amber-600"
                        : "text-violet-600"
                    }`}>
                      {percentage.toFixed(1)}% used
                    </span>

                    <span className={overspent
                      ? "font-semibold text-red-600"
                      : "text-slate-500"
                    }>
                      {overspent
                        ? `${formatCurrency(Math.abs(remaining))} over budget`
                        : `${formatCurrency(remaining)} remaining`}
                    </span>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {showModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4">
          <div className="w-full max-w-md rounded-2xl bg-white p-6 shadow-xl">
            <div className="mb-6 flex items-center justify-between">
              <div>
                <h2 className="text-xl font-bold text-slate-800">
                  {editingBudget ? "Edit budget" : "Create budget"}
                </h2>
                <p className="mt-1 text-sm text-slate-500">
                  {monthNames[month - 1]} {year}
                </p>
              </div>

              <button
                onClick={() => setShowModal(false)}
                className="rounded-lg p-2 text-slate-400 hover:bg-slate-100"
              >
                <X size={20} />
              </button>
            </div>

            <form onSubmit={handleSubmit} className="space-y-4">
              <div>
                <label className="mb-1 block text-sm font-medium text-slate-700">
                  Category
                </label>
                <input
                  required
                  disabled={!!editingBudget}
                  value={form.category}
                  onChange={(e) =>
                    setForm({ ...form, category: e.target.value })
                  }
                  placeholder="e.g. Food, Transport, Shopping"
                  className="w-full rounded-xl border border-slate-200 px-4 py-3 outline-none focus:border-violet-400 disabled:bg-slate-50"
                />
              </div>

              <div>
                <label className="mb-1 block text-sm font-medium text-slate-700">
                  Monthly spending limit (₹)
                </label>
                <input
                  required
                  type="number"
                  min="0.01"
                  step="0.01"
                  value={form.amount}
                  onChange={(e) =>
                    setForm({ ...form, amount: e.target.value })
                  }
                  placeholder="e.g. 5000"
                  className="w-full rounded-xl border border-slate-200 px-4 py-3 outline-none focus:border-violet-400"
                />
              </div>

              <button
                type="submit"
                disabled={saving}
                className="w-full rounded-xl bg-violet-600 py-3 font-semibold text-white hover:bg-violet-700 disabled:opacity-60"
              >
                {saving ? "Saving..." : editingBudget ? "Save changes" : "Create budget"}
              </button>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}