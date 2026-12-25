
import { useCallback, useEffect, useState } from "react";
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
import GardenEmptyState from "../components/GardenEmptyState";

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

  const fetchBudgets = useCallback(async () => {
    const response = await api.get("/budgets/", {
      params: { month, year },
    });
    return response.data;
  }, [month, year]);

  useEffect(() => {
    let active = true;

    fetchBudgets()
      .then((data) => {
        if (!active) return;
        setError("");
        setBudgets(data);
      })
      .catch((err) => {
        if (!active) return;
        setError(err.response?.data?.detail || "Could not load budgets.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [fetchBudgets]);

  const refreshBudgets = async () => {
    setError("");
    try {
      setBudgets(await fetchBudgets());
    } catch (err) {
      setError(err.response?.data?.detail || "Could not load budgets.");
    } finally {
      setLoading(false);
    }
  };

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
      await refreshBudgets();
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
      await refreshBudgets();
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
    <div className="clover-page clover-budgets-page space-y-8">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="text-sm font-medium text-primary">
            Plan your spending
          </p>
          <h1 className="mt-1 text-3xl font-bold text-foreground">
            Budgets
          </h1>
          <p className="mt-2 text-muted-foreground">
            Set limits and keep your spending on track.
          </p>
        </div>

        <button
          onClick={openCreateModal}
          className="flex items-center gap-2 rounded-xl bg-primary px-5 py-3 font-semibold text-primary-foreground shadow-sm hover:bg-primary/90"
        >
          <Plus size={18} />
          Add budget
        </button>
      </div>

      {error && (
        <div className="rounded-xl border border-destructive/30 bg-destructive/10 px-4 py-3 text-sm text-destructive">
          {error}
        </div>
      )}

      <div className="flex flex-wrap items-center gap-3 rounded-2xl border border-primary/25 bg-card p-4">
        <span className="text-sm font-medium text-foreground">
          Budget period
        </span>

        <select
          value={month}
          onChange={(e) => { setLoading(true); setError(""); setMonth(Number(e.target.value)); }}
          className="rounded-xl border border-border bg-card px-3 py-2 text-sm outline-hidden focus:border-primary/25"
        >
          {monthNames.map((name, index) => (
            <option key={name} value={index + 1}>
              {name}
            </option>
          ))}
        </select>

        <select
          value={year}
          onChange={(e) => { setLoading(true); setError(""); setYear(Number(e.target.value)); }}
          className="rounded-xl border border-border bg-card px-3 py-2 text-sm outline-hidden focus:border-primary/25"
        >
          {[currentDate.getFullYear() - 1, currentDate.getFullYear(),
            currentDate.getFullYear() + 1].map((value) => (
            <option key={value} value={value}>
              {value}
            </option>
          ))}
        </select>

        <button
          onClick={() => {
            setError("");
            void refreshBudgets();
          }}
          className="ml-auto flex items-center gap-2 rounded-lg px-3 py-2 text-sm text-muted-foreground hover:bg-primary/10 hover:text-primary"
        >
          <RefreshCw size={15} />
          Refresh
        </button>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <div className="rounded-2xl border border-primary/25 bg-card p-5">
          <Wallet className="text-primary" size={21} />
          <p className="mt-4 text-sm text-muted-foreground">Total budget</p>
          <p className="mt-1 text-xl font-bold text-foreground">
            {formatCurrency(totalBudget)}
          </p>
        </div>

        <div className="rounded-2xl border border-primary/25 bg-card p-5">
          <TrendingUp className="text-sage" size={21} />
          <p className="mt-4 text-sm text-muted-foreground">Total spent</p>
          <p className="mt-1 text-xl font-bold text-foreground">
            {formatCurrency(totalSpent)}
          </p>
        </div>

        <div className="rounded-2xl border border-primary/25 bg-card p-5">
          <Wallet className="text-sage" size={21} />
          <p className="mt-4 text-sm text-muted-foreground">Budget remaining</p>
          <p className={`mt-1 text-xl font-bold ${
            totalRemaining < 0 ? "text-destructive" : "text-foreground"
          }`}>
            {formatCurrency(totalRemaining)}
          </p>
        </div>

        <div className="rounded-2xl border border-primary/25 bg-card p-5">
          <AlertTriangle
            className={overspentCount ? "text-destructive" : "text-sage"}
            size={21}
          />
          <p className="mt-4 text-sm text-muted-foreground">Overspent categories</p>
          <p className="mt-1 text-xl font-bold text-foreground">
            {overspentCount}
          </p>
        </div>
      </div>

      <div>
        <h2 className="mb-4 text-lg font-semibold text-foreground">
          Category budgets
        </h2>

        {loading ? (
          <div className="rounded-2xl border border-primary/25 bg-card p-10 text-center text-muted-foreground">
            Loading budgets...
          </div>
        ) : budgets.length === 0 ? (
          <GardenEmptyState compact icon={Wallet} title="No budgets for this month" description="Create a category budget to start tracking your spending." />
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
                  className="rounded-2xl border border-primary/25 bg-card p-5 shadow-sm"
                >
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <h3 className="font-semibold capitalize text-foreground">
                        {budget.category}
                      </h3>
                      <p className="mt-1 text-sm text-muted-foreground">
                        {formatCurrency(spent)} spent of{" "}
                        {formatCurrency(limit)}
                      </p>
                    </div>

                    <div className="flex gap-1">
                      <button
                        onClick={() => openEditModal(budget)}
                        title="Edit budget"
                        className="rounded-lg p-2 text-muted-foreground hover:bg-primary/10 hover:text-primary"
                      >
                        <Pencil size={16} />
                      </button>
                      <button
                        onClick={() => handleDelete(budget)}
                        title="Delete budget"
                        className="rounded-lg p-2 text-muted-foreground hover:bg-destructive/10 hover:text-destructive"
                      >
                        <Trash2 size={16} />
                      </button>
                    </div>
                  </div>

                  <div className="mt-5 h-3 overflow-hidden rounded-full bg-muted">
                    <div
                      className={`h-full rounded-full transition-all ${
                        overspent
                          ? "bg-destructive"
                          : percentage >= 80
                          ? "bg-warning"
                          : "bg-primary"
                      }`}
                      style={{ width: `${Math.min(percentage, 100)}%` }}
                    />
                  </div>

                  <div className="mt-3 flex items-center justify-between text-sm">
                    <span className={`font-medium ${
                      overspent
                        ? "text-destructive"
                        : percentage >= 80
                        ? "text-warning"
                        : "text-primary"
                    }`}>
                      {percentage.toFixed(1)}% used
                    </span>

                    <span className={overspent
                      ? "font-semibold text-destructive"
                      : "text-muted-foreground"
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
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-border p-4">
          <div className="w-full max-w-md rounded-2xl bg-card p-6 shadow-xl">
            <div className="mb-6 flex items-center justify-between">
              <div>
                <h2 className="text-xl font-bold text-foreground">
                  {editingBudget ? "Edit budget" : "Create budget"}
                </h2>
                <p className="mt-1 text-sm text-muted-foreground">
                  {monthNames[month - 1]} {year}
                </p>
              </div>

              <button
                onClick={() => setShowModal(false)}
                className="rounded-lg p-2 text-muted-foreground hover:bg-muted"
              >
                <X size={20} />
              </button>
            </div>

            <form onSubmit={handleSubmit} className="space-y-4">
              <div>
                <label className="mb-1 block text-sm font-medium text-foreground">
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
                  className="w-full rounded-xl border border-border px-4 py-3 outline-hidden focus:border-primary/25 disabled:bg-muted"
                />
              </div>

              <div>
                <label className="mb-1 block text-sm font-medium text-foreground">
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
                  className="w-full rounded-xl border border-border px-4 py-3 outline-hidden focus:border-primary/25"
                />
              </div>

              <button
                type="submit"
                disabled={saving}
                className="w-full rounded-xl bg-primary py-3 font-semibold text-primary-foreground hover:bg-primary/90 disabled:opacity-60"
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
