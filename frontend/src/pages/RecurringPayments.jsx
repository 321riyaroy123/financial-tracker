
import { useCallback, useEffect, useState } from "react";
import {
  Plus,
  RefreshCw,
  Pencil,
  Trash2,
  X,
  CalendarClock,
  CreditCard,
  Pause,
  Play,
  CheckCircle2,
  RotateCcw,
} from "lucide-react";
import api from "../services/api";
import MultiSelectFilter from "../components/MultiSelectFilter";

const today = () => {
  const date = new Date();
  const offset = date.getTimezoneOffset();
  return new Date(date.getTime() - offset * 60000)
    .toISOString()
    .slice(0, 10);
};

const initialForm = {
  name: "",
  account_id: "",
  amount: "",
  category: "",
  description: "",
  frequency: "monthly",
  next_payment_date: today(),
  status: "active",
};

const formatCurrency = (amount) =>
  new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 2,
  }).format(Number(amount || 0));

const formatDate = (value) =>
  new Date(`${value}T00:00:00`).toLocaleDateString("en-IN", {
    day: "numeric",
    month: "short",
    year: "numeric",
  });

const frequencyLabel = {
  weekly: "Weekly",
  monthly: "Monthly",
  yearly: "Yearly",
};

const getErrorMessage = (err, fallback) => {
  const detail = err.response?.data?.detail;

  if (Array.isArray(detail)) {
    return detail
      .map((item) => {
        const field = item.loc?.slice(1).join(".");
        return `${field ? `${field}: ` : ""}${item.msg}`;
      })
      .join(" | ");
  }

  if (typeof detail === "string") return detail;

  return fallback;
};

export default function RecurringPayments() {
  const [payments, setPayments] = useState([]);
  const [accounts, setAccounts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [showModal, setShowModal] = useState(false);
  const [editingPayment, setEditingPayment] = useState(null);
  const [form, setForm] = useState(initialForm);
  const [saving, setSaving] = useState(false);
  const [payingId, setPayingId] = useState(null);
  const [filters, setFilters] = useState({
    status: { mode: "is", values: [] },
    category: { mode: "is", values: [] },
    frequency: { mode: "is", values: [] },
    account: { mode: "is", values: [] },
  });
  const [confirmation, setConfirmation] = useState(null);
  const [confirmationError, setConfirmationError] = useState("");
  const [confirming, setConfirming] = useState(false);
  const [expandedHistoryId, setExpandedHistoryId] = useState(null);
  const [historyByPayment, setHistoryByPayment] = useState({});
  const [historyLoadingId, setHistoryLoadingId] = useState(null);
  const [reversingRecordId, setReversingRecordId] = useState(null);

  const fetchData = useCallback(async () => {
    const [paymentResponse, accountResponse] = await Promise.all([
      api.get("/recurring-payments/"),
      api.get("/accounts/"),
    ]);

    return {
      payments: paymentResponse.data,
      accounts: accountResponse.data,
    };
  }, []);

  useEffect(() => {
    let active = true;

    fetchData()
      .then((data) => {
        if (!active) return;
        setError("");
        setPayments(data.payments);
        setAccounts(data.accounts);
      })
      .catch((err) => {
        if (!active) return;
        setError(getErrorMessage(err, "Could not load recurring payments."));
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [fetchData]);

  const refreshData = async () => {
    setError("");
    try {
      const data = await fetchData();
      setPayments(data.payments);
      setAccounts(data.accounts);
    } catch (err) {
      setError(getErrorMessage(err, "Could not load recurring payments."));
    } finally {
      setLoading(false);
    }
  };

  const accountName = (id) =>
    accounts.find((account) => account.id === id)?.name || "Unknown account";

  const activePayments = payments.filter(
    (payment) => payment.status === "active"
  );

  const monthlyEquivalent = activePayments.reduce((total, payment) => {
    const amount = Number(payment.amount || 0);

    if (payment.frequency === "weekly") return total + amount * 52 / 12;
    if (payment.frequency === "yearly") return total + amount / 12;
    return total + amount;
  }, 0);

  const matchesFilter = (item, filter) => {
    if (!filter.values.length) return true;
    const matches = filter.values.some((value) => String(value) === String(item));
    return filter.mode === "is_not" ? !matches : matches;
  };

  const visiblePayments = payments
    .filter((payment) =>
      matchesFilter(payment.status, filters.status) &&
      matchesFilter(payment.category, filters.category) &&
      matchesFilter(payment.frequency, filters.frequency) &&
      matchesFilter(payment.account_id, filters.account)
    )
    .sort((a, b) => {
      const order = { active: 0, paused: 1, cancelled: 2 };
      return order[a.status] - order[b.status];
    });

  const openCreateModal = () => {
    setEditingPayment(null);
    setForm({
      ...initialForm,
      account_id: accounts[0]?.id ? String(accounts[0].id) : "",
    });
    setError("");
    setShowModal(true);
  };

  const openEditModal = (payment) => {
    setEditingPayment(payment);
    setForm({
      name: payment.name,
      account_id: String(payment.account_id),
      amount: String(payment.amount),
      category: payment.category,
      description: payment.description || "",
      frequency: payment.frequency,
      next_payment_date: payment.next_payment_date,
      status: payment.status,
    });
    setError("");
    setShowModal(true);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSaving(true);
    setError("");

    const payload = {
      ...form,
      account_id: Number(form.account_id),
      amount: form.amount,
      category: form.category.trim(),
    };

    try {
      if (editingPayment) {
        await api.put(
          `/recurring-payments/${editingPayment.id}`,
          payload
        );
      } else {
        await api.post("/recurring-payments/", payload);
      }

      setShowModal(false);
      setEditingPayment(null);
      setForm(initialForm);
      await refreshData();
    } catch (err) {
      setError(getErrorMessage(err, "Could not save recurring payment."));
    } finally {
      setSaving(false);
    }
  };

  const handleStatusChange = async (payment, status) => {
    try {
        setError("");

        await api.put(`/recurring-payments/${payment.id}`, {
        name: payment.name,
        account_id: payment.account_id,
        amount: String(payment.amount),
        category: payment.category,
        description: payment.description || "",
        frequency: payment.frequency,
        next_payment_date: payment.next_payment_date,
        status: status,
        });

        await refreshData();
    } catch (err) {
        setError(
        getErrorMessage(err, "Could not update payment status.")
        );
    }
    };

  const handleDelete = (payment) => {
    setConfirmationError("");
    setConfirmation({
      title: "Cancel recurring payment?",
      message: `Cancel "${payment.name}"? Its payment history and linked expense transactions will be preserved.`,
      confirmLabel: "Cancel payment",
      danger: true,
      action: async () => {
        await api.delete(`/recurring-payments/${payment.id}`);
        await refreshData();
      },
    });
  };

  const toggleHistory = async (payment) => {
    if (expandedHistoryId === payment.id) {
      setExpandedHistoryId(null);
      return;
    }

    setExpandedHistoryId(payment.id);
    if (historyByPayment[payment.id]) return;

    setHistoryLoadingId(payment.id);
    try {
      const response = await api.get(`/recurring-payments/${payment.id}/history`);
      setHistoryByPayment((current) => ({
        ...current,
        [payment.id]: response.data,
      }));
    } catch (err) {
      setError(getErrorMessage(err, "Could not load payment history."));
      setExpandedHistoryId(null);
    } finally {
      setHistoryLoadingId(null);
    }
  };

  const handleUndoPayment = (payment, record) => {
    setConfirmationError("");
    setConfirmation({
      title: "Undo recorded payment?",
      message: `Undo the ${formatCurrency(record.amount)} payment for ${payment.name} dated ${formatDate(record.billing_date)}? The linked expense transaction will be removed, the account balance restored, and the billing cycle made eligible to record again where it is still the latest cycle.`,
      confirmLabel: "Undo payment",
      danger: true,
      action: async () => {
        setReversingRecordId(record.id);
        try {
          const response = await api.post(
            `/recurring-payments/${payment.id}/history/${record.id}/reverse`
          );
          setHistoryByPayment((current) => ({
            ...current,
            [payment.id]: (current[payment.id] || []).map((item) =>
              item.id === record.id ? response.data : item
            ),
          }));
          await refreshData();
        } finally {
          setReversingRecordId(null);
        }
      },
    });
  };

  const handlePay = (payment) => {
    setConfirmationError("");
    setConfirmation({
      title: "Record this payment?",
      message: `Record the ${formatCurrency(payment.amount)} payment for "${payment.name}"? This will create an expense transaction and update the linked account balance.`,
      confirmLabel: "Record payment",
      danger: false,
      action: async () => {
        setPayingId(payment.id);
        try {
          await api.post(`/recurring-payments/${payment.id}/pay`, {
            expected_payment_date: payment.next_payment_date,
            paid_date: today(),
          });
          setHistoryByPayment((current) => ({
            ...current,
            [payment.id]: undefined,
          }));
          await refreshData();
        } finally {
          setPayingId(null);
        }
      },
    });
  };

  const executeConfirmation = async () => {
    if (!confirmation || confirming) return;

    setConfirming(true);
    setConfirmationError("");
    try {
      await confirmation.action();
      setConfirmation(null);
    } catch (err) {
      setConfirmationError(
        getErrorMessage(err, "The action could not be completed.")
      );
    } finally {
      setConfirming(false);
    }
  };

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="text-sm font-medium text-violet-500">
            Stay ahead of your bills
          </p>
          <h1 className="mt-1 text-3xl font-bold text-slate-800">
            Recurring payments
          </h1>
          <p className="mt-2 text-slate-500">
            Keep subscriptions and regular expenses organised.
          </p>
        </div>

        <button
          onClick={openCreateModal}
          disabled={accounts.length === 0}
          className="flex items-center gap-2 rounded-xl bg-violet-600 px-5 py-3 font-semibold text-white shadow-sm hover:bg-violet-700 disabled:cursor-not-allowed disabled:opacity-50"
        >
          <Plus size={18} />
          Add payment
        </button>
      </div>

      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}

      {accounts.length === 0 && !loading && (
        <div className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
          Create an account first. Every recurring payment must be linked to an account.
        </div>
      )}

      <div className="grid gap-4 sm:grid-cols-2">
        <div className="rounded-2xl border border-violet-100 bg-white p-5">
          <CalendarClock className="text-violet-500" size={22} />
          <p className="mt-4 text-sm text-slate-500">
            Active recurring payments
          </p>
          <p className="mt-1 text-2xl font-bold text-slate-800">
            {activePayments.length}
          </p>
        </div>

        <div className="rounded-2xl border border-violet-100 bg-white p-5">
          <CreditCard className="text-emerald-500" size={22} />
          <p className="mt-4 text-sm text-slate-500">
            Estimated monthly commitments
          </p>
          <p className="mt-1 text-2xl font-bold text-slate-800">
            {formatCurrency(monthlyEquivalent)}
          </p>
          <p className="mt-1 text-xs text-slate-400">
            Weekly and yearly payments converted to monthly estimates.
          </p>
        </div>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold text-slate-800">
            Your payments
          </h2>
          <p className="mt-1 text-sm text-slate-500">
            Manage your upcoming financial commitments.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <MultiSelectFilter label="Status" options={["active", "paused", "cancelled"]} value={filters.status} onChange={(v) => setFilters((f) => ({ ...f, status: v }))} />
          <MultiSelectFilter label="Category" options={[...new Set(payments.map((p) => p.category).filter(Boolean))].sort()} value={filters.category} onChange={(v) => setFilters((f) => ({ ...f, category: v }))} />
          <MultiSelectFilter label="Frequency" options={["weekly", "monthly", "yearly"]} value={filters.frequency} onChange={(v) => setFilters((f) => ({ ...f, frequency: v }))} />
          <MultiSelectFilter label="Account" options={accounts.map((a) => a.id)} getLabel={(id) => accountName(id)} value={filters.account} onChange={(v) => setFilters((f) => ({ ...f, account: v }))} />

          <button
            onClick={() => {
              setError("");
              void refreshData();
            }}
            className="rounded-lg p-2 text-slate-500 hover:bg-violet-50 hover:text-violet-700"
            title="Refresh"
          >
            <RefreshCw size={17} />
          </button>
        </div>
      </div>

      {loading ? (
        <div className="rounded-2xl border border-violet-100 bg-white p-10 text-center text-slate-500">
          Loading recurring payments...
        </div>
      ) : visiblePayments.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-violet-200 bg-white p-12 text-center">
          <CalendarClock
            className="mx-auto text-violet-400"
            size={36}
          />
          <h3 className="mt-4 font-semibold text-slate-800">
            No payments found
          </h3>
          <p className="mt-2 text-sm text-slate-500">
            Add a recurring payment to start tracking your commitments.
          </p>
        </div>
      ) : (
        <div className="space-y-4">
          {visiblePayments.map((payment) => {
            const isDue = payment.next_payment_date <= today();
            const isActive = payment.status === "active";

            return (
              <div
                key={payment.id}
                className="rounded-2xl border border-violet-100 bg-white p-5 shadow-sm"
              >
                <div className="flex flex-wrap items-start justify-between gap-4">
                  <div className="flex items-start gap-4">
                    <div className="rounded-xl bg-violet-50 p-3 text-violet-600">
                      <CreditCard size={22} />
                    </div>

                    <div>
                      <h3 className="font-semibold text-slate-800">
                        {payment.name}
                      </h3>
                      <p className="mt-1 text-sm capitalize text-slate-500">
                        {payment.category} ·{" "}
                        {frequencyLabel[payment.frequency] || payment.frequency}
                      </p>
                      <p className="mt-1 text-xs text-slate-400">
                        {accountName(payment.account_id)}
                      </p>
                    </div>
                  </div>

                  <div className="text-right">
                    <p className="text-xl font-bold text-slate-800">
                      {formatCurrency(payment.amount)}
                    </p>
                    <span
                      className={`mt-1 inline-block rounded-full px-3 py-1 text-xs font-medium ${
                        payment.status === "active"
                          ? "bg-emerald-50 text-emerald-700"
                          : payment.status === "paused"
                          ? "bg-amber-50 text-amber-700"
                          : "bg-slate-100 text-slate-500"
                      }`}
                    >
                      {payment.status}
                    </span>
                  </div>
                </div>

                {payment.description && (
                  <p className="mt-4 text-sm text-slate-500">
                    {payment.description}
                  </p>
                )}

                <div className="mt-5 flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-4">
                  <div>
                    <p className="text-xs text-slate-400">
                      Next payment
                    </p>
                    <p className={`mt-1 text-sm font-semibold ${
                      isDue && isActive
                        ? "text-amber-600"
                        : "text-slate-700"
                    }`}>
                      {formatDate(payment.next_payment_date)}
                      {isDue && isActive ? " · Due" : ""}
                    </p>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    {isActive && (
                      <button
                        onClick={() => handlePay(payment)}
                        disabled={!isDue || payingId === payment.id}
                        className="flex items-center gap-2 rounded-lg bg-violet-600 px-3 py-2 text-sm font-medium text-white hover:bg-violet-700 disabled:cursor-not-allowed disabled:opacity-40"
                        title={!isDue ? "This payment is not due yet" : "Record payment"}
                      >
                        <CheckCircle2 size={15} />
                        {payingId === payment.id ? "Recording..." : "Record payment"}
                      </button>
                    )}

                    {payment.status === "active" ? (
                      <button
                        onClick={() => handleStatusChange(payment, "paused")}
                        className="flex items-center gap-1 rounded-lg border border-slate-200 px-3 py-2 text-sm text-slate-600 hover:bg-slate-50"
                      >
                        <Pause size={14} />
                        Pause
                      </button>
                    ) : payment.status === "paused" ? (
                      <button
                        onClick={() => handleStatusChange(payment, "active")}
                        className="flex items-center gap-1 rounded-lg border border-emerald-200 px-3 py-2 text-sm text-emerald-700 hover:bg-emerald-50"
                      >
                        <Play size={14} />
                        Resume
                      </button>
                    ) : null}

                    {payment.status !== "cancelled" && (
                      <>
                        <button
                          onClick={() => openEditModal(payment)}
                          title="Edit payment"
                          className="rounded-lg p-2 text-slate-400 hover:bg-violet-50 hover:text-violet-700"
                        >
                          <Pencil size={16} />
                        </button>

                        <button
                          onClick={() => handleDelete(payment)}
                          title="Cancel recurring payment"
                          className="rounded-lg p-2 text-slate-400 hover:bg-red-50 hover:text-red-600"
                        >
                          <Trash2 size={16} />
                        </button>
                      </>
                    )}
                    <button
                      onClick={() => toggleHistory(payment)}
                      className="rounded-lg border border-slate-200 px-3 py-2 text-sm text-slate-600 hover:bg-slate-50"
                    >
                      {expandedHistoryId === payment.id ? "Hide history" : "History"}
                    </button>
                  </div>
                </div>

                {expandedHistoryId === payment.id && (
                  <div className="mt-4 border-t border-slate-100 pt-4">
                    <h4 className="mb-3 text-sm font-semibold text-slate-700">
                      Payment history
                    </h4>
                    {historyLoadingId === payment.id ? (
                      <p className="text-sm text-slate-500">Loading history...</p>
                    ) : (historyByPayment[payment.id] || []).length === 0 ? (
                      <p className="text-sm text-slate-500">No payments have been recorded yet.</p>
                    ) : (
                      <div className="space-y-2">
                        {(historyByPayment[payment.id] || []).map((record) => (
                          <div
                            key={record.id}
                            className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-slate-50 px-3 py-3"
                          >
                            <div>
                              <p className="text-sm font-medium text-slate-700">
                                {formatDate(record.billing_date)} · {formatCurrency(record.amount)}
                              </p>
                              <p className="mt-1 text-xs text-slate-500">
                                Paid {formatDate(record.paid_date)}
                                {record.reversed_at
                                  ? ` · Reversed ${new Date(record.reversed_at).toLocaleDateString("en-IN")}`
                                  : ""}
                              </p>
                            </div>
                            <div className="flex items-center gap-2">
                              <span className={`rounded-full px-2.5 py-1 text-xs font-medium ${
                                record.status === "recorded"
                                  ? "bg-emerald-50 text-emerald-700"
                                  : "bg-slate-200 text-slate-600"
                              }`}>
                                {record.status}
                              </span>
                              {record.status === "recorded" && (
                                <button
                                  onClick={() => handleUndoPayment(payment, record)}
                                  disabled={reversingRecordId === record.id}
                                  className="flex items-center gap-1 rounded-lg border border-red-200 px-2.5 py-1.5 text-xs font-medium text-red-600 hover:bg-red-50 disabled:opacity-50"
                                  title="Undo this recorded payment"
                                >
                                  <RotateCcw size={13} />
                                  {reversingRecordId === record.id ? "Undoing..." : "Undo"}
                                </button>
                              )}
                            </div>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}

      {showModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center overflow-y-auto bg-slate-900/40 p-4">
          <div className="my-6 w-full max-w-lg rounded-2xl bg-white p-6 shadow-xl">
            <div className="mb-6 flex items-center justify-between">
              <div>
                <h2 className="text-xl font-bold text-slate-800">
                  {editingPayment ? "Edit payment" : "Add recurring payment"}
                </h2>
                <p className="mt-1 text-sm text-slate-500">
                  Set up a subscription or regular expense.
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
                  Payment name
                </label>
                <input
                  required
                  value={form.name}
                  onChange={(e) =>
                    setForm({ ...form, name: e.target.value })
                  }
                  placeholder="e.g. Netflix, Internet bill, Rent"
                  className="w-full rounded-xl border border-slate-200 px-4 py-3 outline-none focus:border-violet-400"
                />
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block text-sm font-medium text-slate-700">
                    Amount (₹)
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
                    placeholder="999"
                    className="w-full rounded-xl border border-slate-200 px-4 py-3 outline-none focus:border-violet-400"
                  />
                </div>

                <div>
                  <label className="mb-1 block text-sm font-medium text-slate-700">
                    Category
                  </label>
                  <input
                    required
                    value={form.category}
                    onChange={(e) =>
                      setForm({ ...form, category: e.target.value })
                    }
                    placeholder="Entertainment"
                    className="w-full rounded-xl border border-slate-200 px-4 py-3 outline-none focus:border-violet-400"
                  />
                </div>
              </div>

              <div>
                <label className="mb-1 block text-sm font-medium text-slate-700">
                  Linked account
                </label>
                <select
                  required
                  value={form.account_id}
                  onChange={(e) =>
                    setForm({ ...form, account_id: e.target.value })
                  }
                  className="w-full rounded-xl border border-slate-200 bg-white px-4 py-3 outline-none focus:border-violet-400"
                >
                  <option value="">Select an account</option>
                  {accounts.map((account) => (
                    <option key={account.id} value={account.id}>
                      {account.name}
                    </option>
                  ))}
                </select>
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block text-sm font-medium text-slate-700">
                    Billing frequency
                  </label>
                  <select
                    value={form.frequency}
                    onChange={(e) =>
                      setForm({ ...form, frequency: e.target.value })
                    }
                    className="w-full rounded-xl border border-slate-200 bg-white px-4 py-3 outline-none focus:border-violet-400"
                  >
                    <option value="weekly">Weekly</option>
                    <option value="monthly">Monthly</option>
                    <option value="yearly">Yearly</option>
                  </select>
                </div>

                <div>
                  <label className="mb-1 block text-sm font-medium text-slate-700">
                    Next payment date
                  </label>
                  <input
                    required
                    type="date"
                    value={form.next_payment_date}
                    onChange={(e) =>
                      setForm({
                        ...form,
                        next_payment_date: e.target.value,
                      })
                    }
                    className="w-full rounded-xl border border-slate-200 px-4 py-3 outline-none focus:border-violet-400"
                  />
                </div>
              </div>

              <div>
                <label className="mb-1 block text-sm font-medium text-slate-700">
                  Description (optional)
                </label>
                <textarea
                  rows={2}
                  value={form.description}
                  onChange={(e) =>
                    setForm({ ...form, description: e.target.value })
                  }
                  placeholder="Add any useful details..."
                  className="w-full resize-none rounded-xl border border-slate-200 px-4 py-3 outline-none focus:border-violet-400"
                />
              </div>

              {editingPayment && (
                <div>
                  <label className="mb-1 block text-sm font-medium text-slate-700">
                    Status
                  </label>
                  <select
                    value={form.status}
                    onChange={(e) =>
                      setForm({ ...form, status: e.target.value })
                    }
                    className="w-full rounded-xl border border-slate-200 bg-white px-4 py-3 outline-none focus:border-violet-400"
                  >
                    <option value="active">Active</option>
                    <option value="paused">Paused</option>
                    <option value="cancelled">Cancelled</option>
                  </select>
                </div>
              )}

              <button
                type="submit"
                disabled={saving}
                className="w-full rounded-xl bg-violet-600 py-3 font-semibold text-white hover:bg-violet-700 disabled:opacity-60"
              >
                {saving
                  ? "Saving..."
                  : editingPayment
                  ? "Save changes"
                  : "Create payment"}
              </button>
            </form>
          </div>
        </div>
      )}

      {confirmation && (
        <div
          className="fixed inset-0 z-[60] flex items-center justify-center bg-slate-900/45 p-4 backdrop-blur-sm"
          onClick={() => {
            if (!confirming) {
              setConfirmation(null);
              setConfirmationError("");
            }
          }}
        >
          <div
            role="dialog"
            aria-modal="true"
            aria-labelledby="recurring-confirm-title"
            className="w-full max-w-md rounded-2xl bg-white p-6 shadow-2xl"
            onClick={(event) => event.stopPropagation()}
          >
            <div className="mb-4 flex items-start gap-3">
              <div className={`rounded-xl p-3 ${
                confirmation.danger
                  ? "bg-red-50 text-red-600"
                  : "bg-violet-50 text-violet-600"
              }`}>
                {confirmation.danger ? <Trash2 size={22} /> : <CheckCircle2 size={22} />}
              </div>
              <div>
                <h2 id="recurring-confirm-title" className="text-lg font-bold text-slate-800">
                  {confirmation.title}
                </h2>
                <p className="mt-1 text-sm leading-relaxed text-slate-500">
                  {confirmation.message}
                </p>
              </div>
            </div>

            {confirmationError && (
              <div className="mb-4 rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
                {confirmationError}
              </div>
            )}

            <div className="mt-6 flex justify-end gap-3">
              <button
                type="button"
                disabled={confirming}
                onClick={() => {
                  setConfirmation(null);
                  setConfirmationError("");
                }}
                className="rounded-xl border border-slate-200 px-4 py-2.5 text-sm font-semibold text-slate-600 hover:bg-slate-50 disabled:opacity-50"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={confirming}
                onClick={executeConfirmation}
                className={`rounded-xl px-4 py-2.5 text-sm font-semibold text-white disabled:opacity-60 ${
                  confirmation.danger
                    ? "bg-red-600 hover:bg-red-700"
                    : "bg-violet-600 hover:bg-violet-700"
                }`}
              >
                {confirming ? "Please wait..." : confirmation.confirmLabel}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
