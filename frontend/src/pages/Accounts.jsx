import { useEffect, useState } from "react";
import {
  Plus,
  Wallet,
  Building2,
  Banknote,
  CreditCard,
  Trash2,
  X,
  RefreshCw,
} from "lucide-react";
import api from "../services/api";

const initialForm = {
  name: "",
  account_type: "bank",
  balance: "",
  currency: "INR",
};

const formatCurrency = (amount) =>
  new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 2,
  }).format(Number(amount || 0));

const accountIcons = {
  bank: Building2,
  savings: Wallet,
  cash: Banknote,
  credit: CreditCard,
};

export default function Accounts() {
  const [accounts, setAccounts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [showModal, setShowModal] = useState(false);
  const [form, setForm] = useState(initialForm);
  const [saving, setSaving] = useState(false);
  const [accountToDelete, setAccountToDelete] = useState(null);
  const [deleting, setDeleting] = useState(false);

  const fetchAccounts = async () => {
    try {
      setError("");
      const response = await api.get("/accounts/");
      setAccounts(response.data);
    } catch (err) {
      setError(err.response?.data?.detail || "Could not load accounts.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchAccounts();
  }, []);

  const totalBalance = accounts.reduce(
    (total, account) => total + Number(account.balance || 0),
    0
  );

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSaving(true);
    setError("");

    try {
      await api.post("/accounts/", {
        ...form,
        balance: form.balance,
      });

      setShowModal(false);
      setForm(initialForm);
      await fetchAccounts();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not create account.");
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async () => {
    if (!accountToDelete) return;

    setDeleting(true);
    setError("");

    try {
      await api.delete(`/accounts/${accountToDelete.id}`);
      setAccountToDelete(null);
      await fetchAccounts();
    } catch (err) {
      setError(
        err.response?.data?.detail ||
        "Could not archive this account."
      );
      setAccountToDelete(null);
    } finally {
      setDeleting(false);
    }
  };

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="text-sm font-medium text-violet-500">Your finances</p>
          <h1 className="mt-1 text-3xl font-bold text-slate-800">Accounts</h1>
          <p className="mt-2 text-slate-500">
            Keep track of where your money lives.
          </p>
        </div>

        <button
          onClick={() => {
            setForm(initialForm);
            setError("");
            setShowModal(true);
          }}
          className="flex items-center gap-2 rounded-xl bg-violet-600 px-5 py-3 font-semibold text-white shadow-sm transition hover:bg-violet-700"
        >
          <Plus size={18} />
          Add account
        </button>
      </div>

      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}

      <div className="rounded-2xl bg-gradient-to-br from-violet-600 to-purple-500 p-6 text-white shadow-sm">
        <div className="flex items-center gap-2 text-violet-100">
          <Wallet size={20} />
          <span className="text-sm font-medium">Combined account balance</span>
        </div>
        <p className="mt-4 text-3xl font-bold">
          {formatCurrency(totalBalance)}
        </p>
        <p className="mt-2 text-sm text-violet-100">
          Across {accounts.length} {accounts.length === 1 ? "account" : "accounts"}
        </p>
      </div>

      <div className="flex items-center justify-between">
        <h2 className="text-lg font-semibold text-slate-800">
          All accounts
        </h2>
        <button
          onClick={fetchAccounts}
          className="flex items-center gap-2 rounded-lg px-3 py-2 text-sm text-slate-500 hover:bg-violet-50 hover:text-violet-700"
        >
          <RefreshCw size={15} />
          Refresh
        </button>
      </div>

      {loading ? (
        <div className="rounded-2xl border border-violet-100 bg-white p-10 text-center text-slate-500">
          Loading accounts...
        </div>
      ) : accounts.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-violet-200 bg-white p-12 text-center">
          <Wallet className="mx-auto text-violet-400" size={36} />
          <h3 className="mt-4 font-semibold text-slate-800">
            No accounts yet
          </h3>
          <p className="mt-2 text-sm text-slate-500">
            Add your first account to start tracking your money.
          </p>
        </div>
      ) : (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {accounts.map((account) => {
            const Icon =
              accountIcons[account.account_type?.toLowerCase()] || Wallet;

            return (
              <div
                key={account.id}
                className="rounded-2xl border border-violet-100 bg-white p-5 shadow-sm transition hover:-translate-y-0.5 hover:shadow-md"
              >
                <div className="flex items-start justify-between">
                  <div className="rounded-xl bg-violet-50 p-3 text-violet-600">
                    <Icon size={22} />
                  </div>

                  <button
                    onClick={() => setAccountToDelete(account)}
                    title="Archive account"
                    className="rounded-lg p-2 text-slate-400 transition hover:bg-red-50 hover:text-red-600"
                  >
                    <Trash2 size={17} />
                  </button>
                </div>

                <h3 className="mt-5 font-semibold text-slate-800">
                  {account.name}
                </h3>
                <p className="mt-1 text-xs capitalize text-slate-400">
                  {account.account_type?.replaceAll("_", " ")}
                </p>

                <p className="mt-4 text-2xl font-bold text-slate-800">
                  {formatCurrency(account.balance)}
                </p>
              </div>
            );
          })}
        </div>
      )}

      {showModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4">
          <div className="w-full max-w-md rounded-2xl bg-white p-6 shadow-xl">
            <div className="mb-6 flex items-center justify-between">
              <div>
                <h2 className="text-xl font-bold text-slate-800">
                  Add account
                </h2>
                <p className="mt-1 text-sm text-slate-500">
                  Enter your account details.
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
                  Account name
                </label>
                <input
                  required
                  value={form.name}
                  onChange={(e) =>
                    setForm({ ...form, name: e.target.value })
                  }
                  placeholder="e.g. HDFC Savings"
                  className="w-full rounded-xl border border-slate-200 px-4 py-3 outline-none focus:border-violet-400 focus:ring-2 focus:ring-violet-100"
                />
              </div>

              <div>
                <label className="mb-1 block text-sm font-medium text-slate-700">
                  Account type
                </label>
                <select
                  value={form.account_type}
                  onChange={(e) =>
                    setForm({ ...form, account_type: e.target.value })
                  }
                  className="w-full rounded-xl border border-slate-200 bg-white px-4 py-3 outline-none focus:border-violet-400"
                >
                  <option value="bank">Bank account</option>
                  <option value="savings">Savings</option>
                  <option value="cash">Cash</option>
                  <option value="credit">Credit card</option>
                  <option value="other">Other</option>
                </select>
              </div>

              <div>
                <label className="mb-1 block text-sm font-medium text-slate-700">
                  Opening balance (₹)
                </label>
                <input
                  required
                  type="number"
                  min="0"
                  step="0.01"
                  value={form.balance}
                  onChange={(e) =>
                    setForm({ ...form, balance: e.target.value })
                  }
                  placeholder="0.00"
                  className="w-full rounded-xl border border-slate-200 px-4 py-3 outline-none focus:border-violet-400 focus:ring-2 focus:ring-violet-100"
                />
              </div>

              <button
                type="submit"
                disabled={saving}
                className="w-full rounded-xl bg-violet-600 py-3 font-semibold text-white transition hover:bg-violet-700 disabled:opacity-60"
              >
                {saving ? "Creating..." : "Create account"}
              </button>
            </form>
          </div>
        </div>
      )}

      {accountToDelete && (
        <div
          className="fixed inset-0 z-[60] flex items-center justify-center bg-slate-900/40 backdrop-blur-sm p-4"
          onClick={() => !deleting && setAccountToDelete(null)}
        >
          <div
            role="dialog"
            aria-modal="true"
            aria-labelledby="delete-account-title"
            className="w-full max-w-md rounded-2xl bg-white p-6 shadow-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="mb-5 flex items-center gap-3">
              <div className="rounded-xl bg-red-50 p-3 text-red-600">
                <Trash2 size={22} />
              </div>

              <div>
                <h2
                  id="delete-account-title"
                  className="text-xl font-bold text-slate-800"
                >
                  Archive account?
                </h2>
                <p className="text-sm text-slate-500">
                  You can keep its history without using it for new activity.
                </p>
              </div>
            </div>

            <p className="text-sm leading-relaxed text-slate-600 mb-6">
              Are you sure you want to archive{" "}
              <span className="font-semibold text-slate-800">
                {accountToDelete.name}
              </span>
              ? Its transactions will remain available, and active recurring payments linked to it will be cancelled.
            </p>

            <div className="flex justify-end gap-3">
              <button
                onClick={() => setAccountToDelete(null)}
                disabled={deleting}
                className="rounded-xl border border-slate-200 px-5 py-2.5 text-sm font-semibold text-slate-600 hover:bg-slate-50 disabled:opacity-50"
              >
                Cancel
              </button>

              <button
                onClick={handleDelete}
                disabled={deleting}
                className="rounded-xl bg-red-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-red-700 disabled:opacity-60"
              >
                {deleting ? "Archiving..." : "Archive account"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}