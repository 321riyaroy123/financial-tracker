import { useEffect, useMemo, useState } from "react";
import {
  ChevronLeft,
  ChevronRight,
  CalendarDays,
  CalendarClock,
  Wallet,
  RefreshCw,
} from "lucide-react";
import api from "../services/api";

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

const dateKey = (year, month, day) =>
  `${year}-${String(month + 1).padStart(2, "0")}-${String(day).padStart(2, "0")}`;

export default function FinancialCalendar() {
  const today = new Date();

  const [displayDate, setDisplayDate] = useState(
    new Date(today.getFullYear(), today.getMonth(), 1)
  );
  const [payments, setPayments] = useState([]);
  const [dashboard, setDashboard] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [selectedDate, setSelectedDate] = useState(
    dateKey(today.getFullYear(), today.getMonth(), today.getDate())
  );
  const [transactions, setTransactions] = useState([]);

  const year = displayDate.getFullYear();
  const month = displayDate.getMonth();

  const fetchData = async () => {
    try {
      setError("");

      const [paymentResponse, dashboardResponse, transactionsResponse] = await Promise.all([
        api.get("/recurring-payments/"),
        api.get("/dashboard/overview"),
        api.get("/transactions/")
      ]);

      setPayments(paymentResponse.data);
      setDashboard(dashboardResponse.data);
      setTransactions(transactionsResponse.data);
    } catch (err) {
      const detail = err.response?.data?.detail;
      setError(
        typeof detail === "string"
          ? detail
          : "Could not load your financial calendar."
      );
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    setLoading(true);
    fetchData();
  }, []);

  const activePayments = useMemo(
    () => payments.filter((payment) => payment.status === "active"),
    [payments]
  );

  const monthPayments = useMemo(
    () =>
        activePayments.filter((payment) => {
        const paymentDate = new Date(
            `${payment.next_payment_date}T00:00:00`
        );

        return (
            paymentDate.getFullYear() === year &&
            paymentDate.getMonth() === month
        );
        }),
    [activePayments, year, month]
  );

  const monthTransactions = useMemo(
    () =>
        transactions.filter((transaction) => {
        const transactionDate = transaction.transaction_date;

        return (
            transactionDate.startsWith(
            `${year}-${String(month + 1).padStart(2, "0")}`
            )
        );
        }),
    [transactions, year, month]
    );

    const transactionsByDate = useMemo(() => {
    const grouped = {};

    monthTransactions.forEach((transaction) => {
        const key = transaction.transaction_date;

        if (!grouped[key]) grouped[key] = [];
        grouped[key].push(transaction);
    });

    return grouped;
    }, [monthTransactions]);

    const selectedTransactions = transactionsByDate[selectedDate] || [];

  const paymentsByDate = useMemo(() => {
    const grouped = {};

    monthPayments.forEach((payment) => {
      const key = payment.next_payment_date;
      if (!grouped[key]) grouped[key] = [];
      grouped[key].push(payment);
    });

    return grouped;
  }, [monthPayments]);

  const selectedPayments = paymentsByDate[selectedDate] || [];

  const monthlyCommitments = monthPayments.reduce(
    (sum, payment) => sum + Number(payment.amount || 0),
    0
  );

  const firstDay = new Date(year, month, 1).getDay();
  const daysInMonth = new Date(year, month + 1, 0).getDate();

  const calendarCells = [
    ...Array(firstDay).fill(null),
    ...Array.from({ length: daysInMonth }, (_, i) => i + 1),
  ];

  const changeMonth = (offset) => {
    const next = new Date(year, month + offset, 1);
    setDisplayDate(next);
    setSelectedDate(dateKey(next.getFullYear(), next.getMonth(), 1));
  };

  const goToToday = () => {
    setDisplayDate(new Date(today.getFullYear(), today.getMonth(), 1));
    setSelectedDate(
      dateKey(today.getFullYear(), today.getMonth(), today.getDate())
    );
  };

  const isToday = (day) =>
    year === today.getFullYear() &&
    month === today.getMonth() &&
    day === today.getDate();

  const selectedDateLabel = new Date(
    `${selectedDate}T00:00:00`
  ).toLocaleDateString("en-IN", {
    weekday: "long",
    day: "numeric",
    month: "long",
  });

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="text-sm font-medium text-violet-500">
            Plan ahead
          </p>
          <h1 className="mt-1 text-3xl font-bold text-slate-800">
            Financial calendar
          </h1>
          <p className="mt-2 text-slate-500">
            See when your recurring financial commitments are due.
          </p>
        </div>

        <button
          onClick={fetchData}
          className="flex items-center gap-2 rounded-xl border border-violet-100 bg-white px-4 py-3 text-sm font-medium text-slate-600 hover:bg-violet-50"
        >
          <RefreshCw size={16} />
          Refresh
        </button>
      </div>

      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}

      <div className="grid gap-4 sm:grid-cols-2">
        <div className="rounded-2xl border border-violet-100 bg-white p-5">
          <CalendarClock className="text-violet-500" size={22} />
          <p className="mt-4 text-sm text-slate-500">
            Scheduled payments this month
          </p>
          <p className="mt-1 text-2xl font-bold text-slate-800">
            {monthPayments.length}
          </p>
        </div>

        <div className="rounded-2xl border border-violet-100 bg-white p-5">
          <Wallet className="text-emerald-500" size={22} />
          <p className="mt-4 text-sm text-slate-500">
            Listed monthly commitments
          </p>
          <p className="mt-1 text-2xl font-bold text-slate-800">
            {formatCurrency(monthlyCommitments)}
          </p>
          <p className="mt-1 text-xs text-slate-400">
            Based on each payment's next scheduled occurrence.
          </p>
        </div>
      </div>

      <div className="grid gap-6 xl:grid-cols-[1.5fr_1fr]">
        <div className="rounded-2xl border border-violet-100 bg-white p-5">
          <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2">
              <CalendarDays className="text-violet-500" size={21} />
              <h2 className="text-lg font-semibold text-slate-800">
                {displayDate.toLocaleDateString("en-IN", {
                  month: "long",
                  year: "numeric",
                })}
              </h2>
            </div>

            <div className="flex items-center gap-2">
              <button
                onClick={goToToday}
                className="rounded-lg px-3 py-2 text-sm text-violet-600 hover:bg-violet-50"
              >
                Today
              </button>
              <button
                onClick={() => changeMonth(-1)}
                className="rounded-lg p-2 text-slate-500 hover:bg-violet-50"
              >
                <ChevronLeft size={19} />
              </button>
              <button
                onClick={() => changeMonth(1)}
                className="rounded-lg p-2 text-slate-500 hover:bg-violet-50"
              >
                <ChevronRight size={19} />
              </button>
            </div>
          </div>

          <div className="grid grid-cols-7 gap-1 text-center">
            {["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"].map(
              (day) => (
                <div
                  key={day}
                  className="py-2 text-xs font-semibold text-slate-400"
                >
                  {day}
                </div>
              )
            )}

            {calendarCells.map((day, index) => {
              if (!day) {
                return <div key={`empty-${index}`} />;
              }

              const key = dateKey(year, month, day);
              const hasPayments = !!paymentsByDate[key]?.length;
              const hasTransactions = !!transactionsByDate[key]?.length;
              const selected = selectedDate === key;

              return (
                <button
                  key={key}
                  onClick={() => setSelectedDate(key)}
                  className={`relative flex min-h-12 flex-col items-center justify-center rounded-xl text-sm transition ${
                    selected
                      ? "bg-violet-600 font-semibold text-white"
                      : isToday(day)
                      ? "bg-violet-50 font-semibold text-violet-700"
                      : "text-slate-700 hover:bg-violet-50"
                  }`}
                >
                  {day}
                  <div className="mt-1 flex gap-1">
                    {hasPayments && (
                        <span className={`h-1.5 w-1.5 rounded-full ${
                        selected ? "bg-white" : "bg-violet-500"
                        }`} />
                    )}

                    {hasTransactions && (
                        <span className={`h-1.5 w-1.5 rounded-full ${
                        selected ? "bg-white" : "bg-emerald-500"
                        }`} />
                    )}
                    </div>
                </button>
              );
            })}
          </div>

          <div className="mt-5 flex flex-wrap gap-5 text-xs text-slate-500">
            <div className="flex items-center gap-2">
                <span className="h-2 w-2 rounded-full bg-violet-500" />
                Recurring payments
            </div>

            <div className="flex items-center gap-2">
                <span className="h-2 w-2 rounded-full bg-emerald-500" />
                Transactions
            </div>
           </div>
        </div>

        <div className="rounded-2xl border border-violet-100 bg-white p-5">
          <h2 className="text-lg font-semibold text-slate-800">
            {selectedDateLabel}
          </h2>
          <p className="mt-1 text-sm text-slate-500">
            Scheduled financial commitments
          </p>

          <div className="mt-5 space-y-3">
            {selectedPayments.length === 0 ? (
              <div className="rounded-xl bg-slate-50 p-6 text-center">
                <CalendarDays
                  className="mx-auto text-slate-300"
                  size={28}
                />
                <p className="mt-3 text-sm text-slate-500">
                  Nothing scheduled for this day.
                </p>
              </div>
            ) : (
              selectedPayments.map((payment) => (
                <div
                  key={payment.id}
                  className="rounded-xl border border-violet-100 p-4"
                >
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <p className="font-semibold text-slate-800">
                        {payment.name}
                      </p>
                      <p className="mt-1 text-xs capitalize text-slate-500">
                        {payment.category} · {payment.frequency}
                      </p>
                    </div>
                    <p className="font-semibold text-slate-800">
                      {formatCurrency(payment.amount)}
                    </p>
                  </div>
                </div>
              ))
            )}
          </div>
          <div className="mt-6 border-t border-slate-100 pt-5">
            <h3 className="font-semibold text-slate-800">
                Transactions
            </h3>

            {selectedTransactions.length === 0 ? (
                <p className="mt-3 text-sm text-slate-400">
                No transactions recorded on this day.
                </p>
            ) : (
                <div className="mt-3 space-y-3">
                {selectedTransactions.map((transaction) => (
                    <div
                    key={transaction.id}
                    className="flex items-center justify-between gap-3 rounded-xl bg-slate-50 p-3"
                    >
                    <div>
                        <p className="font-medium text-slate-800">
                        {transaction.description || transaction.category}
                        </p>

                        <p className="mt-1 text-xs capitalize text-slate-500">
                        {transaction.category} · {transaction.transaction_type}
                        </p>
                    </div>

                    <p className={`whitespace-nowrap font-semibold ${
                        transaction.transaction_type === "income"
                        ? "text-emerald-600"
                        : "text-red-500"
                    }`}>
                        {transaction.transaction_type === "income" ? "+" : "-"}
                        {formatCurrency(transaction.amount)}
                    </p>
                    </div>
                ))}
                </div>
            )}
            </div>
        </div>
      </div>

      <div className="rounded-2xl border border-violet-100 bg-white p-5">
        <h2 className="text-lg font-semibold text-slate-800">
          Upcoming payments
        </h2>
        <p className="mt-1 text-sm text-slate-500">
          Your next scheduled recurring payments.
        </p>

        {loading ? (
          <p className="py-8 text-center text-sm text-slate-500">
            Loading payments...
          </p>
        ) : activePayments.length === 0 ? (
          <p className="py-8 text-center text-sm text-slate-500">
            No active recurring payments yet.
          </p>
        ) : (
          <div className="mt-4 divide-y divide-slate-100">
            {[...activePayments]
              .sort((a, b) =>
                a.next_payment_date.localeCompare(b.next_payment_date)
              )
              .slice(0, 10)
              .map((payment) => (
                <div
                  key={payment.id}
                  className="flex flex-wrap items-center justify-between gap-3 py-4"
                >
                  <div>
                    <p className="font-medium text-slate-800">
                      {payment.name}
                    </p>
                    <p className="mt-1 text-xs text-slate-500">
                      {formatDate(payment.next_payment_date)} ·{" "}
                      {payment.frequency}
                    </p>
                  </div>
                  <p className="font-semibold text-slate-800">
                    {formatCurrency(payment.amount)}
                  </p>
                </div>
              ))}
          </div>
        )}
      </div>

      {dashboard && (
        <div className="rounded-2xl border border-violet-100 bg-violet-50 p-5">
          <p className="text-sm font-medium text-violet-700">
            Current projected balance
          </p>
          <p className="mt-2 text-2xl font-bold text-slate-800">
            {formatCurrency(dashboard.projected_balance)}
          </p>
          <p className="mt-1 text-xs text-slate-500">
            Based on the dashboard's existing upcoming-commitment calculation,
            not a guaranteed future balance.
          </p>
        </div>
      )}
    </div>
  );
}