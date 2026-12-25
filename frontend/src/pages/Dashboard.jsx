
import { useCallback, useEffect, useState } from "react";
import {
  Wallet,
  TrendingUp,
  TrendingDown,
  CalendarClock,
  ArrowUpRight,
  ArrowDownRight,
  RefreshCw,
  Leaf,
} from "lucide-react";

import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
} from "recharts";

import api from "../services/api";
import GardenEmptyState from "../components/GardenEmptyState";

const money = (value, currency = "INR") =>
  new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency,
    maximumFractionDigits: 0,
  }).format(Number(value || 0));

const shortDate = (value) =>
  new Date(`${value}T00:00:00`).toLocaleDateString("en-IN", {
    day: "numeric",
    month: "short",
  });

function StatCard({ title, value, subtitle, icon: Icon, color }) {
  return (
    <div className="bg-card rounded-2xl p-5 border border-border shadow-sm">
      <div className="flex items-center justify-between">
        <p className="text-sm text-muted-foreground">{title}</p>
        <div className={`p-2.5 rounded-xl ${color}`}>
          <Icon size={19} />
        </div>
      </div>
      <h2 className="text-2xl font-bold text-deep-plum mt-5">
        {typeof value === "string" ? value : money(value)}
      </h2>
      <p className="text-xs text-muted-foreground mt-2">{subtitle}</p>
    </div>
  );
}

export default function Dashboard() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const fetchDashboard = useCallback(async () => {
    const response = await api.get("/dashboard/overview");
    return response.data;
  }, []);

  const refreshDashboard = () => {
    setError("");
    setLoading(true);
    fetchDashboard()
      .then((dashboardData) => {
        setError("");
        setData(dashboardData);
      })
      .catch((err) => {
        setError(
          err.response?.data?.detail || "Unable to load dashboard data."
        );
      })
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    let active = true;

    fetchDashboard()
      .then((dashboardData) => {
        if (!active) return;
        setError("");
        setData(dashboardData);
      })
      .catch((err) => {
        if (!active) return;
        setError(
          err.response?.data?.detail || "Unable to load dashboard data."
        );
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [fetchDashboard]);

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-96">
        <p className="text-primary font-medium">
          Preparing your financial overview...
        </p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="bg-card rounded-2xl p-8 text-center">
        <p className="text-destructive mb-4">{error}</p>
        <button
          onClick={refreshDashboard}
          className="bg-primary text-primary-foreground px-5 py-2 rounded-xl"
        >
          Try again
        </button>
      </div>
    );
  }

  const spending = data.spending_by_category || [];
  const budgets = data.budgets || [];
  const payments = data.upcoming_payments || [];
  const transactions = data.recent_transactions || [];
  const currencyBalances = data.balance_by_currency || [];
  const monthlyCurrencyTotals = data.monthly_totals_by_currency || [];
  const formatCurrencyTotals = (rows, field) => rows.length
    ? rows.map((entry) => money(entry[field], entry.currency)).join(" · ")
    : money(0);
  const totalBalanceDisplay = currencyBalances.length > 1
    ? formatCurrencyTotals(currencyBalances, "total_balance")
    : money(data.total_balance, currencyBalances[0]?.currency || "INR");
  const upcomingDisplay = currencyBalances.length > 1
    ? formatCurrencyTotals(currencyBalances, "upcoming_scheduled_payments")
    : money(data.upcoming_total, currencyBalances[0]?.currency || "INR");
  const scheduledBalanceDisplay = currencyBalances.length > 1
    ? formatCurrencyTotals(currencyBalances, "balance_after_scheduled_payments")
    : money(data.balance_after_scheduled_payments, currencyBalances[0]?.currency || "INR");
  const monthlyIncomeDisplay = monthlyCurrencyTotals.length > 1
    ? formatCurrencyTotals(monthlyCurrencyTotals, "income")
    : money(
        monthlyCurrencyTotals[0]?.income ?? data.monthly_income,
        monthlyCurrencyTotals[0]?.currency || data.currency || "INR"
      );
  const monthlyExpensesDisplay = monthlyCurrencyTotals.length > 1
    ? formatCurrencyTotals(monthlyCurrencyTotals, "expenses")
    : money(
        monthlyCurrencyTotals[0]?.expenses ?? data.monthly_expenses,
        monthlyCurrencyTotals[0]?.currency || data.currency || "INR"
      );
  const monthlyNetDisplay = monthlyCurrencyTotals.length > 1
    ? formatCurrencyTotals(monthlyCurrencyTotals, "net")
    : money(
        monthlyCurrencyTotals[0]?.net ?? data.monthly_net,
        monthlyCurrencyTotals[0]?.currency || data.currency || "INR"
      );

  const monthName = new Date(
    data.period.year,
    data.period.month - 1
  ).toLocaleString("en-IN", { month: "long" });

  return (
    <div className="clover-page clover-dashboard-page max-w-7xl mx-auto space-y-8">
      {/* Page heading */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="text-sm text-muted-foreground">
            {monthName} {data.period.year}
          </p>
          <h1 className="text-3xl font-bold text-deep-plum mt-1">
            Financial overview
          </h1>
          <p className="text-muted-foreground mt-2">
            Here's how your money is looking.
          </p>
        </div>

        <button
          onClick={refreshDashboard}
          className="flex items-center gap-2 px-4 py-2.5 rounded-xl border border-border bg-card text-sm text-foreground hover:bg-muted"
        >
          <RefreshCw size={16} />
          Refresh
        </button>
      </div>

      {/* Financial summary */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <StatCard
          title={currencyBalances.length > 1 ? "Total balance by currency" : "Total balance"}
          value={totalBalanceDisplay}
          subtitle={`${data.account_count} financial account(s)`}
          icon={Wallet}
          color="bg-primary/10 text-primary"
        />

        <StatCard
          title="Monthly income"
          value={monthlyIncomeDisplay}
          subtitle="Income received this month"
          icon={TrendingUp}
          color="bg-sage/10 text-sage"
        />

        <StatCard
          title="Monthly expenses"
          value={monthlyExpensesDisplay}
          subtitle="Money spent this month"
          icon={TrendingDown}
          color="bg-primary/10 text-primary"
        />

        <StatCard
          title={currencyBalances.length > 1 ? "Upcoming by currency" : "Upcoming commitments"}
          value={upcomingDisplay}
          subtitle="Due in the next 30 days"
          icon={CalendarClock}
          color="bg-warning/12 text-warning"
        />
      </div>

      {/* Net savings and projected balance */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="bg-linear-to-br from-primary to-lavender rounded-2xl p-6 text-primary-foreground">
          <p className="text-sm text-primary-foreground/80">Monthly net cash flow</p>
          <h2 className="text-3xl font-bold mt-3">
            {monthlyNetDisplay}
          </h2>
          <p className="text-sm text-primary-foreground/80 mt-2">
            Income minus expenses this month
          </p>
        </div>

        <div className="bg-sage/10 rounded-2xl p-6">
          <p className="text-sm text-sage">
            Balance after scheduled payments
          </p>
          <h2 className="text-3xl font-bold text-sage mt-3">
            {scheduledBalanceDisplay}
          </h2>
          <p className="text-sm text-sage mt-2">
            Current balances less scheduled payments in the next 30 days
          </p>
        </div>
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-5">
        <section className="bg-card rounded-2xl p-6 border border-border shadow-sm">
          <h2 className="text-lg font-bold text-deep-plum">
            Spending by category
          </h2>
          <p className="text-sm text-muted-foreground mt-1">
            Where your money went this month
          </p>

          {spending.length === 0 ? (
            <GardenEmptyState compact icon={Leaf} title="A fresh start" description="No expenses recorded this month." />
          ) : (
            <div className="h-72 mt-5">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={spending}
                  layout="vertical"
                  margin={{ left: 10, right: 15 }}
                >
                  <CartesianGrid strokeDasharray="3 3" horizontal={false} />
                  <XAxis
                    type="number"
                    tickFormatter={(value) => value}
                    fontSize={11}
                  />
                  <YAxis
                    type="category"
                    dataKey="label"
                    width={90}
                    fontSize={12}
                  />
                  <Tooltip
                    formatter={(value, _name, item) => [
                      money(value, item?.payload?.currency || "INR"),
                      "Spent",
                    ]}
                  />
                  <Bar
                    dataKey="spent"
                    fill="var(--lavender)"
                    radius={[0, 6, 6, 0]}
                    barSize={22}
                  />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </section>

        <section className="bg-card rounded-2xl p-6 border border-border shadow-sm">
          <h2 className="text-lg font-bold text-deep-plum">
            Budget progress
          </h2>
          <p className="text-sm text-muted-foreground mt-1">
            Your spending against monthly limits
          </p>

          {budgets.length === 0 ? (
            <p className="text-muted-foreground text-sm py-16 text-center">
              {data.budget_progress_unavailable_reason || "No budgets created for this month."}
            </p>
          ) : (
            <div className="space-y-6 mt-6">
              {budgets.map((budget) => {
                const percentage = Math.max(
                  0,
                  Number(budget.percentage_used)
                );

                const overBudget = budget.is_over_budget;

                return (
                  <div key={budget.id}>
                    <div className="flex justify-between gap-3 mb-2">
                      <span className="text-sm font-medium text-foreground">
                        {budget.category}
                      </span>
                      <span
                        className={`text-sm font-semibold ${
                          overBudget ? "text-destructive" : "text-foreground"
                        }`}
                      >
                        {money(budget.spent, budget.currency || "INR")} / {money(budget.budget, budget.currency || "INR")}
                      </span>
                    </div>

                    <div className="h-2.5 bg-muted rounded-full overflow-hidden">
                      <div
                        className={`h-full rounded-full ${
                          overBudget ? "bg-destructive" : "bg-sage"
                        }`}
                        style={{
                          width: `${Math.min(percentage, 100)}%`,
                        }}
                      />
                    </div>

                    <p className="text-xs text-muted-foreground mt-2">
                      {overBudget
                        ? `${money(Math.abs(Number(budget.remaining)), budget.currency || "INR")} over budget`
                        : `${money(budget.remaining, budget.currency || "INR")} remaining`}
                    </p>
                  </div>
                );
              })}
            </div>
          )}
        </section>
      </div>

      {/* Transactions and upcoming payments */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-5">
        <section className="bg-card rounded-2xl p-6 border border-border shadow-sm">
          <h2 className="text-lg font-bold text-deep-plum">
            Recent transactions
          </h2>

          <div className="mt-5 space-y-4">
            {transactions.length === 0 ? (
              <p className="text-sm text-muted-foreground py-8 text-center">
                No transactions yet.
              </p>
            ) : (
              transactions.map((transaction) => {
                const isIncome = transaction.type === "income";

                return (
                  <div
                    key={transaction.id}
                    className="flex items-center justify-between gap-3"
                  >
                    <div className="flex items-center gap-3 min-w-0">
                      <div
                        className={`p-2.5 rounded-xl ${
                          isIncome
                            ? "bg-sage/10 text-sage"
                            : "bg-primary/10 text-primary"
                        }`}
                      >
                        {isIncome ? (
                          <ArrowDownRight size={18} />
                        ) : (
                          <ArrowUpRight size={18} />
                        )}
                      </div>

                      <div className="min-w-0">
                        <p className="text-sm font-semibold text-foreground truncate">
                          {transaction.description || transaction.category}
                        </p>
                        <p className="text-xs text-muted-foreground">
                          {transaction.category} · {shortDate(transaction.date)}
                        </p>
                      </div>
                    </div>

                    <p
                      className={`text-sm font-semibold whitespace-nowrap ${
                        isIncome ? "text-sage" : "text-foreground"
                      }`}
                    >
                      {isIncome ? "+" : "-"}
                          {money(transaction.amount, transaction.currency || "INR")}
                    </p>
                  </div>
                );
              })
            )}
          </div>
        </section>

        <section className="bg-card rounded-2xl p-6 border border-border shadow-sm">
          <h2 className="text-lg font-bold text-deep-plum">
            Upcoming payments
          </h2>
          <p className="text-sm text-muted-foreground mt-1">
            Your next financial commitments
          </p>

          <div className="mt-5 space-y-4">
            {payments.length === 0 ? (
              <p className="text-sm text-muted-foreground py-8 text-center">
                No upcoming payments.
              </p>
            ) : (
              payments.map((payment) => (
                <div
                  key={payment.id}
                  className="flex items-center justify-between gap-3"
                >
                  <div className="flex items-center gap-3">
                    <div className="p-2.5 rounded-xl bg-primary/10 text-primary">
                      <CalendarClock size={18} />
                    </div>
                    <div>
                      <p className="text-sm font-semibold text-foreground">
                        {payment.name}
                      </p>
                      <p className="text-xs text-muted-foreground">
                        {payment.category} · {shortDate(payment.next_payment_date)}
                      </p>
                    </div>
                  </div>

                  <p className="text-sm font-semibold text-foreground">
                    {money(payment.amount, payment.currency || "INR")}
                  </p>
                </div>
              ))
            )}
          </div>
        </section>
      </div>
    </div>
  );
}
