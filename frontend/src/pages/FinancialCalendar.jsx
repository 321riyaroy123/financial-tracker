import { useCallback, useEffect, useMemo, useState } from "react";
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
  const [today] = useState(() => new Date());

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

  const fetchData = useCallback(async () => {
    const [paymentResponse, dashboardResponse, transactionsResponse] = await Promise.all([
      api.get("/recurring-payments/"),
      api.get("/dashboard/overview"),
      api.get("/transactions/")
    ]);

    return {
      payments: paymentResponse.data,
      dashboard: dashboardResponse.data,
      transactions: transactionsResponse.data,
    };
  }, []);

  useEffect(() => {
    let active = true;

    fetchData()
      .then((data) => {
        if (!active) return;
        setError("");
        setPayments(data.payments);
        setDashboard(data.dashboard);
        setTransactions(data.transactions);
      })
      .catch((err) => {
        if (!active) return;
        const detail = err.response?.data?.detail;
        setError(
          typeof detail === "string"
            ? detail
            : "Could not load your financial calendar."
        );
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
      setDashboard(data.dashboard);
      setTransactions(data.transactions);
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
    <div className="clover-page clover-calendar space-y-8">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="text-sm font-medium text-primary">
            Plan ahead
          </p>
          <h1 className="mt-1 text-3xl font-bold text-foreground">
            Financial calendar
          </h1>
          <p className="mt-2 text-muted-foreground">
            See when your recurring financial commitments are due.
          </p>
        </div>

        <button
          onClick={() => {
            setError("");
            void refreshData();
          }}
          className="flex items-center gap-2 rounded-xl border border-primary/25 bg-card px-4 py-3 text-sm font-medium text-foreground hover:bg-primary/10"
        >
          <RefreshCw size={16} />
          Refresh
        </button>
      </div>

      {error && (
        <div className="rounded-xl border border-destructive/30 bg-destructive/10 px-4 py-3 text-sm text-destructive">
          {error}
        </div>
      )}

      <div className="grid gap-4 sm:grid-cols-2">
        <div className="rounded-2xl border border-primary/25 bg-card p-5">
          <CalendarClock className="text-primary" size={22} />
          <p className="mt-4 text-sm text-muted-foreground">
            Scheduled payments this month
          </p>
          <p className="mt-1 text-2xl font-bold text-foreground">
            {monthPayments.length}
          </p>
        </div>

        <div className="rounded-2xl border border-primary/25 bg-card p-5">
          <Wallet className="text-sage" size={22} />
          <p className="mt-4 text-sm text-muted-foreground">
            Listed monthly commitments
          </p>
          <p className="mt-1 text-2xl font-bold text-foreground">
            {formatCurrency(monthlyCommitments)}
          </p>
          <p className="mt-1 text-xs text-muted-foreground">
            Based on each payment's next scheduled occurrence.
          </p>
        </div>
      </div>

      <div className="grid gap-6 xl:grid-cols-[1.5fr_1fr]">
        <div className="rounded-2xl border border-primary/25 bg-card p-5">
          <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2">
              <CalendarDays className="text-primary" size={21} />
              <h2 className="text-lg font-semibold text-foreground">
                {displayDate.toLocaleDateString("en-IN", {
                  month: "long",
                  year: "numeric",
                })}
              </h2>
            </div>

            <div className="flex items-center gap-2">
              <button
                onClick={goToToday}
                className="rounded-lg px-3 py-2 text-sm text-primary hover:bg-primary/10"
              >
                Today
              </button>
              <button
                onClick={() => changeMonth(-1)}
                className="rounded-lg p-2 text-muted-foreground hover:bg-primary/10"
              >
                <ChevronLeft size={19} />
              </button>
              <button
                onClick={() => changeMonth(1)}
                className="rounded-lg p-2 text-muted-foreground hover:bg-primary/10"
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
                  className="py-2 text-xs font-semibold text-muted-foreground"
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
                      ? "bg-primary font-semibold text-primary-foreground"
                      : isToday(day)
                      ? "bg-primary/10 font-semibold text-primary"
                      : "text-foreground hover:bg-primary/10"
                  }`}
                >
                  {day}
                  <div className="mt-1 flex gap-1">
                    {hasPayments && (
                        <span className={`h-1.5 w-1.5 rounded-full ${
                        selected ? "bg-card" : "bg-primary"
                        }`} />
                    )}

                    {hasTransactions && (
                        <span className={`h-1.5 w-1.5 rounded-full ${
                        selected ? "bg-card" : "bg-sage"
                        }`} />
                    )}
                    </div>
                </button>
              );
            })}
          </div>

          <div className="mt-5 flex flex-wrap gap-5 text-xs text-muted-foreground">
            <div className="flex items-center gap-2">
                <span className="h-2 w-2 rounded-full bg-primary" />
                Recurring payments
            </div>

            <div className="flex items-center gap-2">
                <span className="h-2 w-2 rounded-full bg-sage" />
                Transactions
            </div>
           </div>
        </div>

        <div className="rounded-2xl border border-primary/25 bg-card p-5">
          <h2 className="text-lg font-semibold text-foreground">
            {selectedDateLabel}
          </h2>
          <p className="mt-1 text-sm text-muted-foreground">
            Scheduled financial commitments
          </p>

          <div className="mt-5 space-y-3">
            {selectedPayments.length === 0 ? (
              <div className="rounded-xl bg-muted p-6 text-center">
                <CalendarDays
                  className="mx-auto text-muted-foreground"
                  size={28}
                />
                <p className="mt-3 text-sm text-muted-foreground">
                  Nothing scheduled for this day.
                </p>
              </div>
            ) : (
              selectedPayments.map((payment) => (
                <div
                  key={payment.id}
                  className="rounded-xl border border-primary/25 p-4"
                >
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <p className="font-semibold text-foreground">
                        {payment.name}
                      </p>
                      <p className="mt-1 text-xs capitalize text-muted-foreground">
                        {payment.category} · {payment.frequency}
                      </p>
                    </div>
                    <p className="font-semibold text-foreground">
                      {formatCurrency(payment.amount)}
                    </p>
                  </div>
                </div>
              ))
            )}
          </div>
          <div className="mt-6 border-t border-border pt-5">
            <h3 className="font-semibold text-foreground">
                Transactions
            </h3>

            {selectedTransactions.length === 0 ? (
                <p className="mt-3 text-sm text-muted-foreground">
                No transactions recorded on this day.
                </p>
            ) : (
                <div className="mt-3 space-y-3">
                {selectedTransactions.map((transaction) => (
                    <div
                    key={transaction.id}
                    className="flex items-center justify-between gap-3 rounded-xl bg-muted p-3"
                    >
                    <div>
                        <p className="font-medium text-foreground">
                        {transaction.description || transaction.category}
                        </p>

                        <p className="mt-1 text-xs capitalize text-muted-foreground">
                        {transaction.category} · {transaction.transaction_type}
                        </p>
                    </div>

                    <p className={`whitespace-nowrap font-semibold ${
                        transaction.transaction_type === "income"
                        ? "text-sage"
                        : "text-destructive"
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

      <div className="rounded-2xl border border-primary/25 bg-card p-5">
        <h2 className="text-lg font-semibold text-foreground">
          Upcoming payments
        </h2>
        <p className="mt-1 text-sm text-muted-foreground">
          Your next scheduled recurring payments.
        </p>

        {loading ? (
          <p className="py-8 text-center text-sm text-muted-foreground">
            Loading payments...
          </p>
        ) : activePayments.length === 0 ? (
          <p className="py-8 text-center text-sm text-muted-foreground">
            No active recurring payments yet.
          </p>
        ) : (
          <div className="mt-4 divide-y divide-border">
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
                    <p className="font-medium text-foreground">
                      {payment.name}
                    </p>
                    <p className="mt-1 text-xs text-muted-foreground">
                      {formatDate(payment.next_payment_date)} ·{" "}
                      {payment.frequency}
                    </p>
                  </div>
                  <p className="font-semibold text-foreground">
                    {formatCurrency(payment.amount)}
                  </p>
                </div>
              ))}
          </div>
        )}
      </div>

      {dashboard && (
        <div className="rounded-2xl border border-primary/25 bg-primary/10 p-5">
          <p className="text-sm font-medium text-primary">
            Current projected balance
          </p>
          <p className="mt-2 text-2xl font-bold text-foreground">
            {formatCurrency(dashboard.projected_balance)}
          </p>
          <p className="mt-1 text-xs text-muted-foreground">
            Based on the dashboard's existing upcoming-commitment calculation,
            not a guaranteed future balance.
          </p>
        </div>
      )}
    </div>
  );
}
