import { useCallback, useEffect, useState } from "react";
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
import GardenEmptyState from "../components/GardenEmptyState";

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

  const fetchAccounts = useCallback(async () => {
    const response = await api.get("/accounts/");
    return response.data;
  }, []);

  useEffect(() => {
    let active = true;

    fetchAccounts()
      .then((data) => {
        if (!active) return;
        setError("");
        setAccounts(data);
      })
      .catch((err) => {
        if (!active) return;
        setError(err.response?.data?.detail || "Could not load accounts.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [fetchAccounts]);

  const refreshAccounts = async () => {
    setError("");
    try {
      setAccounts(await fetchAccounts());
    } catch (err) {
      setError(err.response?.data?.detail || "Could not load accounts.");
    } finally {
      setLoading(false);
    }
  };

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
      await refreshAccounts();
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
      await refreshAccounts();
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
    <div className="clover-page clover-accounts-page space-y-8">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="text-sm font-medium text-primary">Your finances</p>
          <h1 className="mt-1 text-3xl font-bold text-foreground">Accounts</h1>
          <p className="mt-2 text-muted-foreground">
            Keep track of where your money lives.
          </p>
        </div>

        <button
          onClick={() => {
            setForm(initialForm);
            setError("");
            setShowModal(true);
          }}
          className="flex items-center gap-2 rounded-xl bg-primary px-5 py-3 font-semibold text-primary-foreground shadow-sm transition hover:bg-primary/90"
        >
          <Plus size={18} />
          Add account
        </button>
      </div>

      {error && (
        <div className="rounded-xl border border-destructive/30 bg-destructive/10 px-4 py-3 text-sm text-destructive">
          {error}
        </div>
      )}

      <div className="rounded-2xl bg-linear-to-br from-primary to-lavender p-6 text-primary-foreground shadow-sm">
        <div className="flex items-center gap-2 text-primary-foreground/80">
          <Wallet size={20} />
          <span className="text-sm font-medium">Combined account balance</span>
        </div>
        <p className="mt-4 text-3xl font-bold">
          {formatCurrency(totalBalance)}
        </p>
        <p className="mt-2 text-sm text-primary-foreground/80">
          Across {accounts.length} {accounts.length === 1 ? "account" : "accounts"}
        </p>
      </div>

      <div className="flex items-center justify-between">
        <h2 className="text-lg font-semibold text-foreground">
          All accounts
        </h2>
        <button
          onClick={() => {
            setError("");
            void refreshAccounts();
          }}
          className="flex items-center gap-2 rounded-lg px-3 py-2 text-sm text-muted-foreground hover:bg-primary/10 hover:text-primary"
        >
          <RefreshCw size={15} />
          Refresh
        </button>
      </div>

      {loading ? (
        <div className="rounded-2xl border border-primary/25 bg-card p-10 text-center text-muted-foreground">
          Loading accounts...
        </div>
      ) : accounts.length === 0 ? (
        <GardenEmptyState icon={Wallet} title="No accounts yet" description="Add your first account to start tracking your money." />
      ) : (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {accounts.map((account) => {
            const Icon =
              accountIcons[account.account_type?.toLowerCase()] || Wallet;

            return (
              <div
                key={account.id}
                className="rounded-2xl border border-primary/25 bg-card p-5 shadow-sm transition hover:-translate-y-0.5 hover:shadow-md"
              >
                <div className="flex items-start justify-between">
                  <div className="rounded-xl bg-primary/10 p-3 text-primary">
                    <Icon size={22} />
                  </div>

                  <button
                    onClick={() => setAccountToDelete(account)}
                    title="Archive account"
                    className="rounded-lg p-2 text-muted-foreground transition hover:bg-destructive/10 hover:text-destructive"
                  >
                    <Trash2 size={17} />
                  </button>
                </div>

                <h3 className="mt-5 font-semibold text-foreground">
                  {account.name}
                </h3>
                <p className="mt-1 text-xs capitalize text-muted-foreground">
                  {account.account_type?.replaceAll("_", " ")}
                </p>

                <p className="mt-4 text-2xl font-bold text-foreground">
                  {formatCurrency(account.balance)}
                </p>
              </div>
            );
          })}
        </div>
      )}

      {showModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-border p-4">
          <div className="w-full max-w-md rounded-2xl bg-card p-6 shadow-xl">
            <div className="mb-6 flex items-center justify-between">
              <div>
                <h2 className="text-xl font-bold text-foreground">
                  Add account
                </h2>
                <p className="mt-1 text-sm text-muted-foreground">
                  Enter your account details.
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
                  Account name
                </label>
                <input
                  required
                  value={form.name}
                  onChange={(e) =>
                    setForm({ ...form, name: e.target.value })
                  }
                  placeholder="e.g. HDFC Savings"
                  className="w-full rounded-xl border border-border px-4 py-3 outline-hidden focus:border-primary/25 focus:ring-2 focus:ring-ring/30"
                />
              </div>

              <div>
                <label className="mb-1 block text-sm font-medium text-foreground">
                  Account type
                </label>
                <select
                  value={form.account_type}
                  onChange={(e) =>
                    setForm({ ...form, account_type: e.target.value })
                  }
                  className="w-full rounded-xl border border-border bg-card px-4 py-3 outline-hidden focus:border-primary/25"
                >
                  <option value="bank">Bank account</option>
                  <option value="savings">Savings</option>
                  <option value="cash">Cash</option>
                  <option value="credit">Credit card</option>
                  <option value="other">Other</option>
                </select>
              </div>

              <div>
                <label className="mb-1 block text-sm font-medium text-foreground">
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
                  className="w-full rounded-xl border border-border px-4 py-3 outline-hidden focus:border-primary/25 focus:ring-2 focus:ring-ring/30"
                />
              </div>

              <button
                type="submit"
                disabled={saving}
                className="w-full rounded-xl bg-primary py-3 font-semibold text-primary-foreground transition hover:bg-primary/90 disabled:opacity-60"
              >
                {saving ? "Creating..." : "Create account"}
              </button>
            </form>
          </div>
        </div>
      )}

      {accountToDelete && (
        <div
          className="fixed inset-0 z-[60] flex items-center justify-center bg-border backdrop-blur-sm p-4"
          onClick={() => !deleting && setAccountToDelete(null)}
        >
          <div
            role="dialog"
            aria-modal="true"
            aria-labelledby="delete-account-title"
            className="w-full max-w-md rounded-2xl bg-card p-6 shadow-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="mb-5 flex items-center gap-3">
              <div className="rounded-xl bg-destructive/10 p-3 text-destructive">
                <Trash2 size={22} />
              </div>

              <div>
                <h2
                  id="delete-account-title"
                  className="text-xl font-bold text-foreground"
                >
                  Archive account?
                </h2>
                <p className="text-sm text-muted-foreground">
                  You can keep its history without using it for new activity.
                </p>
              </div>
            </div>

            <p className="text-sm leading-relaxed text-foreground mb-6">
              Are you sure you want to archive{" "}
              <span className="font-semibold text-foreground">
                {accountToDelete.name}
              </span>
              ? Its transactions will remain available, and active recurring payments linked to it will be cancelled.
            </p>

            <div className="flex justify-end gap-3">
              <button
                onClick={() => setAccountToDelete(null)}
                disabled={deleting}
                className="rounded-xl border border-border px-5 py-2.5 text-sm font-semibold text-foreground hover:bg-muted disabled:opacity-50"
              >
                Cancel
              </button>

              <button
                onClick={handleDelete}
                disabled={deleting}
                className="rounded-xl bg-destructive px-5 py-2.5 text-sm font-semibold text-primary-foreground hover:bg-destructive disabled:opacity-60"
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
